"""The class archive: what a trainer may upload, what is read from it, who may open it and how the tutor quotes it."""
from collections import Counter
import copy
import io
import json
from pathlib import Path
import re
import shutil
import sqlite3
import struct
import tempfile
import threading
import unittest
from unittest import mock
import wave
import zipfile

from PIL import Image

from learning import archive, ask
from learning.archive import Refused, Store
from learning.learner import ROOT
from learning.provider import ModelError
from learning.server import create_app
from learning.speech import ServiceError

FIXTURES = ROOT / "tests" / "fixtures" / "archive"
HANDOUT, NOTES, DECK = (FIXTURES / name for name in ("handout.pdf", "notes.docx", "deck.pptx"))
FILM, CAPTIONS, CIRCULAR = FIXTURES / "class.mp4", FIXTURES / "class.vtt", FIXTURES / "circular-hi.pdf"
TOOLS = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def sound(seconds, quiet=()):
    """A WAV of a steady tone with silences at the given (start, end) seconds."""
    rate, out = 8000, io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        frames = bytearray()
        for i in range(int(seconds * rate)):
            silent = any(a <= i / rate < b for a, b in quiet)
            frames += struct.pack("<h", 0 if silent else (9000 if i // 20 % 2 else -9000))
        w.writeframes(bytes(frames))
    return out.getvalue()


def office(name, parts):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for member, text in parts.items():
            z.writestr(member, text)
    return out.getvalue()


def crafted(*pages):
    """A PDF made by hand. A page is [(font name, to-Unicode table or None, [lines as bytes])]."""
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
    writer = PdfWriter()
    for runs in pages:
        page = writer.add_blank_page(595, 842)
        fonts, drawn = DictionaryObject(), [b"BT 72 780 Td"]
        for i, (name, table, lines) in enumerate(runs, 1):
            font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                                     NameObject("/BaseFont"): NameObject("/" + name)})
            if table:
                stream = DecodedStreamObject()
                stream.set_data(b"/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapType 2 def\n"
                                b"1 begincodespacerange <00> <FF> endcodespacerange\n"
                                + f"{len(table)} beginbfchar\n".encode()
                                + "".join(f"<{code:02X}> <{''.join(f'{ord(ch):04X}' for ch in text)}>\n" for code, text in table.items()).encode()
                                + b"endbfchar endcmap end end")
                font[NameObject("/ToUnicode")] = writer._add_object(stream)
            fonts[NameObject(f"/F{i}")] = font
            for line in lines:
                drawn.append(f"/F{i} 12 Tf 0 -18 Td <".encode() + line.hex().encode() + b"> Tj")
        content = DecodedStreamObject()
        content.set_data(b"\n".join(drawn + [b"ET"]))
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): fonts})
        page[NameObject("/Contents")] = writer._add_object(content)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


# One byte for each Hindi sign a test page needs, as a PDF font would number its shapes.
SHAPES = {i + 1: ch for i, ch in enumerate(" " + "".join(map(chr, range(0x0901, 0x0966))))}
DRAW = {ch: code for code, ch in SHAPES.items()}
shapes = lambda text: bytes(DRAW[ch] for ch in text)


class Listener:
    """Stands in for the speech service: says what it is told to, and keeps what it was sent."""

    def __init__(self, words=None, fail_at=None):
        self.heard, self.fail_at = [], fail_at
        self.words = words or (lambda n: (f"piece {n} of the class about red torches", "en"))

    def hear(self, audio, kind):
        if self.fail_at is not None and len(self.heard) == self.fail_at:
            self.fail_at = None
            raise ServiceError("Service HTTP 429", "busy")
        self.heard.append((len(audio), kind))
        return self.words(len(self.heard))


class Reading(unittest.TestCase):
    def test_a_file_is_known_by_its_content_not_its_name(self):
        for path, ext in ((HANDOUT, "pdf"), (NOTES, "docx"), (DECK, "pptx"), (FILM, "mp4"), (CAPTIONS, "txt")):
            self.assertTrue(archive.sniff(path, ext), ext)
        for path, ext in ((HANDOUT, "docx"), (NOTES, "pptx"), (DECK, "docx"), (NOTES, "pdf"), (FILM, "webm"), (FILM, "mp3"),
                          (HANDOUT, "mp4"), (FILM, "txt"), (CAPTIONS, "pdf"), (CAPTIONS, "wav")):
            self.assertFalse(archive.sniff(path, ext), (path.name, ext))
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "a.wav"
            wav.write_bytes(sound(.2))
            self.assertTrue(archive.sniff(wav, "wav"))
            self.assertFalse(archive.sniff(wav, "mp3"))

    def test_only_listed_types_are_taken(self):
        self.assertEqual(("pdf", "mp4", "md"), tuple(archive.extension(n) for n in ("A.PDF", "class.final.mp4", "notes.md")))
        for name in ("page.html", "run.exe", "sheet.xlsx", "picture.svg", "noending", "", None, 7, "archive.zip", ".pdf.js"):
            with self.assertRaises(Refused, msg=name) as refused:
                archive.extension(name)
            self.assertEqual("archive_type", refused.exception.code)

    def test_a_pdf_is_read_page_by_page(self):
        pages = archive.pdf(HANDOUT)
        self.assertEqual([1, 2, 3, 4], [n for n, _ in pages])
        self.assertIn("Assemble at Gate 3 at 18:15.", pages[0][1])
        self.assertIn("The pass mark is 70 percent.", pages[3][1])
        # Letters a typesetter joined are two letters again, so "field" and "fist" are found.
        self.assertIn("Observatory field visit", pages[0][1])
        self.assertIn("A closed fist covers about 10 degrees of sky.", pages[2][1])
        # Paragraphs stay apart.
        self.assertIn("\n\nWhat to bring\n\n", pages[0][1])

    def test_a_pdf_that_is_locked_or_broken_is_refused_and_a_scan_has_no_words(self):
        from pypdf import PdfReader, PdfWriter
        with tempfile.TemporaryDirectory() as tmp:
            locked, broken, scan = (Path(tmp) / n for n in ("locked.pdf", "broken.pdf", "scan.pdf"))
            writer = PdfWriter()
            writer.append(PdfReader(str(HANDOUT)))
            writer.encrypt("open sesame")
            writer.write(str(locked))
            with self.assertRaises(Refused) as refused:
                archive.pdf(locked)
            self.assertEqual("archive_locked", refused.exception.code)
            broken.write_bytes(b"%PDF-1.7\n" + b"not a pdf at all " * 40)
            with self.assertRaises(Refused) as refused:
                archive.pdf(broken)
            self.assertEqual("archive_unreadable", refused.exception.code)
            Image.new("RGB", (300, 400), "white").save(scan, "PDF")
            self.assertEqual([(1, "")], archive.pdf(scan))

    def test_hindi_drawn_as_joined_shapes_is_read_from_the_text_noted_beside_them(self):
        lost = []
        pages = archive.pdf(CIRCULAR, lost)
        self.assertEqual(([], 2, "hi"), (lost, len(pages), archive.tongue(pages[0][1])))
        first, second = pages[0][1], pages[1][1]
        self.assertTrue(first.startswith("वेधशाला भ्रमण: यात्रा और सुरक्षा निर्देश\n\nयात्रा\n\nदो बसें चलेंगी। बस संख्या 1 में समूह क और ख बैठेंगे।"), first[:120])
        # Every sentence comes back letter for letter: vowel signs, half letters and dotted letters included.
        for said in ("अपना संस्थान पहचान पत्र साथ रखें। इसके बिना वेधशाला के द्वार पर प्रवेश नहीं मिलेगा।",
                     "पानी की बोतल साथ लाएँ। डेक पर खाने की कोई चीज़ न ले जाएँ।"):
            self.assertIn(said, first)
        for said in ("अवलोकन डेक ज़मीन से 12 मीटर ऊँचा है। रेलिंग पर न झुकें और सीढ़ियों पर दौड़ें नहीं।",
                     "आपात स्थिति में ड्यूटी प्रशिक्षक को एक्सटेंशन 214 पर फ़ोन करें।",
                     "वापसी की बस 22:15 बजे चलेगी। सभी प्रशिक्षुओं की गिनती पूरी होने तक बस नहीं चलेगी।"):
            self.assertIn(said, second)
        self.assertEqual((first, False), archive.hindi(first))

    def test_the_shapes_alone_would_lose_the_vowel_signs(self):
        # What the same file gives without the noted text. This is the fault the reader works around.
        from pypdf import PdfReader
        plain = PdfReader(str(CIRCULAR)).pages[0].extract_text()
        self.assertNotIn("संस्थान पहचान पत्र", plain)
        self.assertTrue(archive.hindi(plain)[1])

    def test_hindi_in_a_font_from_before_unicode_is_left_out_and_the_page_is_named(self):
        raw = crafted([("Helvetica", None, [b"OFFICE OF THE ACCOUNTANT GENERAL", b"Sub: iGOT Karmayogi Platform"]),
                       ("ABCDEE+KrutiDev100Wide", None, [b"egkys[kkdkj dk dk;kZy;", b"Hkkjr ljdkj"])],
                      [("TimesNewRomanPSMT", None, [b"The portal has a mix of online trainings."])])
        path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "old.pdf"
        path.write_bytes(raw)
        lost = []
        pages = archive.pdf(path, lost)
        self.assertEqual([1], lost)
        self.assertEqual("OFFICE OF THE ACCOUNTANT GENERAL Sub: iGOT Karmayogi Platform", " ".join(pages[0][1].split()))
        self.assertEqual("The portal has a mix of online trainings.", pages[1][1])

    def test_scrambled_hindi_is_left_out_and_its_english_is_kept(self):
        # A page as Word can write it: the sign for i is lost, and a letter comes back as a vowel sign.
        scrambled = ["ह ंदी में काम", "ंदी का पालन करें", "मंतरािय", "नयम का पालन", "ि वभाग"]
        raw = crafted([("ABCDEE+Mangal", SHAPES, [shapes(line) for line in scrambled]),
                       ("Helvetica", None, [b"MINISTRY OF HOME AFFAIRS", b"Annual programme 2025-26"])],
                      [("ABCDEE+Mangal", SHAPES, [shapes("बस में पानी रखें।"), shapes("सीमा पर काम करें।")])])
        path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "word.pdf"
        path.write_bytes(raw)
        lost = []
        pages = archive.pdf(path, lost)
        self.assertEqual([1], lost)
        self.assertEqual("MINISTRY OF HOME AFFAIRS Annual programme 2025-26", " ".join(pages[0][1].split()))
        self.assertEqual("बस में पानी रखें। सीमा पर काम करें।", " ".join(pages[1][1].split()))

    def test_sound_hindi_is_never_taken_for_scrambled(self):
        import glob
        own = " ".join(Path(f).read_text() for f in [ROOT / "web/strings/hi.js", ROOT / "web/strings/teacher.hi.js",
                                                    *glob.glob(str(ROOT / "content/*.json"))])
        words = archive.HINDI.findall(own)
        self.assertGreater(len(words), 30_000)
        self.assertEqual(0, sum(1 for w in words if archive.BROKEN.search(w.strip("।॥"))))
        self.assertEqual((own, False), archive.hindi(own))
        # A numbered list by letter, (क) (ख) (ग), is not a page fallen into single letters.
        listed = "नियम: (क) समय पर आएँ। (ख) पहचान पत्र साथ रखें। (ग) डेक पर दौड़ें नहीं। (घ) प्रशिक्षक की बात मानें।"
        self.assertEqual((listed, False), archive.hindi(listed))

    def test_a_word_file_and_a_deck_are_read(self):
        text = "\n".join(t for _, t in archive.docx(NOTES))
        self.assertIn("Focal ratio = focal length of the telescope / aperture.", text)
        self.assertIn("Terminator: the line between the lit part and the dark part of the Moon.", text)
        slides = archive.pptx(DECK)
        self.assertEqual(7, len(slides))
        self.assertEqual("Magnification\n\ntelescope focal length / eyepiece focal length\n\n1200 / 25 = 48 times\n\n"
                         "1200 / 10 = 120 times\n\nFind at low power, then switch", slides[3][1])
        self.assertIn("डेक पर केवल लाल टॉर्च", slides[5][1])

    def test_a_deck_is_read_in_the_order_it_is_shown(self):
        slide = lambda text: (f'<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
                              f'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:p><a:r><a:t>{text}</a:t></a:r></a:p></p:sld>')
        deck = office("deck.pptx", {
            "ppt/presentation.xml": '<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
                                    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><p:sldIdLst>'
                                    '<p:sldId id="256" r:id="rId3"/><p:sldId id="257" r:id="rId2"/></p:sldIdLst></p:presentation>',
            "ppt/_rels/presentation.xml.rels": '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                                               '<Relationship Id="rId2" Target="slides/slide1.xml"/>'
                                               '<Relationship Id="rId3" Target="slides/slide2.xml"/></Relationships>',
            "ppt/slides/slide1.xml": slide("Shown second"), "ppt/slides/slide2.xml": slide("Shown first")})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "deck.pptx"
            path.write_bytes(deck)
            self.assertEqual([(1, "Shown first"), (2, "Shown second")], archive.pptx(path))

    def test_an_office_file_that_would_swell_or_is_not_one_is_refused(self):
        word = lambda body: ('<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
                             f"{body}</w:body></w:document>")
        bomb = ('<?xml version="1.0"?><!DOCTYPE lolz [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;">]>'
                + word("<w:p><w:r><w:t>&b;</w:t></w:r></w:p>"))
        huge = word("<w:p><w:r><w:t>" + "x" * 31_000_000 + "</w:t></w:r></w:p>")
        with tempfile.TemporaryDirectory() as tmp:
            for name, parts in (("bomb", {"word/document.xml": bomb}), ("huge", {"word/document.xml": huge}),
                                ("torn", {"word/document.xml": "<w:document"}), ("other", {"readme.txt": "hello"})):
                path = Path(tmp) / f"{name}.docx"
                path.write_bytes(office(name, parts))
                with self.assertRaises(Refused, msg=name) as refused:
                    archive.docx(path)
                self.assertEqual("archive_unreadable", refused.exception.code)
            (Path(tmp) / "plain.docx").write_bytes(b"PK\x03\x04 not a zip")
            with self.assertRaises(Refused):
                archive.docx(Path(tmp) / "plain.docx")

    def test_a_reader_that_stops_before_the_end_of_a_file_says_so(self):
        word = lambda body: ('<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
                             f"{body}</w:body></w:document>")
        long = " ".join(["word"] * 500)  # more than one part of running text holds
        with tempfile.TemporaryDirectory() as tmp:
            notes, text = Path(tmp) / "long.docx", Path(tmp) / "long.txt"
            notes.write_bytes(office("long", {"word/document.xml": word(
                "".join(f"<w:p><w:r><w:t>Part {n}. {long}</w:t></w:r></w:p>" for n in range(1, 5)))}))
            text.write_text("\n\n".join(f"Part {n}. {long}" for n in range(1, 5)))
            for reader, path, whole in ((archive.pdf, HANDOUT, 4), (archive.pptx, DECK, 7), (archive.docx, notes, 4),
                                        (archive.plain, text, 4)):
                cut = []
                self.assertEqual(whole, len(reader(path, cut=cut)), path.name)
                self.assertEqual([], cut, path.name)
                with mock.patch.object(archive, "PAGES", 2):
                    pages = reader(path, cut=cut)
                self.assertEqual(([1, 2], [3]), ([n for n, _ in pages], cut), path.name)
            # A PDF also stops once it has given as much text as one item may hold.
            cut = []
            with mock.patch.object(archive, "TEXT", 100):
                self.assertEqual(1, len(archive.pdf(HANDOUT, cut=cut)))
            self.assertEqual([2], cut)

    def test_a_long_text_file_cut_inside_a_letter_is_read_up_to_there(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "saar.txt"
            path.write_text("अ" * 10)  # three bytes a letter
            cut = []
            with mock.patch.object(archive, "TEXT", 5):  # twenty bytes are read: six letters and part of a seventh
                self.assertEqual([(1, "अ" * 6)], archive.plain(path, cut))
            self.assertTrue(cut)
            self.assertEqual([(1, "अ" * 10)], archive.plain(path))
            # A file in another encoding is still refused, cut short or not.
            path.write_bytes("café au lait".encode("latin-1"))
            for limit in (2, 4_000_000):
                with mock.patch.object(archive, "TEXT", limit), self.assertRaises(Refused) as refused:
                    archive.plain(path)
                self.assertEqual("archive_unreadable", refused.exception.code)

    def test_a_page_is_cut_into_passages_without_losing_a_word(self):
        page = ("Heading\n\nFirst point. It has two sentences.\n\n" + "A long sentence that carries a rule about torches. " * 60
                + "\n\n" + "word " * 500 + "\n\nLast line.")
        cut = archive.pieces(page)
        self.assertTrue(all(0 < len(piece) <= archive.PASSAGE for piece in cut))
        self.assertEqual(page.split(), " ".join(cut).split())
        self.assertEqual("Heading\nFirst point. It has two sentences.", cut[0])
        self.assertEqual([], archive.pieces("  \n\n \x00 "))

    def test_captions_are_read_from_webvtt_and_subrip(self):
        vtt = ("﻿WEBVTT - class\n\nNOTE made by hand\n\nSTYLE\n::cue {color: red}\n\n1\n00:00:01.000 --> 00:00:04.000 align:start\n"
               "<v Trainer>Red light &amp; the <i>rods</i></v>\n\n00:05.500 --> 00:09.000\nSecond\nline\n\n01:00:00.000 --> 01:00:02.500\nAn hour in\n")
        self.assertEqual([(1.0, 4.0, "Red light & the rods"), (5.5, 9.0, "Second line"), (3600.0, 3602.5, "An hour in")], archive.cues(vtt))
        srt = "1\r\n00:00:01,000 --> 00:00:04,000\r\nRed light\r\n\r\n2\r\n00:00:05,500 --> 00:00:09,000\r\nSecond\r\nline\r\n"
        self.assertEqual([(1.0, 4.0, "Red light"), (5.5, 9.0, "Second line")], archive.cues(srt))
        for bad in ("", "WEBVTT\n\n", "Just some notes.\n\nNothing timed.", "1\n00:00:01 --> soon\nwords",
                    "WEBVTT\n\n00:05.000 --> 00:02.000\nends before it starts"):
            with self.assertRaises(Refused, msg=bad) as refused:
                archive.cues(bad)
            self.assertEqual("archive_captions", refused.exception.code)

    def test_caption_lines_become_passages_that_end_at_a_pause(self):
        lines = archive.cues(CAPTIONS.read_text())
        passages = archive.spans(lines)
        self.assertEqual(7, len(passages))  # the seven parts of the class
        self.assertTrue(all(end - start <= archive.SPAN + 1 and len(words) <= archive.PASSAGE for start, end, words in passages))
        self.assertTrue(passages[1][2].startswith("First, red light."))
        self.assertTrue(passages[5][2].startswith("अब संक्षेप में"))
        self.assertEqual(" ".join(words for _, _, words in lines), " ".join(words for _, _, words in passages))
        # Without pauses a passage still ends after about half a minute.
        steady = [(i * 4.0, i * 4.0 + 4, f"line {i}") for i in range(30)]
        self.assertTrue(all(end - start <= archive.SPAN for start, end, _ in archive.spans(steady)))


class Finding(unittest.TestCase):
    def test_a_word_is_found_whatever_its_ending(self):
        for family in ("gate gates gated", "assemble assembly assembled", "pass passes passing passed", "handle handling handled",
                       "torch torches", "use used uses", "stop stopped stopping", "carry carried carries", "lens lenses",
                       "eclipse eclipses", "study studies studied", "matrix matrices", "axis axes"):
            self.assertEqual(1, len({archive.stem(w) for w in family.split()}), family)
        for apart in ("class", "focus", "analysis", "glass", "this"):
            self.assertEqual(apart, archive.stem(apart))

    def test_terms_keep_numbers_and_drop_words_that_say_nothing(self):
        self.assertEqual(["pass", "mark", "70", "percent"], archive.terms("What is the pass mark? 70 percent."))
        self.assertEqual(["चंद्रम", "कला", "70", "आवर्धन"], archive.terms("चंद्रमा की कलाएँ 70 आवर्धन है।"))
        self.assertEqual([], archive.terms("what is the of and?"))
        self.assertEqual([], archive.terms("क्या यह नहीं है? कहाँ, किसके लिए और कब तक?"))

    def test_a_hindi_word_is_found_whatever_its_spelling_or_ending(self):
        for family in ("हिंदी हिन्दी", "संबंध सम्बन्ध", "आँख आंख आँखें आँखों", "ज़मीन जमीन \u095bमीन", "फ़ोन फोन", "सीढ़ी सीढ़ियाँ सीढ़ियों सीढियों",
                       "बस बसें बसों", "कक्षा कक्षाएँ कक्षाओं", "लड़का लड़के लड़कों", "प्रशिक्षु प्रशिक्षुओं", "दूरबीन दूरबीनें दूरबीनों"):
            self.assertEqual(1, len({archive.stem_hi(w) for w in family.split()}), family)
        for apart in ("बस", "डेक", "सूर्य", "भोजन", "द्वार", "संख्या"):
            self.assertIn(archive.stem_hi(apart), (apart, apart[:-1]))
        # Words that differ stay different.
        self.assertEqual(4, len({archive.stem_hi(w) for w in "बस बात भोजन भवन".split()}))

    def test_the_best_passage_comes_first_and_a_stray_word_is_no_match(self):
        from collections import Counter
        passages = [Counter(archive.terms(t)) for t in (
            "The pass mark is 70 percent. Setting up the telescope carries 30 marks.",
            "Only red light is allowed on the observing deck after 19:30.",
            "The bus leaves at 18:30 and does not wait. Assemble at Gate 3.",
            "A log book handed in late loses 5 marks for each working day.")]
        self.assertEqual(0, archive.rank("what is the pass mark", passages, 3)[0][0])
        self.assertEqual(2, archive.rank("when does the bus leave", passages, 3)[0][0])
        self.assertEqual(1, archive.rank("red torches on deck", passages, 3)[0][0])
        # Two of the words asked about have to be there: "marks" alone does not bring in the first passage.
        self.assertEqual([3], [i for i, _ in archive.rank("marks lost for a late log book", passages, 2)])
        # One shared word out of several asked about is not a find.
        self.assertEqual([], archive.rank("the mark of a great leader in history", passages, 3))
        self.assertEqual([], archive.rank("how are you", passages, 3))
        self.assertEqual([], archive.rank("photosynthesis", passages, 3))


@unittest.skipUnless(TOOLS, "needs ffmpeg and ffprobe")
class Sound(unittest.TestCase):
    def test_a_recording_is_cut_at_its_silences_into_pieces_the_service_takes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "class.wav"
            path.write_bytes(sound(70, quiet=[(12, 13), (31, 32), (33, 34), (61, 62)]))
            seconds = archive.length(path)
            self.assertAlmostEqual(70, seconds, places=1)
            pieces = archive.cuts(path, seconds)
            self.assertEqual(0, pieces[0][0])
            self.assertAlmostEqual(70, pieces[-1][1], places=1)
            self.assertTrue(all(a < b and b - a <= archive.PIECE + .01 for a, b in pieces))
            self.assertEqual([b for _, b in pieces[:-1]], [a for a, _ in pieces[1:]])
            # A cut waits for a silence when one comes in time: 12.5 is too early, so the first falls at 23 or later.
            inside = [b for _, b in pieces[:-1]]
            self.assertTrue(any(abs(b - 33.5) < .3 or abs(b - 31.5) < .3 for b in inside), inside)
            self.assertTrue(any(abs(b - 61.5) < .3 for b in inside) or pieces[-1][1] - pieces[-1][0] < archive.PIECE, inside)
            clip = archive.clip(path, 2, 6, tmp)
            self.assertTrue(clip[:3] == b"ID3" or clip[0] == 0xFF)
            self.assertIsNone(archive.length(Path(tmp) / "missing.wav"))
            (Path(tmp) / "empty.wav").write_bytes(b"RIFF\x00\x00\x00\x00WAVE")
            self.assertIsNone(archive.length(Path(tmp) / "empty.wav"))

    def test_the_sample_class_is_cut_between_its_parts(self):
        pieces = archive.cuts(FILM, archive.length(FILM))
        self.assertTrue(all(b - a <= archive.PIECE + .01 for a, b in pieces))
        self.assertLessEqual(len(pieces), 9)


class Shelf(unittest.TestCase):
    """The store by itself: limits, states, and a transcript that is paid for once."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.store = self.open()

    def open(self, **limits):
        return Store(self.home / "db.sqlite3", self.home / "archive", **limits)

    def put(self, name, raw, store=None, title="An item", course="sky", session=None):
        store = store or self.store
        key = store.add("owner", course, title, name, len(raw), session, 100.0)
        store.take(store.item("owner", key), io.BytesIO(raw))
        store.wait()
        return store.item("owner", key)

    def test_a_document_is_read_into_passages_with_its_pages(self):
        item = self.put("handout.pdf", HANDOUT.read_bytes())
        self.assertEqual((archive.READY, 4.0, "text", "en", "document", HANDOUT.stat().st_size),
                         tuple(item[k] for k in ("state", "size", "words", "lang", "kind", "bytes")))
        parts = self.store.parts(item["id"])
        self.assertEqual([1, 2, 3, 3, 4], [int(p["place"]) for p in parts])
        self.assertEqual(HANDOUT.read_bytes(), self.store.path(item).read_bytes())
        hindi = self.put("saar.txt", "डेक पर केवल लाल टॉर्च का इस्तेमाल करें।".encode())
        self.assertEqual("hi", hindi["lang"])

    def test_a_scan_is_kept_and_opened_but_not_searched(self):
        scan = io.BytesIO()
        Image.new("RGB", (300, 400), "white").save(scan, "PDF")
        item = self.put("scan.pdf", scan.getvalue())
        self.assertEqual((archive.KEPT, "archive_no_text", 1.0), (item["state"], item["note"], item["size"]))
        self.assertEqual([], self.store.find("owner", ["sky"], "white page"))

    def test_a_file_that_cannot_be_read_fails_with_its_reason(self):
        from pypdf import PdfReader, PdfWriter
        writer, locked = PdfWriter(), io.BytesIO()
        writer.append(PdfReader(str(HANDOUT)))
        writer.encrypt("open sesame")
        writer.write(locked)
        item = self.put("locked.pdf", locked.getvalue())
        self.assertEqual((archive.FAILED, "archive_locked"), (item["state"], item["note"]))
        item = self.put("broken.pdf", b"%PDF-1.7\n" + b"nothing here " * 30)
        self.assertEqual((archive.FAILED, "archive_unreadable"), (item["state"], item["note"]))

    def test_a_renamed_file_an_empty_one_and_one_past_the_limit_leave_nothing_behind(self):
        store = self.open(file_mb=.05, total_mb=.08)
        for name, raw, code in (("notes.pdf", NOTES.read_bytes()[:40_000], "archive_type"),
                                ("page.txt", b"\x00\x01\x02binary", "archive_type"),
                                ("big.txt", b"word " * 12_000, "archive_large")):
            key = store.add("owner", "sky", "An item", name, 10, None, 1.0)
            with self.assertRaises(Refused, msg=name) as refused:
                store.take(store.item("owner", key), io.BytesIO(raw))
            self.assertEqual(code, refused.exception.code)
            self.assertIsNone(store.item("owner", key))
            self.assertFalse((self.home / "archive" / key).exists())
        key = store.add("owner", "sky", "An item", "none.txt", 10, None, 1.0)
        with self.assertRaises(Refused) as refused:
            store.take(store.item("owner", key), io.BytesIO(b""))
        self.assertEqual("archive_empty", refused.exception.code)
        self.assertEqual([], store.items("owner"))
        # The size a page declares is checked before anything is sent.
        for size, code in ((0, "archive_empty"), (-4, "archive_empty"), ("9", "archive_empty"), (60_000, "archive_large")):
            with self.assertRaises(Refused) as refused:
                store.add("owner", "sky", "An item", "a.txt", size, None, 1.0)
            self.assertEqual(code, refused.exception.code)
        # The archive as a whole has a size too.
        self.put("one.txt", b"word " * 9_000, store)
        with self.assertRaises(Refused) as refused:
            store.add("owner", "sky", "An item", "two.txt", 45_000, None, 1.0)
        self.assertEqual("archive_full", refused.exception.code)
        key = store.add("owner", "sky", "An item", "two.txt", 30_000, None, 1.0)
        with self.assertRaises(Refused) as refused:  # said 30 kB, sent 45 kB
            store.take(store.item("owner", key), io.BytesIO(b"word " * 9_000))
        self.assertEqual("archive_large", refused.exception.code)
        self.assertEqual(1, len(store.items("owner")))

    def test_room_is_held_for_a_file_from_the_moment_it_is_declared(self):
        store = self.open(file_mb=.05, total_mb=.08)
        add = lambda size, now=1.0: store.add("owner", "sky", "An item", "a.txt", size, None, now)
        first = add(45_000)
        for size in (45_000, 36_000):  # its file has not come yet, and its room is already taken
            with self.assertRaises(Refused) as refused:
                add(size)
            self.assertEqual("archive_full", refused.exception.code)
        second = add(30_000)
        with self.assertRaises(Refused) as refused:
            add(6_000)
        self.assertEqual("archive_full", refused.exception.code)
        # The second file may not grow into the room held for the first.
        with self.assertRaises(Refused) as refused:
            store.take(store.item("owner", second), io.BytesIO(b"word " * 8_000))
        self.assertEqual("archive_large", refused.exception.code)
        # A file that is refused, removed or given up on gives its room back.
        self.assertEqual(35_000, len(b"word " * 7_000))
        third = add(35_000)
        store.remove(third)
        fourth = add(35_000, now=2.0)
        store.sweep(2.0 + 3700)
        self.assertEqual([], store.items("owner"))
        self.assertEqual({}, store._claims)
        # A file that comes in smaller than was declared holds only what it is.
        key = add(45_000)
        store.take(store.item("owner", key), io.BytesIO(b"word " * 4_000))
        store.wait()
        self.assertEqual((20_000, {}), (store.used(), store._claims))
        add(50_000)
        self.assertIsNone(store.item("owner", first) or store.item("owner", fourth))

    def test_two_files_arriving_at_once_cannot_both_take_the_last_of_the_room(self):
        store = self.open(file_mb=.05, total_mb=.08)
        together, kept, refused = threading.Barrier(2), [], []

        class Sent(io.BytesIO):
            """A file whose first bytes arrive only when the other file's do."""
            def read(self, n=-1):
                if not self.tell():
                    together.wait(10)
                return super().read(n)

        def send(key):
            try:
                store.take(store.item("owner", key), Sent(b"word " * 9_000))
                kept.append(key)
            except Refused as err:
                refused.append(err.code)

        # Each page declared a small file and sends 45 kB. Either fits alone. Both do not.
        keys = [store.add("owner", "sky", f"File {n}", f"{n}.txt", 10, None, 1.0) for n in (1, 2)]
        threads = [threading.Thread(target=send, args=(key,)) for key in keys]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(20)
        store.wait()
        self.assertEqual((1, ["archive_large"]), (len(kept), refused))
        self.assertEqual((45_000, kept), (store.used(), [i["id"] for i in store.items("owner")]))
        self.assertEqual({}, store._claims)

    def test_an_item_removed_while_its_file_arrives_leaves_nothing(self):
        store, key = self.store, self.store.add("owner", "sky", "An item", "a.txt", 20, None, 1.0)

        class Sent(io.BytesIO):
            """The trainer deletes the item from another tab as the last of the file arrives."""
            def read(self, n=-1):
                data = super().read(n)
                if not data:
                    store.remove(key)
                return data

        with self.assertRaises(Refused) as refused:
            store.take(store.item("owner", key), Sent(b"The pass mark is 70."))
        store.wait()
        self.assertEqual("archive_missing", refused.exception.code)
        self.assertEqual(([], {}), (store.items("owner"), store._claims))
        self.assertFalse((self.home / "archive" / key).exists())

    def test_a_file_longer_than_is_read_says_how_far_the_reading_went(self):
        long = "\n\n".join(f"Part {n}. " + " ".join(["word"] * 500) for n in range(1, 7)).encode()
        with mock.patch.object(archive, "PAGES", 4):
            item = self.put("long.txt", long)
            handout = self.put("handout.pdf", HANDOUT.read_bytes())
        self.assertEqual((archive.READY, True, 4.0), (item["state"], item["cut"], item["size"]))
        self.assertEqual([1, 2, 3, 4], sorted({int(p["place"]) for p in self.store.parts(item["id"])}))
        self.assertEqual((archive.READY, False, 4.0), (handout["state"], handout["cut"], handout["size"]))
        # Read again with room for all of it, it is whole.
        self.store.reread(item["id"])
        self.store.wait()
        again = self.store.item("owner", item["id"])
        self.assertEqual((archive.READY, False, 6.0), (again["state"], again["cut"], again["size"]))

    def test_a_title_is_needed_and_is_tidied(self):
        key = self.store.add("owner", "sky", "  Visit \n handout  ", "a.txt", 5, None, 1.0)
        self.assertEqual("Visit handout", self.store.item("owner", key)["title"])
        for title in ("", "   ", "x" * 121, None, 7, "bell\x07"):
            with self.assertRaises(Refused) as refused:
                self.store.add("owner", "sky", title, "a.txt", 5, None, 1.0)
            self.assertEqual("archive_title", refused.exception.code)

    def test_one_item_takes_one_file(self):
        item = self.put("a.txt", b"The first file.")
        with self.assertRaises(Refused) as refused:
            self.store.take(item, io.BytesIO(b"A second file."))
        self.assertEqual("archive_state", refused.exception.code)
        self.assertEqual(b"The first file.", self.store.path(self.store.item("owner", item["id"])).read_bytes())

    def test_an_item_belongs_to_its_owner_and_ids_are_not_paths(self):
        item = self.put("a.txt", b"The first file.")
        self.assertIsNone(self.store.item("someone else", item["id"]))
        self.assertEqual([], self.store.items("someone else"))
        for key in ("../" + item["id"], item["id"] + "/..", "", None, 7, item["id"].upper(), "x" * 16):
            self.assertIsNone(self.store.item("owner", key))

    def test_removing_an_item_removes_its_file_and_its_passages(self):
        item = self.put("handout.pdf", HANDOUT.read_bytes())
        self.store.remove(item["id"])
        self.assertFalse((self.home / "archive" / item["id"]).exists())
        self.assertEqual([], self.store.parts(item["id"]))
        self.assertEqual(0, self.store.used())

    def test_search_stays_inside_the_owners_courses_and_names_the_place(self):
        handout = self.put("handout.pdf", HANDOUT.read_bytes(), title="Visit handout")
        self.put("other.txt", b"The pass mark for map reading is 55 percent.", course="maps")
        self.put("deck.pptx", DECK.read_bytes(), title="Briefing slides")
        hit = self.store.find("owner", ["sky"], "what is the pass mark")[0]
        self.assertEqual((handout["id"], 4.0), (hit["item"]["id"], hit["place"]))
        self.assertEqual((["mark", "pass"], ["mark", "marks", "pass"]), (hit["terms"], hit["marks"]))
        self.assertEqual("maps", self.store.find("owner", ["maps"], "pass mark")[0]["item"]["course"])
        self.assertEqual([], self.store.find("owner", [], "pass mark"))
        self.assertEqual([], self.store.find("someone else", ["sky", "maps"], "pass mark"))
        slide = self.store.find("owner", ["sky"], "magnification with the 10 mm eyepiece", only=None)
        self.assertIn(("Briefing slides", 4.0), [(h["item"]["title"], h["place"]) for h in slide])
        only = self.store.find("owner", ["sky"], "magnification eyepiece", only=handout["id"])
        self.assertEqual({handout["id"]}, {h["item"]["id"] for h in only})
        # Roman Hindi read as English finds English material.
        self.assertEqual(4.0, self.store.find("owner", ["sky"], "pass hone ke liye kitne chahiye", "pass mark needed")[0]["place"])

    def test_the_passages_beside_a_place(self):
        item = self.put("handout.pdf", HANDOUT.read_bytes())
        self.assertEqual([2, 3, 3, 4], [int(p["place"]) for p in self.store.around(item, 3)])
        self.assertEqual([1, 2], [int(p["place"]) for p in self.store.around(item, 1)])

    @unittest.skipUnless(TOOLS, "needs ffmpeg and ffprobe")
    def test_a_recording_is_played_at_once_and_searched_once_it_has_words(self):
        item = self.put("class.mp4", FILM.read_bytes())
        self.assertEqual((archive.KEPT, "recording", ""), (item["state"], item["kind"], item["words"]))
        self.assertAlmostEqual(136.07, item["size"], places=1)
        self.assertIsNone(self.store.track(item))
        self.store.caption(item, CAPTIONS.read_bytes())
        item = self.store.item("owner", item["id"])
        self.assertEqual((archive.READY, "captions", "en"), (item["state"], item["words"], item["lang"]))
        hit = self.store.find("owner", ["sky"], "which pigment does white light bleach")[0]
        self.assertTrue(14 <= hit["place"] <= 16 and "rhodopsin" in hit["text"], hit)
        hindi = self.store.find("owner", ["sky"], "दूरबीन सूरज की ओर")[0]
        self.assertTrue(105 <= hindi["place"] <= 109, hindi)
        self.assertEqual([1, 2, 3], [p["n"] for p in self.store.around(item, 40)])
        track = self.store.track(item)
        self.assertTrue(track.startswith("WEBVTT\n\n00:00:00.000 --> 00:00:01.185\nGood evening, everyone.\n\n"))
        self.assertEqual(archive.cues(CAPTIONS.read_text()), archive.cues(track))

    @unittest.skipUnless(TOOLS, "needs ffmpeg and ffprobe")
    def test_captions_that_come_before_the_recording_is_read_give_it_its_length(self):
        gate, read = threading.Event(), self.store.read
        self.store.read = lambda key: (gate.wait(10), read(key))
        self.addCleanup(gate.set)
        key = self.store.add("owner", "sky", "A class", "class.mp4", FILM.stat().st_size, None, 100.0)
        self.store.take(self.store.item("owner", key), io.BytesIO(FILM.read_bytes()))
        waiting = self.store.item("owner", key)
        self.assertEqual((archive.READING, None), (waiting["state"], waiting["size"]))
        with self.assertRaises(Refused) as refused:
            self.store.caption(waiting, b"WEBVTT\n\n00:05:00.000 --> 00:05:05.000\nLong after the end")
        self.assertEqual("archive_captions", refused.exception.code)
        self.store.caption(waiting, CAPTIONS.read_bytes())
        listed = self.store.item("owner", key)
        self.assertEqual(archive.READY, listed["state"])
        self.assertAlmostEqual(136.07, listed["size"], places=1)
        gate.set()
        self.store.wait()
        after = self.store.item("owner", key)
        self.assertEqual((archive.READY, "captions", listed["size"]), (after["state"], after["words"], after["size"]))

    @unittest.skipUnless(TOOLS, "needs ffmpeg and ffprobe")
    def test_captions_must_belong_to_a_recording(self):
        film = self.put("tone.wav", sound(8))
        for raw, why in ((b"WEBVTT\n\n00:01:00.000 --> 00:01:05.000\nLong after the end", "longer"),
                         (b"no cues here", "empty"), ("WEBVTT\n\n00:01.000 --> 00:02.000\ncafé".encode("latin-1"), "encoding"),
                         (b"WEBVTT\n\n" + b"00:01.000 --> 00:02.000\nx\n\n" * 90_000, "large")):
            with self.assertRaises(Refused, msg=why) as refused:
                self.store.caption(film, raw)
            self.assertEqual("archive_captions", refused.exception.code)
        self.assertEqual(archive.KEPT, self.store.item("owner", film["id"])["state"])
        with self.assertRaises(Refused) as refused:
            self.store.caption(self.put("a.txt", b"Some words here."), b"WEBVTT\n\n00:01.000 --> 00:02.000\nx")
        self.assertEqual("archive_state", refused.exception.code)

    @unittest.skipUnless(TOOLS, "needs ffmpeg and ffprobe")
    def test_a_file_that_is_not_sound_fails(self):
        item = self.put("fake.mp3", b"ID3" + b"\x00" * 400)
        self.assertEqual((archive.FAILED, "archive_unreadable"), (item["state"], item["note"]))

    @unittest.skipUnless(TOOLS, "needs ffmpeg and ffprobe")
    def test_a_transcript_is_made_a_piece_at_a_time_within_the_allowance(self):
        store = self.open(minutes=2, price=.49)
        film = self.put("class.wav", sound(70, quiet=[(20, 21), (41, 42), (62, 63)]), store)
        self.assertEqual((1.2, .57), store.cost(film))
        heard = Listener()
        store.transcribe(film, heard)
        self.assertEqual(archive.HEARING, store.item("owner", film["id"])["state"])
        store.wait()
        done = store.item("owner", film["id"])
        self.assertEqual((archive.READY, "speech", "en", ""), (done["state"], done["words"], done["lang"], done["note"]))
        pieces = len(heard.heard)
        self.assertTrue(3 <= pieces <= 5 and all(kind == "audio/mpeg" for _, kind in heard.heard), heard.heard)
        parts = store.parts(film["id"])
        self.assertEqual(0, parts[0]["place"])
        self.assertAlmostEqual(70, parts[-1]["upto"], places=0)
        self.assertEqual(" ".join(f"piece {n} of the class about red torches" for n in range(1, pieces + 1)),
                         " ".join(p["text"] for p in parts))
        self.assertAlmostEqual(50, store.sound, places=0)  # 120 seconds allowed, 70 used
        self.assertTrue(store.find("owner", ["sky"], "red torches"))
        # A second recording that the allowance does not cover is refused before anything is sent.
        second = self.put("again.wav", sound(55), store)
        with self.assertRaises(Refused) as refused:
            store.transcribe(second, heard)
        self.assertEqual("archive_allowance", refused.exception.code)
        self.assertEqual(pieces, len(heard.heard))
        # And a recording that has its words is not sent again.
        with self.assertRaises(Refused) as refused:
            store.transcribe(done, heard)
        self.assertEqual("archive_state", refused.exception.code)

    @unittest.skipUnless(TOOLS, "needs ffmpeg and ffprobe")
    def test_two_requests_for_one_transcript_take_its_minutes_once(self):
        store = self.open(minutes=3)
        film = self.put("class.wav", sound(30), store)
        gate, hear = threading.Event(), store.hear
        store.hear = lambda *job: (gate.wait(10), hear(*job))
        self.addCleanup(gate.set)
        heard = Listener()
        store.transcribe(film, heard)
        # The same press from a second tab: it read the recording before the first request claimed it.
        with self.assertRaises(Refused) as refused:
            store.transcribe(film, heard)
        self.assertEqual("archive_state", refused.exception.code)
        self.assertAlmostEqual(150, store.sound, places=0)
        gate.set()
        store.wait()
        self.assertEqual(archive.READY, store.item("owner", film["id"])["state"])
        self.assertAlmostEqual(150, store.sound, places=0)

    @unittest.skipUnless(TOOLS, "needs ffmpeg and ffprobe")
    def test_minutes_taken_for_a_transcript_that_is_never_made_come_back(self):
        store = self.open(minutes=3)
        gate, hear = threading.Event(), store.hear
        store.hear = lambda *job: (gate.wait(10), hear(*job))
        self.addCleanup(gate.set)
        heard = Listener()
        # Deleted while it waited its turn.
        film = self.put("class.wav", sound(30), store)
        store.transcribe(film, heard)
        self.assertAlmostEqual(150, store.sound, places=0)
        store.remove(film["id"])
        gate.set()
        store.wait()
        self.assertEqual((180, []), (round(store.sound), heard.heard))
        # Its sound could not be cut into pieces.
        film = self.put("class.wav", sound(30), store)
        with mock.patch.object(archive, "cuts", side_effect=OSError("no sound tools")):
            store.transcribe(film, heard)
            store.wait()
        self.assertEqual((archive.FAILED, 180, []), (store.item("owner", film["id"])["state"], round(store.sound), heard.heard))

    @unittest.skipUnless(TOOLS, "needs ffmpeg and ffprobe")
    def test_a_transcript_that_stops_carries_on_from_where_it_stopped(self):
        store = self.open(minutes=3)
        film = self.put("class.wav", sound(70, quiet=[(20, 21), (41, 42), (62, 63)]), store)
        heard = Listener(fail_at=2)
        store.transcribe(film, heard)
        store.wait()
        stopped = store.item("owner", film["id"])
        self.assertEqual((archive.FAILED, "archive_busy"), (stopped["state"], stopped["note"]))
        self.assertEqual(2, len(heard.heard))
        self.assertEqual([], store.parts(film["id"]))
        minutes, _ = store.cost(stopped)
        self.assertTrue(.3 <= minutes <= .6, minutes)  # only what is left
        self.assertAlmostEqual(180 - 70 + minutes * 60, store.sound, delta=4)
        # A restart keeps what was heard.
        store = self.open(minutes=3)
        stopped = store.item("owner", film["id"])
        store.transcribe(stopped, heard)
        store.wait()
        done = store.item("owner", film["id"])
        self.assertEqual(archive.READY, done["state"])
        total = len(archive.cuts(store.path(done), done["size"]))
        self.assertEqual(total, len(heard.heard))  # no piece was sent twice
        self.assertEqual(total, len(" ".join(p["text"] for p in store.parts(film["id"])).split("piece")) - 1)

    @unittest.skipUnless(TOOLS, "needs ffmpeg and ffprobe")
    def test_a_recording_with_no_speech_stays_playable(self):
        store = self.open(minutes=3)
        film = self.put("quiet.wav", sound(12), store)
        store.transcribe(film, Listener(words=lambda n: ("  ", "")))
        store.wait()
        done = store.item("owner", film["id"])
        self.assertEqual((archive.KEPT, "archive_no_speech"), (done["state"], done["note"]))

    def test_transcription_needs_a_service_and_a_recording(self):
        doc = self.put("a.txt", b"Some words here.")
        with self.assertRaises(Refused):
            self.open(minutes=5).transcribe(doc, Listener())

    def test_work_cut_short_by_a_restart_is_put_right(self):
        ready = self.put("a.txt", b"Some words here.")
        waiting = self.store.add("owner", "sky", "Never sent", "b.txt", 5, None, 1.0)
        db = sqlite3.connect(self.home / "db.sqlite3")
        with db:
            db.execute("INSERT INTO archive SELECT 'aaaaaaaaaaaaaaaa',owner,course,kind,title,ext,bytes,created,session,?,note,size,words,lang,lost,cut "
                       "FROM archive WHERE id=?", (archive.HEARING, ready["id"]))
            db.execute("INSERT INTO archive SELECT 'bbbbbbbbbbbbbbbb',owner,course,kind,title,ext,bytes,created,session,?,note,size,words,lang,lost,cut "
                       "FROM archive WHERE id=?", (archive.READING, ready["id"]))
        db.close()
        shutil.copytree(self.home / "archive" / ready["id"], self.home / "archive" / "bbbbbbbbbbbbbbbb")
        store = self.open()
        store.wait()
        states = {i["id"]: (i["state"], i["note"]) for i in store.items("owner")}
        self.assertEqual({ready["id"]: (archive.READY, ""), "aaaaaaaaaaaaaaaa": (archive.FAILED, "archive_interrupted"),
                          "bbbbbbbbbbbbbbbb": (archive.READY, "")}, states)
        self.assertNotIn(waiting, states)

    def test_a_shelf_made_before_lost_pages_were_recorded_still_opens(self):
        self.store.wait()
        with sqlite3.connect(self.home / "db.sqlite3") as db:
            db.execute("DROP TABLE archive")
            db.execute("CREATE TABLE archive (id TEXT PRIMARY KEY, owner TEXT NOT NULL, course TEXT NOT NULL, kind TEXT NOT NULL, "
                       "title TEXT NOT NULL, ext TEXT NOT NULL, bytes INTEGER NOT NULL, created REAL NOT NULL, session TEXT, "
                       "state TEXT NOT NULL, note TEXT NOT NULL, size REAL, words TEXT NOT NULL, lang TEXT NOT NULL)")
            db.execute("INSERT INTO archive VALUES ('cccccccccccccccc','owner','sky','document','Old','txt',5,1.0,NULL,'ready','',1.0,'text','en')")
        db.close()
        again = self.open()
        old = again.item("owner", "cccccccccccccccc")
        self.assertEqual(([], False), (old["lost"], old["cut"]))
        new = self.put("a.txt", b"Some words here.", store=again)
        self.assertEqual(([], False), (new["lost"], new["cut"]))

    def test_the_pages_some_text_was_left_out_of_stay_with_the_item(self):
        raw = crafted([("Helvetica", None, [b"Sub: iGOT Karmayogi Platform"])],
                      [("Helvetica", None, [b"Office of the Accountant General"]), ("KrutiDev010", None, [b"Hkkjr ljdkj"])])
        item = self.put("old.pdf", raw)
        self.assertEqual((archive.READY, [2], 2.0), (item["state"], item["lost"], item["size"]))
        self.assertEqual([], self.put("handout.pdf", HANDOUT.read_bytes())["lost"])

    def test_a_hindi_document_is_found_by_a_hindi_question_however_it_is_spelt(self):
        item = self.put("circular-hi.pdf", CIRCULAR.read_bytes())
        self.assertEqual((archive.READY, "hi", 2.0), (item["state"], item["lang"], item["size"]))
        for asked, page in (("वापसी की बस कितने बजे चलेगी", 2), ("पहचान पत्र क्यों चाहिए", 1), ("डेक जमीन से कितना ऊंचा है", 2),
                            ("फोन किस एक्सटेंशन पर करें", 2), ("भोजन कब और कहाँ मिलेगा", 1), ("प्राथमिक उपचार पेटी कहां रखी है", 2)):
            hits = self.store.find("owner", ["sky"], asked)
            self.assertTrue(hits and hits[0]["place"] == page, (asked, [(h["place"], h["terms"]) for h in hits]))
        self.assertEqual([], self.store.find("owner", ["sky"], "क्या यह नहीं है"))

    def test_search_counts_the_passages_as_they_are_now(self):
        item = self.put("a.txt", b"The pass mark is 70 percent.")
        self.assertTrue(self.store.find("owner", ["sky"], "pass mark"))
        # Its words are replaced while a search is part-way through: what that search kept is not used again.
        self.store._keep(item["id"], [(1.0, 1.0, "The bus leaves at 18:30 sharp.")])
        old = "The pass mark is 70 percent."
        self.store._terms[item["id"]] = ([old], [Counter(archive.terms(old))])
        self.assertEqual([], self.store.find("owner", ["sky"], "pass mark"))
        self.assertEqual(["bus", "leaves"], self.store.find("owner", ["sky"], "when does the bus leave")[0]["marks"])

    def test_a_row_whose_file_never_came_is_swept_after_an_hour(self):
        key = self.store.add("owner", "sky", "Never sent", "b.txt", 5, None, 1000.0)
        self.store.sweep(1000.0 + 3500)
        self.assertIsNotNone(self.store.item("owner", key))
        self.store.sweep(1000.0 + 3700)
        self.assertIsNone(self.store.item("owner", key))


class Ideas:
    """A stand-in encoder: a text is the ideas it mentions, whatever the words or the language."""
    IDEAS = ("score mark marks अंक exam test परीक्षा pass पास", "bus बस leaves leave निकलती depart", "torch light रोशनी flashlight",
             "deadline handed जमा diary log लॉग submit", "cold colder warm clothes pack layer")

    def __init__(self, broken=False):
        self.broken, self.documents, self.queries = broken, 0, 0

    def _vector(self, text, alone):
        import numpy
        said = {written for written, _ in archive.words(text.lower())}
        vector = numpy.array([float(bool(said & set(idea.split()))) for idea in self.IDEAS] + [0.0, 0.0], numpy.float32)
        if not vector.any():
            vector[alone] = 1.0  # no idea this encoder knows: like nothing else
        return vector / numpy.linalg.norm(vector)

    def query(self, text):
        if self.broken:
            raise RuntimeError("native failure")
        self.queries += 1
        return self._vector(text, -1)

    def document(self, title, text):
        if self.broken:
            raise RuntimeError("native failure")
        self.documents += 1
        return self._vector(text, -2)


class ByMeaning(unittest.TestCase):
    """Search by meaning, with a stand-in for the encoder. The real one is measured in the evaluation."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.ideas = Ideas()
        self.store = self.open()

    def open(self, ideas=None, tag="one"):
        ideas = ideas or self.ideas
        return Store(self.home / "db.sqlite3", self.home / "archive", meaning=archive.Meaning(lambda: ideas, tag))

    def put(self, name, raw, store=None, title="An item"):
        store = store or self.store
        key = store.add("owner", "sky", title, name, len(raw), None, 100.0)
        store.take(store.item("owner", key), io.BytesIO(raw))
        store.wait()
        return store.item("owner", key)

    def vectors(self, key=None):
        return self.store.run("SELECT COUNT(*) FROM archive_vectors" + (" WHERE item=?" if key else ""), (key,) if key else ())[0][0]

    def test_an_item_removed_while_it_is_being_read_keeps_no_text(self):
        read, removed, reader = threading.Event(), threading.Event(), archive.READERS["txt"]

        def slow(path, cut=None):
            pages = reader(path, cut)
            read.set()
            removed.wait(10)
            return pages

        with mock.patch.dict(archive.READERS, txt=slow):
            key = self.store.add("owner", "sky", "Exam note", "note.txt", 20, None, 100.0)
            self.store.take(self.store.item("owner", key), io.BytesIO(b"The pass mark is 70."))
            self.assertTrue(read.wait(10))
            self.store.remove(key)
            removed.set()
            self.store.wait()
        self.assertIsNone(self.store.item("owner", key))
        self.assertEqual([(0,)], self.store.run("SELECT COUNT(*) FROM archive_parts WHERE item=?", (key,)))
        self.assertEqual((0, 0), (self.vectors(key), self.ideas.documents))
        self.assertEqual([], self.store.find("owner", ["sky"], "pass mark"))
        self.assertFalse((self.home / "archive" / key).exists())

    def test_the_same_thing_in_other_words_or_the_other_language_is_found(self):
        handout = self.put("handout.pdf", HANDOUT.read_bytes())
        self.assertEqual(5, self.vectors(handout["id"]))
        for asked in ("What score do I need to clear the exam?", "पास होने के लिए कितने अंक चाहिए?"):
            hit = self.store.find("owner", ["sky"], asked)[0]
            self.assertEqual((handout["id"], 4.0, [], 0.0), (hit["item"]["id"], hit["place"], hit["marks"], hit["score"]), asked)
            self.assertGreaterEqual(hit["near"], archive.CLOSE)
        # By words alone neither is found.
        plain = Store(self.home / "db.sqlite3", self.home / "archive")
        self.assertEqual([], plain.find("owner", ["sky"], "What score do I need to clear the exam?"))

    def test_the_best_match_by_words_stays_first_and_a_match_both_ways_comes_next(self):
        self.put("handout.pdf", HANDOUT.read_bytes())
        self.put("late.txt", b"A log book handed in late is marked down. Ask the duty trainer about the deadline.")
        hits = self.store.find("owner", ["sky"], "How many marks does a late log book lose?")
        self.assertEqual(4.0, hits[0]["place"])
        self.assertIn("late", hits[0]["marks"])
        self.assertEqual("late.txt"[-3:], hits[1]["item"]["ext"])
        self.assertTrue(all(h["near"] is None or h["near"] >= archive.CLOSE for h in hits))

    def test_a_word_or_two_that_the_archive_holds_is_looked_up_by_words_alone(self):
        self.put("handout.pdf", HANDOUT.read_bytes())
        self.put("late.txt", b"The exam is on Friday.")
        before = self.ideas.queries
        hits = self.store.find("owner", ["sky"], "pass mark")
        self.assertEqual(([4.0], before), ([h["place"] for h in hits], self.ideas.queries))
        self.assertTrue(all(h["marks"] for h in hits))
        # Two words the archive does not hold are still matched by meaning.
        self.assertEqual({"txt", "pdf"}, {h["item"]["ext"] for h in self.store.find("owner", ["sky"], "score needed")})
        # And a whole question is matched both ways.
        self.assertIn("txt", [h["item"]["ext"] for h in self.store.find("owner", ["sky"], "What is the pass mark for the practical?")])

    def test_another_subject_and_a_question_with_no_subject_find_nothing(self):
        self.put("handout.pdf", HANDOUT.read_bytes())
        before = self.ideas.queries
        self.assertEqual([], self.store.find("owner", ["sky"], "pizza recipe with mushrooms"))
        self.assertEqual([], self.store.find("owner", ["sky"], "what is this?"))
        self.assertEqual(before + 1, self.ideas.queries)  # the second question was never sent to the encoder

    def test_vectors_follow_their_passages(self):
        note = self.put("a.txt", b"The bus leaves at noon.")
        self.assertEqual((1, 1), (self.vectors(note["id"]), self.ideas.documents))
        self.store.reread(note["id"])
        self.store.wait()
        self.assertEqual(1, self.vectors(note["id"]))
        self.store.remove(note["id"])
        self.assertEqual(0, self.vectors())

    def test_a_file_just_uploaded_is_read_before_another_files_vectors_are_finished(self):
        gate, seen = threading.Event(), []

        class Slow(Ideas):
            def document(self, title, text):
                seen.append(title)
                gate.wait(5)
                return super().document(title, text)

        store = self.open(Slow())
        long = "\n\n".join(f"Paragraph {n}. " + "The bus leaves at noon and the torch is red. " * 40 for n in range(6)).encode()
        first = store.add("owner", "sky", "Long notes", "long.txt", len(long), None, 100.0)
        store.take(store.item("owner", first), io.BytesIO(long))
        for _ in range(200):
            if seen:
                break
            threading.Event().wait(.01)
        self.assertEqual(["Long notes"], seen)  # its first vector is being made
        self.assertGreater(len(store.parts(first)), 3)
        read = store.read
        store.read = lambda key: (seen.append("read"), read(key))[1]
        second = store.add("owner", "sky", "Short note", "short.txt", 20, None, 101.0)
        store.take(store.item("owner", second), io.BytesIO(b"The pass mark is 70."))
        gate.set()
        store.wait()
        # The short note was read after one more passage at most, not after all of the long one's.
        self.assertLessEqual(seen.index("read"), 2, seen)
        self.assertEqual(len(store.parts(first)) + 1, store.run("SELECT COUNT(*) FROM archive_vectors")[0][0])
        self.assertEqual(archive.READY, store.item("owner", second)["state"])

    def test_passages_read_before_the_encoder_came_or_by_another_one_get_their_vectors_at_start(self):
        plain = Store(self.home / "db.sqlite3", self.home / "archive")
        note = self.put("a.txt", b"The pass mark is 70 percent.", store=plain)
        self.assertEqual(0, self.vectors())
        again = self.open()
        again.wait()
        self.assertEqual(1, self.vectors(note["id"]))
        self.assertEqual(note["id"], again.find("owner", ["sky"], "exam score needed")[0]["item"]["id"])
        other = self.open(tag="two")
        self.assertEqual(note["id"], other.find("owner", ["sky"], "pass mark")[0]["item"]["id"])  # by words, at once
        other.wait()
        self.assertEqual([("two",)], other.run("SELECT tag FROM archive_vectors"))

    def test_an_encoder_that_fails_leaves_search_by_words_working(self):
        broken = self.open(Ideas(broken=True))
        note = self.put("a.txt", b"The pass mark is 70 percent.", store=broken)
        self.assertEqual((archive.READY, 0), (note["state"], self.vectors()))
        self.assertTrue(broken.meaning.off)
        self.assertEqual(note["id"], broken.find("owner", ["sky"], "pass mark")[0]["item"]["id"])
        self.assertEqual([], broken.find("owner", ["sky"], "exam score needed"))

    def test_the_server_lends_the_lesson_search_encoder_and_does_without_when_its_files_are_absent(self):
        from unittest import mock
        from learning import server

        class Finder:
            def __init__(self, encoder):
                self.lock, self.encoder, self.disabled, self.loads = threading.Lock(), None, False, 0
                self._given = encoder

            def _load(self):
                self.loads += 1
                self.encoder = self._given

        with mock.patch.object(server, "ROOT", self.home):
            self.assertIsNone(server.meaning(Finder(self.ideas)))
            (self.home / ".local/gemma/onnx").mkdir(parents=True)
            (self.home / ".local/gemma/onnx/model_q4.onnx_data").write_bytes(b"")
            finder = Finder(self.ideas)
            lent = server.meaning(finder)
        self.assertEqual((0, 12), (finder.loads, len(lent.tag)))  # nothing is loaded until it is first needed
        self.assertEqual(1.0, round(float(lent.query("exam score") @ lent.document("", "The pass mark")), 3))
        lent.query("bus")
        self.assertEqual((1, self.ideas), (finder.loads, finder.encoder))

    def test_the_tutor_is_given_the_passage_a_reworded_question_means(self):
        chat = Chat()
        app = create_app(self.home / "app", clock=lambda: 1_800_000_000, teacher_code="246810", speaker=chat,
                         shelf=dict(meaning=archive.Meaning(lambda: self.ideas, "one")))
        app.testing = True
        c = app.test_client()
        c.get("/api/state")
        for route, payload in (("reset", dict(confirm=True)), ("path", dict(course="sky")), ("teacher/enter", dict(code="246810"))):
            self.assertEqual(200, c.post("/api/" + route, json=payload).status_code)
        raw = HANDOUT.read_bytes()
        made = c.post("/api/teacher/archive", json=dict(course="sky", title="Visit handout", name="handout.pdf", size=len(raw))).json
        self.assertEqual(200, c.put(f"/api/teacher/archive/{made['id']}/file", data=raw).status_code)
        app.extensions["archive"].wait()
        asked = "What score do I need to clear the exam?"
        hits = c.post("/api/archive/find", json=dict(q=asked)).json["hits"]
        self.assertEqual((made["id"], 4.0, []), (hits[0]["item"]["id"], hits[0]["place"], hits[0]["marks"]))
        chat.reply = lambda content: dict(working="", relation="covered", language="en", check="", parts=[
            dict(text="You need 70 percent.", basis="course", section=numbered(content, "The pass mark is 70 percent."),
                 quote="the pass mark is 70 percent.")])
        got = c.post("/api/ask", json=dict(lesson="phases", at=12, q=asked)).json
        self.assertEqual(("ai", "The pass mark is 70 percent."), (got["mode"], got["parts"][0]["quote"]))
        self.assertEqual((made["id"], 4.0), (got["sources"][0]["item"], got["sources"][0]["start"]))


class Routes(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.now = 1_800_000_000
        self.app, self.c = self.open()
        self.store = self.app.extensions["archive"]

    def open(self, **options):
        app = create_app(self.home, clock=lambda: self.now, teacher_code="246810", **options)
        app.testing = True
        client = app.test_client()
        client.get("/api/state")
        self.post("reset", client=client, confirm=True)
        self.post("path", client=client, course="sky")
        self.post("teacher/enter", client=client, code="246810")
        return app, client

    def post(self, route, status=200, client=None, **payload):
        response = (client or self.c).post("/api/" + route, json=payload)
        self.assertEqual(status, response.status_code, (route, response.json))
        return response.json

    def upload(self, path, title="Visit handout", course="sky", status=200, client=None, raw=None, name=None, **more):
        raw = path.read_bytes() if raw is None else raw
        made = self.post("teacher/archive", client=client, course=course, title=title, name=name or path.name, size=len(raw), **more)
        response = (client or self.c).put(f"/api/teacher/archive/{made['id']}/file", data=raw,
                                          content_type="application/octet-stream")
        self.assertEqual(status, response.status_code, response.json)
        self.app.extensions["archive"].wait()
        return made["id"] if status == 200 else response.json

    def listed(self, client=None):
        return {i["id"]: i for i in (client or self.c).get("/api/teacher/archive").json["items"]}

    def test_a_trainer_uploads_and_a_trainee_of_the_course_finds_it(self):
        key = self.upload(HANDOUT)
        mine = self.listed()[key]
        self.assertEqual(("ready", "document", "page", 4.0, 5, "The night sky", True, True),
                         tuple(mine[k] for k in ("state", "kind", "unit", "size", "passages", "courseTitle", "searchable", "inline")))
        shelf = self.c.get("/api/archive").json["items"]
        self.assertEqual([key], [i["id"] for i in shelf])
        self.assertNotIn("state", shelf[0])
        self.assertEqual(1, self.c.get("/api/state").json["archive"])
        found = self.post("archive/find", q="When does the bus leave?")["hits"]
        self.assertEqual((key, 1.0, ["bus", "leaves"]), (found[0]["item"]["id"], found[0]["place"], found[0]["marks"]))
        self.assertIn("The bus leaves at 18:30 and does not wait.", found[0]["text"])
        opened = self.c.get(f"/api/archive/{key}").json
        self.assertEqual([1, 2, 3, 3, 4], [int(p["place"]) for p in opened["parts"]])
        self.assertFalse(opened["captions"])

    def test_a_file_longer_than_is_read_tells_the_trainer_and_the_trainee(self):
        with mock.patch.object(archive, "PAGES", 2):
            key = self.upload(HANDOUT)
        whole = self.upload(NOTES, title="Glossary")
        mine = self.listed()
        self.assertEqual(((True, 2.0, "ready"), (False, "ready")),
                         (tuple(mine[key][k] for k in ("cut", "size", "state")), tuple(mine[whole][k] for k in ("cut", "state"))))
        opened = self.c.get(f"/api/archive/{key}").json
        self.assertEqual((True, 2.0, [1, 2]), (opened["item"]["cut"], opened["item"]["size"],
                                               sorted({int(p["place"]) for p in opened["parts"]})))
        self.assertFalse(self.c.get(f"/api/archive/{whole}").json["item"]["cut"])

    def test_the_original_file_is_served_as_itself_and_can_be_read_in_ranges(self):
        key = self.upload(HANDOUT)
        got = self.c.get(f"/archive/{key}/file")
        self.assertEqual((200, "application/pdf", HANDOUT.read_bytes()), (got.status_code, got.mimetype, got.data))
        self.assertEqual("inline; filename=\"Visit handout.pdf\"", got.headers["Content-Disposition"])
        self.assertEqual("nosniff", got.headers["X-Content-Type-Options"])
        self.assertIn("sandbox", got.headers["Content-Security-Policy"])
        self.assertIn("no-store", got.headers["Cache-Control"])
        part = self.c.get(f"/archive/{key}/file", headers={"Range": "bytes=10-19"})
        self.assertEqual((206, HANDOUT.read_bytes()[10:20]), (part.status_code, part.data))
        notes = self.upload(NOTES, title='Notes: "glossary" / formulas')
        got = self.c.get(f"/archive/{notes}/file")
        self.assertTrue(got.headers["Content-Disposition"].startswith("attachment;"), got.headers["Content-Disposition"])
        self.assertNotIn("/", got.headers["Content-Disposition"].split("filename=")[1])

    def test_only_a_trainer_manages_the_archive(self):
        key = self.upload(HANDOUT)
        stranger = self.app.test_client()
        for call, route in ((stranger.get, "/api/teacher/archive"), (stranger.get, f"/api/teacher/archive/{key}"),
                            (stranger.get, f"/api/teacher/archive/{key}/file"), (stranger.delete, f"/api/teacher/archive/{key}")):
            self.assertEqual(403, call(route).status_code, route)
        self.assertEqual(403, stranger.post("/api/teacher/archive", json=dict(course="sky", title="x", name="a.txt", size=4)).status_code)
        self.assertEqual(403, stranger.put(f"/api/teacher/archive/{key}/file", data=b"text").status_code)
        self.assertEqual(403, stranger.put(f"/api/teacher/archive/{key}/captions", data=b"WEBVTT").status_code)
        self.assertEqual("ready", self.listed()[key]["state"])

    def test_another_browsers_class_and_an_unjoined_course_see_nothing(self):
        key = self.upload(HANDOUT)
        maps = self.upload(NOTES, title="Map notes", course="maps")
        self.assertEqual([key], [i["id"] for i in self.c.get("/api/archive").json["items"]])
        self.assertEqual(404, self.c.get(f"/api/archive/{maps}").status_code)
        self.assertEqual(404, self.c.get(f"/archive/{maps}/file").status_code)
        self.assertEqual([], self.post("archive/find", q="craters along the terminator")["hits"])
        self.post("archive/find", 400, q="craters along the terminator", course="maps")
        other = self.app.test_client()
        other.get("/api/state")
        self.post("reset", client=other, confirm=True)
        self.post("path", client=other, course="sky")
        self.assertEqual([], other.get("/api/archive").json["items"])
        self.assertEqual(404, other.get(f"/api/archive/{key}").status_code)
        self.assertEqual(404, other.get(f"/archive/{key}/file").status_code)
        self.assertEqual([], self.post("archive/find", client=other, q="pass mark")["hits"])
        self.post("teacher/enter", client=other, code="246810")
        self.assertEqual({}, self.listed(other))
        self.assertEqual(404, other.delete(f"/api/teacher/archive/{key}").status_code)
        self.assertEqual(404, other.put(f"/api/teacher/archive/{key}/captions", data=b"WEBVTT").status_code)
        # Joining the course brings its items in.
        self.post("path", course="maps")
        self.assertEqual({key, maps}, {i["id"] for i in self.c.get("/api/archive").json["items"]})

    def test_a_trainee_without_a_record_has_no_archive(self):
        self.upload(HANDOUT)
        fresh = self.app.test_client()
        self.assertEqual(400, fresh.get("/api/archive").status_code)
        self.assertEqual(400, fresh.post("/api/archive/find", json=dict(q="pass mark")).status_code)

    def test_an_item_that_failed_or_is_still_arriving_is_not_shown_to_trainees(self):
        made = self.post("teacher/archive", course="sky", title="Half sent", name="a.pdf", size=900)
        broken = self.upload(HANDOUT, title="Broken", raw=b"%PDF-1.7\n" + b"nothing " * 40)
        states = {i["title"]: (i["state"], i["note"]) for i in self.listed().values()}
        self.assertEqual({"Half sent": ("empty", ""), "Broken": ("failed", "archive_unreadable")}, states)
        self.assertEqual([], self.c.get("/api/archive").json["items"])
        self.assertEqual(404, self.c.get(f"/api/archive/{broken}").status_code)
        self.assertEqual(404, self.c.get(f"/archive/{made['id']}/file").status_code)
        self.assertEqual(0, self.c.get("/api/state").json["archive"])

    def test_what_a_trainer_sends_is_checked(self):
        bad = [dict(course="nowhere", title="x", name="a.txt", size=4), dict(course="sky", title="", name="a.txt", size=4),
               dict(course="sky", title="x", name="a.exe", size=4), dict(course="sky", title="x", name="a.txt", size=0),
               dict(course="sky", title="x", name="a.txt", size=4, session="no such class"),
               dict(course="sky", title="x", name="a.txt", size=10**12)]
        codes = [self.post("teacher/archive", 413 if p["size"] > 10**9 else 400, **p)["code"] for p in bad]
        self.assertEqual(["archive_course", "archive_title", "archive_type", "archive_empty", "archive_class", "archive_large"], codes)
        self.assertEqual({}, self.listed())
        refused = self.upload(HANDOUT, name="handout.docx", status=400)
        self.assertEqual("archive_type", refused["code"])
        self.assertEqual({}, self.listed())
        self.assertEqual([], list((self.home / "archive").glob("*")))
        self.assertEqual(404, self.c.put("/api/teacher/archive/0000000000000000/file", data=b"x").status_code)
        # A form post is not an upload, and an upload is not a form post.
        self.assertEqual(415, self.c.post("/api/teacher/archive", data=b"x", content_type="application/pdf").status_code)

    def test_an_upload_larger_than_the_limit_is_refused(self):
        self.app, client = self.open(shelf=dict(file_mb=.02, total_mb=1))
        refused = self.post("teacher/archive", 413, client=client, course="sky", title="Big", name="handout.pdf", size=HANDOUT.stat().st_size)
        self.assertEqual("archive_large", refused["code"])
        made = self.post("teacher/archive", client=client, course="sky", title="Big", name="handout.pdf", size=19_000)
        sent = client.put(f"/api/teacher/archive/{made['id']}/file", data=HANDOUT.read_bytes())
        self.assertEqual(413, sent.status_code)
        self.assertEqual({}, self.listed(client))
        self.assertEqual(20_000, client.get("/api/teacher/archive").json["limits"]["fileBytes"])

    def test_an_item_is_renamed_moved_and_removed(self):
        key = self.upload(HANDOUT)
        self.assertEqual("Visit pack", self.post(f"teacher/archive/{key}", title="  Visit   pack ")["title"])
        moved = self.post(f"teacher/archive/{key}", course="maps")
        self.assertEqual(("maps", "Visit pack"), (moved["course"], moved["title"]))
        self.assertEqual([], self.c.get("/api/archive").json["items"])  # not enrolled in maps
        for bad, code in ((dict(title=""), "archive_title"), (dict(course="nowhere"), "archive_course"),
                          (dict(session="nope"), "archive_class"), (dict(state="ready"), "invalid")):
            self.assertEqual(code, self.post(f"teacher/archive/{key}", 400, **bad)["code"])
        gone = self.c.delete(f"/api/teacher/archive/{key}")
        self.assertEqual((200, []), (gone.status_code, gone.json["items"]))
        self.assertFalse((self.home / "archive" / key).exists())
        self.assertEqual(404, self.c.delete(f"/api/teacher/archive/{key}").status_code)

    def test_pages_that_could_not_be_read_are_counted_for_the_trainer_and_the_trainee(self):
        raw = crafted([("Helvetica", None, [b"Sub: iGOT Karmayogi Platform for all staff"]),
                       ("ABCDEE+KrutiDev100Wide", None, [b"egkys[kkdkj dk dk;kZy;"])],
                      [],  # a page with nothing drawn as text, as a scan is
                      [("Helvetica", None, [b"Every employee completes six hours of training each year."])])
        key = self.upload(None, raw=raw, name="circular.pdf", title="Old circular")
        mine = self.listed()[key]
        self.assertEqual(("ready", 3.0, 2, 1, [1]), tuple(mine[k] for k in ("state", "size", "passages", "blank", "lost")))
        seen = self.c.get(f"/api/archive/{key}").json
        self.assertEqual((1, [1], [1.0, 3.0]), (seen["item"]["blank"], seen["item"]["lost"], [p["place"] for p in seen["parts"]]))
        self.assertNotIn("egkys", " ".join(p["text"] for p in seen["parts"]))
        whole = self.upload(HANDOUT)
        whole = self.listed()[whole]
        self.assertEqual((0, []), (whole["blank"], whole["lost"]))
        scan = io.BytesIO()
        Image.new("RGB", (60, 80), "white").save(scan, "PDF")
        kept = self.upload(None, raw=scan.getvalue(), name="scan.pdf", title="A scan")
        kept = self.listed()[kept]
        self.assertEqual(("kept", 1, []), (kept["state"], kept["blank"], kept["lost"]))

    def test_a_hindi_circular_is_found_and_its_own_words_are_marked(self):
        key = self.upload(CIRCULAR, title="यात्रा निर्देश")
        self.assertEqual(("hi", 2.0, 0, []), tuple(self.listed()[key][k] for k in ("lang", "size", "blank", "lost")))
        hit = self.post("archive/find", q="डेक जमीन से कितना ऊंचा है")["hits"][0]
        self.assertEqual((key, 2.0), (hit["item"]["id"], hit["place"]))
        # The question left the dots out. The page's own spelling is what gets marked.
        self.assertEqual(["ऊँचा", "ज़मीन", "डेक"], hit["marks"])

    def test_a_trainer_sees_what_was_read(self):
        key = self.upload(HANDOUT)
        seen = self.c.get(f"/api/teacher/archive/{key}").json
        self.assertEqual(5, len(seen["parts"]))
        self.assertIn("The pass mark is 70 percent.", seen["parts"][4]["text"])
        self.assertEqual(HANDOUT.read_bytes(), self.c.get(f"/api/teacher/archive/{key}/file").data)

    @unittest.skipUnless(TOOLS, "needs ffmpeg and ffprobe")
    def test_a_class_recording_is_attached_to_its_class_and_gets_captions(self):
        klass = self.post("teacher/sessions", title="Briefing class", course="sky", start="2027-01-13T17:00", minutes=30, provider="zoom")
        other = self.post("teacher/sessions", title="Map class", course="maps", start="2027-01-13T17:00", minutes=30, provider="zoom")
        self.post("teacher/archive", 400, course="sky", title="x", name="a.mp4", size=9, session=other["id"])
        film = self.upload(FILM, title="Briefing class recording", session=klass["id"])
        mine = self.listed()[film]
        self.assertEqual(("kept", "recording", "time", True, klass["id"], "Briefing class", None),
                         tuple(mine[k] for k in ("state", "kind", "unit", "video", "session", "sessionTitle", "cost")))
        sent = self.c.put(f"/api/teacher/archive/{film}/captions", data=CAPTIONS.read_bytes(), content_type="text/vtt")
        self.assertEqual((200, "ready", "captions", 7), (sent.status_code, sent.json["state"], sent.json["words"], sent.json["passages"]))
        bad = self.c.put(f"/api/teacher/archive/{film}/captions", data=b"not captions")
        self.assertEqual((400, "archive_captions"), (bad.status_code, bad.json["code"]))
        self.assertEqual("ready", self.listed()[film]["state"])
        handout = self.upload(HANDOUT, session=klass["id"])
        # The class is upcoming: the trainee sees it with its material. After it ends it stays listed for the same reason.
        for now in (1_900_000_000, 1_800_000_000):
            self.now = now
            shown = [s for s in self.c.get("/api/state").json["sessions"] if s["id"] == klass["id"]]
            self.assertEqual([dict(id=film, kind="recording", title="Briefing class recording", course="sky"),
                              dict(id=handout, kind="document", title="Visit handout", course="sky")], shown[0]["material"], now)
        track = self.c.get(f"/archive/{film}/captions.vtt")
        self.assertEqual((200, "text/vtt"), (track.status_code, track.mimetype))
        self.assertTrue(self.c.get(f"/api/archive/{film}").json["captions"])
        hit = self.post("archive/find", q="rhodopsin")["hits"][0]
        self.assertEqual((film, "time"), (hit["item"]["id"], hit["item"]["unit"]))
        part = self.c.get(f"/archive/{film}/file", headers={"Range": "bytes=0-99"})
        self.assertEqual((206, "video/mp4", 100), (part.status_code, part.mimetype, len(part.data)))
        # Moving the recording to another course drops the class it was filed under.
        self.assertIsNone(self.post(f"teacher/archive/{film}", course="maps")["session"])
        self.assertEqual(404, self.c.get(f"/archive/{handout}/captions.vtt").status_code)
        # A class that is removed leaves its material in the archive, filed under no class.
        self.c.delete(f"/api/teacher/sessions/{klass['id']}")
        self.assertIsNone(self.listed()[handout]["session"])

    @unittest.skipUnless(TOOLS, "needs ffmpeg and ffprobe")
    def test_a_transcript_is_offered_with_its_price_and_made_on_request(self):
        film = self.upload(FILM)
        self.assertEqual("archive_scribe_off", self.post(f"teacher/archive/{film}/transcribe", 404)["code"])
        heard = Listener()
        self.app, client = self.open(scribe=heard, shelf=dict(minutes=5, price=.49))
        film = self.upload(FILM, client=client)
        listing = client.get("/api/teacher/archive").json
        self.assertEqual(dict(on=True, minutes=5.0, price=.49), listing["transcribe"])
        self.assertEqual(dict(minutes=2.3, rupees=1.11), listing["items"][0]["cost"])
        started = self.post(f"teacher/archive/{film}/transcribe", client=client)
        self.assertEqual("hearing", started["state"])
        self.app.extensions["archive"].wait()
        done = self.listed(client)[film]
        self.assertEqual(("ready", "speech", None), (done["state"], done["words"], done["cost"]))
        self.assertEqual(len(archive.cuts(FILM, archive.length(FILM))), len(heard.heard))
        self.assertEqual("archive_state", self.post(f"teacher/archive/{film}/transcribe", 400, client=client)["code"])
        self.assertAlmostEqual(5 - 136.07 / 60, client.get("/api/teacher/archive").json["transcribe"]["minutes"], places=1)

    def test_a_document_that_failed_can_be_read_again(self):
        key = self.upload(HANDOUT)
        self.assertEqual("archive_state", self.post(f"teacher/archive/{key}/read", 400)["code"])
        self.store.run("UPDATE archive SET state='failed', note='archive_unreadable' WHERE id=?", (key,))
        self.assertEqual("reading", self.post(f"teacher/archive/{key}/read")["state"])
        self.store.wait()
        self.assertEqual("ready", self.listed()[key]["state"])


class Chat:
    """Stands in for the chat service: answers with what it is given, and keeps what it was sent."""

    def __init__(self):
        self.reply, self.chats = None, []

    def chat(self, instruction, content, schema, **kw):
        self.chats.append(dict(instruction=instruction, content=content, **kw))
        reply = self.reply(content) if callable(self.reply) else self.reply
        return copy.deepcopy(reply), dict(model="stand-in", elapsed_ms=1, input_tokens=9, output_tokens=5)


def numbered(prompt, words):
    """The number the tutor's material gives to the section holding these words."""
    text = prompt if type(prompt) is str else prompt[0]["text"]
    before = text[:text.index(words)]
    return int(before[before.rindex("\n[") + 2:].split("]")[0])


class Tutor(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.chat = Chat()
        self.app, self.c = self.open(self.chat)

    def open(self, speaker):
        app = create_app(self.home, clock=lambda: 1_800_000_000, teacher_code="246810", speaker=speaker)
        app.testing = True
        client = app.test_client()
        client.get("/api/state")
        for route, payload in (("reset", dict(confirm=True)), ("path", dict(course="sky")), ("teacher/enter", dict(code="246810"))):
            self.assertEqual(200, client.post("/api/" + route, json=payload).status_code)
        return app, client

    def upload(self, path, title, course="sky"):
        raw = path.read_bytes()
        made = self.c.post("/api/teacher/archive", json=dict(course=course, title=title, name=path.name, size=len(raw))).json
        self.assertEqual(200, self.c.put(f"/api/teacher/archive/{made['id']}/file", data=raw).status_code)
        self.app.extensions["archive"].wait()
        return made["id"]

    def ask(self, status=200, **payload):
        response = self.c.post("/api/ask", json={"lesson": "phases", "at": 12, **payload})
        self.assertEqual(status, response.status_code, response.json)
        return response.json

    def answer(self, text, words, quote):
        self.chat.reply = lambda content: dict(working="", relation="covered", language="en", check="", parts=[
            dict(text=text, basis="course", section=numbered(content, words), quote=quote)])

    def test_an_answer_from_a_handout_names_its_page(self):
        handout = self.upload(HANDOUT, "Visit handout")
        self.upload(NOTES, "Map notes", course="maps")
        self.answer("You need 70 percent to pass.", "The pass mark is 70 percent.", "the pass mark is 70 percent.")
        got = self.ask(q="What is the pass mark for the practical test?")
        self.assertEqual("ai", got["mode"])
        self.assertEqual([dict(text="You need 70 percent to pass.", basis="course", n=got["sources"][0]["n"],
                               quote="The pass mark is 70 percent.")], got["parts"])
        self.assertEqual(dict(kind="document", item=handout, unit="page", name="Visit handout", title="Page 4", start=4.0, end=4.0,
                              here=False, image=None, visual=""),
                         {k: v for k, v in got["sources"][0].items() if k not in ("n", "topic")})
        sent = self.chat.chats[0]
        self.assertIn("\nDocument: Visit handout\n", sent["content"])
        self.assertIn("] Page 4\nText: Assessment\n", sent["content"])
        self.assertIn("Some sections come from the class archive", sent["instruction"])
        self.assertIn('paused at 0:12, in the section', sent["content"])
        # Another course's material is not this course's.
        self.assertNotIn("Map notes", sent["content"])
        self.assertEqual([], got["hinted"])

    def test_a_quote_the_page_does_not_hold_is_not_shown_as_the_handouts(self):
        self.upload(HANDOUT, "Visit handout")
        self.answer("You need 60 percent to pass.", "The pass mark is 70 percent.", "The pass mark is 60 percent.")
        got = self.ask(q="What is the pass mark for the practical test?")
        self.assertEqual([("beyond", 0, "")], [(p["basis"], p["n"], p["quote"]) for p in got["parts"]])
        self.assertEqual([], got["sources"])

    def test_without_the_archive_the_tutor_is_told_nothing_about_it(self):
        self.answer("Half of it is lit.", "the Sun lights half of it", "the Sun lights half of it")
        self.ask(q="How much of the Moon is lit?")
        self.assertNotIn("class archive", self.chat.chats[0]["instruction"])
        self.assertNotIn("Document:", self.chat.chats[0]["content"])

    def test_without_a_model_the_matching_page_is_quoted(self):
        self.app, self.c = self.open(None)
        handout = self.upload(HANDOUT, "Visit handout")
        got = self.ask(q="How many marks does the log book carry?")
        self.assertEqual("course", got["mode"])
        first = got["sources"][0]
        self.assertEqual((handout, "page", 4.0), (first["item"], first["unit"], first["start"]))
        self.assertIn("log book", got["parts"][0]["quote"])

    def test_asked_beside_a_page_the_tutor_knows_the_page(self):
        handout = self.upload(HANDOUT, "Visit handout")
        self.answer("Red light only, after 19:30.", "Only red light is allowed", "Only red light is allowed on the observing deck after 19:30.")
        got = self.ask(item=handout, at=2, lesson=None, q="What does this page say about torches?")
        source, = got["sources"]
        self.assertEqual((handout, True, "Page 2"), (source["item"], source["here"], source["title"]))
        sent = self.chat.chats[0]["content"]
        self.assertIn('The learner has the document "Visit handout" open at page 2.', sent)
        # The open page and its neighbours are given even when the question names nothing on them.
        for page in ("Page 1", "Page 2", "Page 3"):
            self.assertIn(f"] {page}\nText:", sent)
        # The course's lessons are still there to answer from.
        self.assertIn("\nLesson: Why the Moon changes shape\n", sent)
        for bad in (dict(at=0), dict(at=5), dict(at=2.5), dict(at="2"), dict(item="0000000000000000"), dict(item=7),
                    dict(frame=True)):
            self.ask(404 if "item" in bad else 400, **{"item": handout, "at": 2, "lesson": None, "q": "What is on this page?", **bad})

    @unittest.skipUnless(TOOLS, "needs ffmpeg and ffprobe")
    def test_asked_beside_a_class_recording_the_tutor_gets_that_minute_and_its_picture(self):
        film = self.upload(FILM, "Briefing class")
        self.assertEqual(200, self.c.put(f"/api/teacher/archive/{film}/captions", data=CAPTIONS.read_bytes()).status_code)
        self.answer("Rhodopsin, the pigment in the rod cells.", "The rods use a pigment called rhodopsin",
                    "The rods use a pigment called rhodopsin, and bright white light bleaches it.")
        got = self.ask(item=film, at=20.5, lesson=None, frame=True, q="Which pigment is this about?")
        source, = got["sources"]
        self.assertEqual(("recording", film, "time", True, "0:14"), tuple(source[k] for k in ("kind", "item", "unit", "here", "title")))
        self.assertTrue(14 < source["start"] < 16 and 36 < source["end"] < 38)
        sent = self.chat.chats[0]["content"]
        self.assertEqual("image_url", sent[1]["type"])
        self.assertIn('The learner has the class recording "Briefing class" open, paused at 0:20.', sent[0]["text"])
        self.assertIn("\nClass recording: Briefing class\n", sent[0]["text"])
        self.assertRegex(sent[0]["text"], r"\[\d+\] 0:14 to 0:36\nSaid: First, red light\.")
        self.ask(400, item=film, at=140, lesson=None, q="What is said here?")
        # From a lesson of the course the same recording is found by the question.
        got = self.ask(q="Which pigment does white light bleach?")
        self.assertEqual((film, False), (got["sources"][0]["item"], got["sources"][0]["here"]))
        # A document has no picture to send.
        handout = self.upload(HANDOUT, "Visit handout")
        self.assertEqual("ask_no_frame", self.ask(400, item=handout, at=1, lesson=None, frame=True, q="What is this?")["code"])

    def test_the_archive_of_a_course_the_learner_has_not_joined_cannot_be_asked_about(self):
        notes = self.upload(NOTES, "Map notes", course="maps")
        self.ask(400, item=notes, at=1, lesson=None, q="What is the focal ratio?")
        self.assertEqual([], self.chat.chats)


if __name__ == "__main__":
    unittest.main()
