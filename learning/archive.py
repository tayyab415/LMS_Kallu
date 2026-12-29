"""The class archive: recordings and study material a trainer uploads, read into passages.

A passage keeps its place: a page of a document, a slide of a deck, a stretch of a recording.
A trainee searches the passages, opens the item at that place, and the tutor quotes them the
way it quotes a lesson. Nothing here talks to a browser. The routes are in learning/archive_routes.py.

A recording gets its words from a captions file, or from the speech service a piece at a time.
A document's words are its own text. A scanned page has none: the file is kept and opened,
and it is not searched.
"""
from __future__ import annotations

import codecs
from collections import Counter
from contextlib import closing
import html
import itertools
import json
import logging
import math
import os
from pathlib import Path
import queue
import re
import secrets
import shutil
import sqlite3
import subprocess
import tempfile
import threading
import unicodedata
import zipfile
from xml.etree import ElementTree

from . import ask

RECORDINGS = {"mp4": "video/mp4", "webm": "video/webm", "m4a": "audio/mp4", "mp3": "audio/mpeg", "wav": "audio/wav"}
DOCUMENTS = {"pdf": "application/pdf",
             "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
             "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
             "txt": "text/plain; charset=utf-8", "md": "text/plain; charset=utf-8"}
TYPES = {**RECORDINGS, **DOCUMENTS}
# A browser shows these in the page. Anything else is handed over as a download.
INLINE = {"pdf", "mp4", "webm", "m4a", "mp3", "wav"}
TITLE = 120            # characters in an item's title
PASSAGE = 800          # characters in one passage of a document
SPAN = 30              # seconds of a recording in one passage
PAGES = 1500           # pages, slides or parts read from one document
TEXT = 4_000_000       # characters read from one item
CAPTIONS = 2_000_000   # bytes of a captions file
PIECE = 25             # seconds of sound sent to the speech service at once
SHORTEST = 10          # a piece is cut at a silence, but not before this many seconds
READY, KEPT, FAILED, EMPTY, ARRIVING, READING, HEARING = "ready", "kept", "failed", "empty", "arriving", "reading", "hearing"
# States a trainee can open. A kept item has no words to search: it is opened and nothing more.
OPEN = (READY, KEPT)
FIELDS = "id,owner,course,kind,title,ext,bytes,created,session,state,note,size,words,lang,lost,cut"


class Refused(ValueError):
    """An upload or a request the archive will not take. code names the reason for the page."""

    def __init__(self, text, code):
        super().__init__(text)
        self.code = code


def kind(ext):
    return "recording" if ext in RECORDINGS else "document"


def extension(name):
    """The file type by its name, or a refusal. The content is checked again once it has arrived."""
    ext = name.rsplit(".", 1)[-1].lower() if type(name) is str and "." in name else ""
    if ext not in TYPES:
        raise Refused("Upload a recording (MP4, WebM, M4A, MP3, WAV) or a document (PDF, DOCX, PPTX, text).", "archive_type")
    return ext


def sniff(path, ext):
    """True when the file's first bytes are what its name says. A renamed file of another kind is refused."""
    with open(path, "rb") as f:
        head = f.read(4096)
    if ext == "pdf":
        return head.startswith(b"%PDF-")
    if ext in ("docx", "pptx"):
        want = "word/document.xml" if ext == "docx" else "ppt/presentation.xml"
        try:
            with zipfile.ZipFile(path) as z:
                return want in z.namelist()
        except (zipfile.BadZipFile, OSError):
            return False
    if ext in ("mp4", "m4a"):
        return head[4:8] == b"ftyp"
    if ext == "webm":
        return head.startswith(b"\x1a\x45\xdf\xa3")
    if ext == "mp3":
        return head.startswith(b"ID3") or len(head) > 1 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0
    if ext == "wav":
        return head.startswith(b"RIFF") and head[8:12] == b"WAVE"
    try:
        head.decode("utf-8", "ignore" if len(head) == 4096 else "strict")
    except UnicodeDecodeError:
        return False
    return b"\x00" not in head and bool(head.strip())


# A typeset "fi" is one character in many PDFs. A reader, and a search, means the two letters.
JOINED = str.maketrans({"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl",
                        "\ufb05": "st", "\ufb06": "st", "\u00ad": ""})


def paragraphs(text):
    """Text as paragraphs of plain sentences: one space between words, a blank line between paragraphs."""
    text = text.translate(JOINED)
    text = "".join(ch for ch in text.replace("\r", "\n") if ch == "\n" or ch.isprintable() or ch in "\t‌‍")
    return [" ".join(p.split()) for p in re.split(r"\n[ \t]*\n+", text) if p.strip()]


def pieces(text, limit=PASSAGE):
    """A page cut into passages no longer than limit: at paragraph ends where it can, at sentence ends where it must.

    A paragraph break inside a passage stays a line break, so the page reads as it was written.
    """
    out, held = [], ""
    for paragraph in paragraphs(text):
        chunks, run = [], ""
        for sentence in re.split(r"(?<=[.!?।:;])\s+", paragraph) if len(paragraph) > limit else [paragraph]:
            while len(sentence) > limit:
                cut = sentence.rfind(" ", limit // 2, limit)
                cut = cut if cut > 0 else limit
                chunks += [run] if run else []
                chunks.append(sentence[:cut].strip())
                run, sentence = "", sentence[cut:].strip()
            if run and len(run) + 1 + len(sentence) > limit:
                chunks.append(run)
                run = ""
            run = f"{run} {sentence}".strip()
        chunks += [run] if run else []
        for chunk in chunks:
            if held and len(held) + 1 + len(chunk) > limit:
                out.append(held)
                held = ""
            held = f"{held}\n{chunk}" if held else chunk
    return out + [held] if held else out


def reflow(text):
    """A PDF page's lines put back into paragraphs. The file keeps where each line ends, not why.

    A line well short of the page's width, followed by one that starts like a sentence, ended a
    paragraph or was a heading. So is a short line with no full stop after a finished sentence.
    Any other line end is where the text wrapped.
    """
    lines = [line.strip() for line in text.translate(JOINED).split("\n")]
    width = max(map(len, lines), default=0)
    out = []
    for line, after in zip(lines, lines[1:] + [""]):
        out.append(line)
        if not line or not after:
            out.append("\n")
        elif len(line) < .7 * width and not after[0].islower():  # Hindi has no capitals: any Hindi letter can start a sentence
            out.append("\n\n")
        elif line[-1] in ".!?।" and len(after) < .5 * width and after[-1] not in ".!?।,;:":
            out.append("\n\n")  # a heading after a full line
        else:
            out.append(" ")
    return "".join(out)


def tongue(text):
    """"hi" when most of the letters are Devanagari, otherwise "en"."""
    letters = [ch for ch in text if ch.isalpha()]
    return "hi" if letters and sum("\u0900" <= ch <= "\u097f" for ch in letters) * 2 > len(letters) else "en"


def _xml(raw):
    # A declared entity can be made to swell without end. Office files never need one.
    if b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:
        raise Refused("That document could not be read.", "archive_unreadable")
    return ElementTree.fromstring(raw)


def _member(z, name, limit=30_000_000):
    info = z.getinfo(name)
    if info.file_size > limit:
        raise Refused("That document is too large to read.", "archive_unreadable")
    with z.open(info) as f:
        return f.read(limit + 1)[:limit]


# Hindi fonts from before Unicode. A PDF set in one gives its Hindi back as Latin letters that mean nothing.
LEGACY = re.compile(r"kruti|devlys|chanakya|shusha|shivaji|akruti|aps-?dv|naidunia|4cgandhi", re.I)
HINDI = re.compile(r"[\u0900-\u097f\u200c\u200d]+")
SIGNS = "\u0900-\u0903\u093a-\u094f\u0951-\u0957\u0962\u0963"
# What no Hindi word does: start with a vowel sign or a half ra, or carry two vowel signs in a row.
BROKEN = re.compile(f"^[{SIGNS}]|^\u0930\u094d|[\u093e-\u094c][\u093e-\u094c]")
ACTUAL = "/OrbitActual"
IDENTITY = b"""/CIDInit /ProcSet findresource begin 12 dict begin begincmap
/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def
/CMapName /Adobe-Identity-UCS def /CMapType 2 def
1 begincodespacerange <0000> <FFFF> endcodespacerange
1 beginbfrange <0000> <FFFF> <0000> endbfrange
endcmap CMapName currentdict /CMap defineresource pop end end"""


def hindi(text):
    """(the text, False), or (the text with its Hindi left out, True) when the file gave the Hindi back scrambled.

    Word and other tools can write Hindi into a PDF as shapes whose letters cannot be told again:
    a vowel sign goes missing or lands on the wrong letter, or a word falls into single letters.
    Such text looks like Hindi and says something else, so none of it is kept.

    Measured on 34,948 words of this app's own Hindi: no impossible word, and 1 word in 500 is a
    single letter. On the scrambled pages of a Word-made government PDF: 2 to 20 in 100 impossible,
    4 to 26 in 100 single. The marks are set between the two.
    """
    words = [word.strip("।॥") for word in HINDI.findall(text)]
    words = [word for word in words if word and not word.isdigit()]
    broken = sum(1 for word in words if BROKEN.search(word))
    single = sum(1 for word in words if len(word) == 1)
    if (broken >= 2 and broken * 100 >= len(words)) or (single >= 5 and single * 100 >= 8 * len(words)):
        return HINDI.sub("", text), True
    return text, False


def _actual(page, reader):
    """Puts the words a PDF says its shapes stand for in place of the shapes. True when it changed the page.

    Chrome, Word and others draw joined letters as shapes and note beside them the text they stand
    for (ActualText). The shapes alone lose vowel signs and half letters, so Hindi comes out wrong.
    The noted text is written in a font of our own that maps every code to its own character.
    """
    from pypdf.generic import (ArrayObject, ByteStringObject, ContentStream, DecodedStreamObject, DictionaryObject,
                               NameObject, NumberObject, TextStringObject)
    content = page.get_contents()
    if content is None or b"ActualText" not in content.get_data():
        return False
    content = ContentStream(content, reader, "bytes")
    resources = page["/Resources"].get_object()
    named = resources.get("/Properties") or {}
    out, open_, font, used = [], [], None, False
    for operands, operator in content.operations:
        if operator == b"Tf":
            font = list(operands)
        if operator in (b"BDC", b"BMC"):
            span = None
            if operator == b"BDC" and len(operands) == 2 and not any(open_):
                given = operands[1]
                given = named.get(given) if isinstance(given, NameObject) else given
                given = given.get_object() if given is not None else None
                if isinstance(given, dict) and "/ActualText" in given:
                    said = given["/ActualText"]
                    if not isinstance(said, str):
                        raw = bytes(said)
                        said = raw[2:].decode("utf-16-be", "replace") if raw[:2] == b"\xfe\xff" else raw.decode("latin-1")
                    span = [said.lstrip("\ufeff")]
            open_.append(span)
        elif operator == b"EMC":
            if open_:
                open_.pop()
        elif operator in (b"Tj", b"TJ", b"'", b'"') and any(open_):
            span = next(s for s in open_ if s)
            if span[0] and font:
                out += [([NameObject(ACTUAL), font[1]], b"Tf"),
                        ([ByteStringObject(span[0].encode("utf-16-be", "surrogatepass"))], b"Tj"), (font, b"Tf")]
                used = True
            span[0] = ""  # the noted text stands for every shape in the span, and is written once
            continue
        out.append((operands, operator))
    if not used:
        return False
    table = DecodedStreamObject()
    table.set_data(IDENTITY)
    name = lambda text: NameObject("/" + text)
    inner = DictionaryObject({name("Type"): name("Font"), name("Subtype"): name("CIDFontType2"), name("BaseFont"): name("OrbitActual"),
                              name("CIDSystemInfo"): DictionaryObject({name("Registry"): TextStringObject("Adobe"),
                                                                       name("Ordering"): TextStringObject("Identity"),
                                                                       name("Supplement"): NumberObject(0)}),
                              name("DW"): NumberObject(0)})
    fonts = resources.get("/Font")
    fonts = DictionaryObject(fonts.get_object()) if fonts is not None else DictionaryObject()
    fonts[NameObject(ACTUAL)] = DictionaryObject({
        name("Type"): name("Font"), name("Subtype"): name("Type0"), name("BaseFont"): name("OrbitActual"),
        name("Encoding"): name("Identity-H"), name("DescendantFonts"): ArrayObject([inner]), name("ToUnicode"): table})
    content.operations = out
    resources[NameObject("/Font")] = fonts
    page[NameObject("/Contents")] = content
    return True


def _page(page, reader):
    """(the text of one PDF page, whether text was left out because it could not be read back)."""
    from pypdf.generic import NameObject
    before = page.get("/Contents"), (page.get("/Resources") or {}).get("/Font")
    chunks, left = [], []

    def visit(text, cm, tm, font, size):
        if LEGACY.search(str((font or {}).get("/BaseFont", ""))):
            left.append(text.strip())
            text = re.sub(r"\S+", "", text)
        chunks.append(text)

    try:
        _actual(page, reader)
        whole = page.extract_text(visitor_text=visit) or ""
    except Exception:
        # The noted text could not be used. The page is read as its shapes say, as before.
        if before[0] is not None:
            page[NameObject("/Contents")] = before[0]
        if before[1] is not None:
            page["/Resources"].get_object()[NameObject("/Font")] = before[1]
        chunks, left = [], []
        whole = page.extract_text(visitor_text=visit) or ""
    text = "".join(chunks) if any(left) else whole
    # Our font gives a character beyond the basic plane back as its two halves.
    text = text.encode("utf-16", "surrogatepass").decode("utf-16", "replace")
    text, scrambled = hindi(text)
    return text, scrambled or any(left)


def pdf(path, lost=None, cut=None):
    """[(page number, text)] of a PDF. A locked PDF is refused. A scanned page comes back empty.

    lost, when given, collects the numbers of the pages some text was left out of. cut, when given,
    is added to when the file is longer than is read, here and in the other readers: the item then
    says how far the reading went, so nobody takes a search of the first part for a search of it all.
    """
    try:
        from pypdf import PdfReader
        from pypdf.errors import PyPdfError
    except ImportError:
        raise Refused("PDF reading is not installed on this server.", "archive_pdf_off") from None
    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted and not reader.decrypt(""):
            raise Refused("That PDF is locked with a password. Upload an unlocked copy.", "archive_locked")
        out, seen = [], 0
        for number, page in enumerate(reader.pages, 1):
            if number > PAGES or seen > TEXT:
                if cut is not None:
                    cut.append(number)
                break
            text, left = _page(page, reader)
            text = "\n\n".join(paragraphs(reflow(text)))
            if left and lost is not None:
                lost.append(number)
            seen += len(text)
            out.append((number, text))
        return out
    except Refused:
        raise
    except (PyPdfError, ValueError, KeyError, TypeError, AttributeError, IndexError, RecursionError, OSError):
        raise Refused("That PDF could not be read.", "archive_unreadable") from None


W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"


def docx(path, cut=None):
    """[(part number, text)] of a Word file, which has no fixed pages: a part is about a page of text."""
    try:
        with zipfile.ZipFile(path) as z:
            root = _xml(_member(z, "word/document.xml"))
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError, OSError):
        raise Refused("That document could not be read.", "archive_unreadable") from None
    lines = ["".join(t.text or "" for t in p.iter(W + "t")) for p in root.iter(W + "p")]
    out, held = [], []
    for line in (l.strip() for l in lines):
        if line:
            held.append(line)
        if sum(map(len, held)) > 2400:
            out.append("\n\n".join(held))
            held = []
    if held:
        out.append("\n\n".join(held))
    if cut is not None and len(out) > PAGES:
        cut.append(PAGES + 1)
    return [(i, text) for i, text in enumerate(out[:PAGES], 1)]


def pptx(path, cut=None):
    """[(slide number, text)] of a deck, in the order the slides are shown."""
    try:
        with zipfile.ZipFile(path) as z:
            names = sorted((n for n in z.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)),
                           key=lambda n: int(re.search(r"\d+", n.rsplit("/", 1)[1])[0]))
            order = names
            try:
                # The deck's own order, which is not the order of the file names once slides have moved.
                rels = {r.get("Id"): r.get("Target") for r in _xml(_member(z, "ppt/_rels/presentation.xml.rels"))}
                shown = [rels.get(s.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"))
                         for s in _xml(_member(z, "ppt/presentation.xml")).iter(
                             "{http://schemas.openxmlformats.org/presentationml/2006/main}sldId")]
                listed = ["ppt/" + t.lstrip("/").removeprefix("ppt/") for t in shown if t]
                if listed and set(listed) <= set(names):
                    order = listed
            except (KeyError, ElementTree.ParseError):
                pass
            if cut is not None and len(order) > PAGES:
                cut.append(PAGES + 1)
            out = []
            for number, name in enumerate(order[:PAGES], 1):
                slide = _xml(_member(z, name))
                lines = ["".join(t.text or "" for t in p.iter(A + "t")).strip() for p in slide.iter(A + "p")]
                out.append((number, "\n\n".join(l for l in lines if l)))
            return out
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError, OSError):
        raise Refused("That deck could not be read.", "archive_unreadable") from None


def plain(path, cut=None):
    with open(path, "rb") as f:
        raw = f.read(TEXT * 4 + 1)
    more = len(raw) > TEXT * 4
    try:
        # A long file is cut at a byte, which may fall inside a letter. That is not a fault in the file.
        text = codecs.getincrementaldecoder("utf-8-sig")().decode(raw[:TEXT * 4], final=not more)
    except UnicodeDecodeError:
        raise Refused("That text file is not UTF-8.", "archive_unreadable") from None
    out, held = [], []
    for p in paragraphs(text):
        held.append(p)
        if sum(map(len, held)) > 2400:
            out.append("\n\n".join(held))
            held = []
    if held:
        out.append("\n\n".join(held))
    if cut is not None and (more or len(out) > PAGES):
        cut.append(PAGES + 1)
    return [(i, t) for i, t in enumerate(out[:PAGES], 1)]


READERS = {"pdf": pdf, "docx": docx, "pptx": pptx, "txt": plain, "md": plain}
STAMP = r"(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{1,3})"


def _seconds(hours, minutes, seconds, fraction):
    return int(hours or 0) * 3600 + int(minutes) * 60 + int(seconds) + int(fraction.ljust(3, "0")) / 1000


def cues(text):
    """[(start, end, words)] from a WebVTT or SubRip captions file, in order of time.

    Cue numbers, settings, styles and notes are passed over. Markup inside a line is taken off.
    """
    text = text.lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n")
    out = []
    for block in re.split(r"\n[ \t]*\n+", text.strip()):
        lines = block.strip().split("\n")
        at = next((i for i, line in enumerate(lines[:2]) if "-->" in line), None)
        if at is None:
            continue
        found = re.match(rf"\s*{STAMP}\s*-->\s*{STAMP}", lines[at])
        if not found:
            raise Refused("That captions file has a time the archive cannot read.", "archive_captions")
        start, end = _seconds(*found.groups()[:4]), _seconds(*found.groups()[4:])
        words = " ".join(html.unescape(re.sub(r"<[^>\n]+>", "", " ".join(lines[at + 1:]))).split())
        if words and 0 <= start < end:
            out.append((start, end, words))
        if len(out) > 40_000:
            break
    if not out:
        raise Refused("That file has no time-coded lines. Use a WebVTT (.vtt) or SubRip (.srt) file.", "archive_captions")
    return sorted(out)


def spans(lines, seconds=SPAN, limit=PASSAGE, pause=.5):
    """Caption lines joined into passages of about half a minute: [(start, end, words)].

    A passage also ends where the speaker pauses, once it is ten seconds long, so it tends to hold one point.
    """
    out, held = [], None
    for start, end, words in lines:
        if held and (end - held[0] > seconds or len(held[2]) + 1 + len(words) > limit
                     or start - held[1] >= pause and held[1] - held[0] >= 10):
            out.append(tuple(held))
            held = None
        held = [start, end, words] if held is None else [held[0], max(held[1], end), held[2] + " " + words]
    if held:
        out.append(tuple(held))
    return out


def length(path):
    """Seconds of sound or picture in a file, or None when it cannot be told."""
    try:
        shown = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                               capture_output=True, text=True, timeout=30).stdout.strip()
        seconds = float(shown)
        return seconds if math.isfinite(seconds) and seconds > 0 else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def cuts(path, seconds):
    """[(start, end)] covering the recording, each short enough for the speech service.

    A cut falls in the middle of a silence when one comes in time, so a word is not split.
    """
    quiet = []
    try:
        heard = subprocess.run(["ffmpeg", "-v", "info", "-nostdin", "-i", str(path), "-vn", "-af",
                                "silencedetect=noise=-32dB:d=0.3", "-f", "null", "-"],
                               capture_output=True, text=True, timeout=max(120, seconds)).stderr
        starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", heard)]
        ends = [float(x) for x in re.findall(r"silence_end: (-?[\d.]+)", heard)]
        quiet = [(a + b) / 2 for a, b in zip(starts, ends)]
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    points = [0.0]
    while seconds - points[-1] > PIECE:
        low, high = points[-1] + SHORTEST, points[-1] + PIECE
        points.append(max((q for q in quiet if low <= q <= high), default=high))
    return [(a, b) for a, b in zip(points, points[1:] + [seconds]) if b - a > .2]


def clip(path, start, end, folder):
    """One piece of the recording's sound as a small mono MP3."""
    out = Path(folder) / "piece.mp3"
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-ss", f"{start:.3f}", "-t", f"{end - start:.3f}", "-i", str(path),
                    "-vn", "-ac", "1", "-ar", "16000", "-b:a", "32k", str(out)], capture_output=True, check=True, timeout=120)
    return out.read_bytes()


# Plurals the rules below get wrong, in words these courses use.
IRREGULAR = {"lens": "lens", "lenses": "lens", "axes": "axis", "matrices": "matrix", "indices": "index",
             "formulae": "formula", "vertices": "vertex", "radii": "radius", "foci": "focus", "criteria": "criterion"}


def stem(w):
    """An English word without its ending, so "gates", "gate" and "gated" are one word to the search."""
    if w in IRREGULAR:
        w = IRREGULAR[w]
    elif len(w) > 4 and w.endswith(("ies", "ied")):
        w = w[:-3] + "y"
    elif len(w) > 5 and w.endswith("ing") or len(w) > 3 and w.endswith("ed"):
        w = w[:-3] if w.endswith("ing") else w[:-2]
        if len(w) > 2 and w[-1] == w[-2] and w[-1] not in "lsz":
            w = w[:-1]  # stopped, running
    elif len(w) > 4 and w.endswith(("sses", "shes", "ches", "xes", "zes")):
        w = w[:-2]
    elif len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
        w = w[:-1]
    if len(w) > 2 and w.endswith("e") or len(w) > 4 and w.endswith("y"):
        w = w[:-1]
    return w


# Hindi words that say nothing about a subject, beyond the ones the tutor's own list holds.
PLAIN = frozenset(unicodedata.normalize("NFD", w).replace("़", "").replace("ँ", "ं") for w in """नहीं लिए साथ तक कोई अपना अपनी अपने कितना कितनी कितने किस किसे किसको किसी जब तब अगर लेकिन
होगा होगी होंगे हूं रहा रही रहे गया गई गए वाला वाली वाले सभी कुछ बहुत ऐसा ऐसे जैसे द्वारा बाद चाहिए सकता सकती सकते
क्यों कहां जहां वहां यहां इसके उसके इसे उसे इन उन हम आप मैं मुझे हमें आपको जाए जाएं लेकर बारे किसके किसका किसकी
उनके उनका उनकी इनके इनका इनकी आपके आपका आपकी हमारे हमारा हमारी मेरे मेरा मेरी इसका इसकी उसका उसकी
होना होने हुआ हुई हुए हों होकर करना करने करता करती करते करेगा करेगी करेंगे किया किए करके जाना जाने जाता जाती जाते जा
लेना लेने लेता लेती लेते ले लें लिया देना देने देता देती देते दे दें दिया दिए लगना लगने लगता लगती लगते लगा लगी लगे
रहना रहने रहता रहती रहते सकना सकें पड़ता पड़ती पड़ते पड़ा पड़ी पड़े""".split())
# One way to write a nasal: हिन्दी and हिंदी are one word, and so are आँख and आंख.
NASAL = re.compile("[ङञणनम]्(?=[क-म])")
ENDINGS = (("ियों", "ी"), ("ियां", "ी"), ("ाओं", "ा"), ("ाएं", "ा"), ("ुओं", "ु"), ("ुएं", "ु"), ("ओं", ""), ("ों", ""), ("ें", ""), ("एं", ""))


def stem_hi(w):
    """A Hindi word as the search compares it: one spelling, without its plural or gender ending.

    The dot under a letter (ज़, फ़, ड़) is often left out when typing, so it is left out here.
    बसें and बसों become बस. लड़का, लड़के and लड़की become one word. This is only a key for matching:
    the passage is always shown as it was written.
    """
    w = unicodedata.normalize("NFD", w).replace("़", "").replace("ँ", "ं")
    w = NASAL.sub("ं", w)
    for ending, kept in ENDINGS:
        if w.endswith(ending) and len(w) - len(ending) >= 2:
            w = w[:len(w) - len(ending)] + kept
            break
    if len(w) >= 4 and w[-1] in "ाेीो" and w[-2] != "्":
        w = w[:-1]
    return w


def words(text):
    """[(the word as written, the word as the search compares it)] for the subject words and numbers of a text."""
    out = []
    for w in re.findall(r"(?:[^\W_]|[\u0900-\u0963\u0966-\u097f])+", ask.flat(text)):
        if w in ask.COMMON or len(w) < 2 and not w.isdigit():
            continue
        if w.isascii():
            out.append((w, stem(w) if w.isalpha() else w))
        elif "\u0900" <= w[0] <= "\u097f":
            plain = unicodedata.normalize("NFD", w).replace("़", "").replace("ँ", "ं")
            if plain not in PLAIN and plain not in ask.COMMON:
                out.append((w, stem_hi(w)))
        else:
            out.append((w, w))
    return out


def terms(text):
    """The words a passage is found by: subject words without their endings, and numbers."""
    return [key for _, key in words(text)]


def rank(query, passages, k):
    """Indexes of the passages that best match the query, best first, with scores. BM25 over terms()."""
    asked = set(terms(query))
    if not asked or not passages:
        return []
    count = len(passages)
    average = sum(sum(p.values()) for p in passages) / count or 1
    spread = Counter(t for p in passages for t in asked if t in p)
    weight = {t: math.log(1 + (count - n + .5) / (n + .5)) for t, n in spread.items()}
    scored = []
    for i, p in enumerate(passages):
        norm = 1.2 * (.25 + .75 * sum(p.values()) / average)
        score = sum(weight[t] * p[t] * 2.2 / (p[t] + norm) for t in asked if t in p)
        # A passage that shares one common word with a long question is not a match.
        if score > 0 and (len(asked & set(p)) >= min(2, len(asked))):
            scored.append((score, -i))
    return [(-i, score) for score, i in sorted(scored, reverse=True)[:k]]


# How alike a question and a passage must be, by meaning, for the passage to be offered on that ground alone.
# Measured with the on-device encoder on 72 questions over 379 passages (the archive report has the run): every passage that
# answered a question scored 0.61 or more, and questions about other subjects (a recipe, a cricket score)
# peaked at 0.56. A question on the archive's own subject that it cannot answer scores as high as one it can,
# so this floor keeps out other subjects and nothing more.
CLOSE = 0.60
NEAR = 12   # passages taken from each way of matching before the two lists are joined


class Meaning:
    """Matching by meaning, from an encoder kept on this machine. Without one the archive matches by words alone.

    load() returns an object with query(text) and document(title, text), each giving a vector of
    length one. It is called once, on first use. tag names the encoder: vectors made by another are not used.
    """

    def __init__(self, load, tag):
        self._load, self.tag = load, tag
        self._encoder, self.off, self._lock = None, False, threading.Lock()

    def _made(self, task, *args):
        with self._lock:
            if self.off:
                return None
            try:
                if self._encoder is None:
                    self._encoder = self._load()
                return getattr(self._encoder, task)(*args)
            except Exception as err:
                # Native libraries fail in their own ways. No text is logged.
                logging.getLogger(__name__).warning("Meaning-based search unavailable (%s)", type(err).__name__)
                self.off = True
                return None

    def query(self, text):
        return self._made("query", text[:500])

    def document(self, title, text):
        return self._made("document", title, text)


def joined(by_words, by_meaning, k):
    """One list from two, best first. A passage both ways found ranks above one found one way.

    The best match by words stays first: sharing the question's own words is the surer sign. On the
    evaluation questions it was right 45 times in the 46 it existed.
    """
    score = {}
    for found in (by_words, by_meaning):
        for place, i in enumerate(found, 1):
            score[i] = score.get(i, 0) + 1 / (60 + place)
    rest = sorted(score, key=lambda i: (-score[i], i))
    return (by_words[:1] + [i for i in rest if i not in by_words[:1]])[:k]


class Store:
    """The archive's rows, files and passages. One per server, used from request threads and one worker."""

    def __init__(self, database, folder, *, file_mb=200, total_mb=2000, minutes=0, price=0.0, meaning=None):
        self.database, self.folder = database, Path(folder)
        # _held guards the vectors kept in memory against a change to the stored ones while they are being read.
        self.meaning, self._vectors, self._held = meaning, {}, threading.Lock()
        self.file_bytes, self.total_bytes = int(file_mb * 1_000_000), int(total_mb * 1_000_000)
        # Seconds of sound this process may still send to the speech service, and its price a minute.
        self.sound, self.price = minutes * 60.0, price
        self._lock, self._captions = threading.Lock(), threading.Lock()
        self._terms = {}
        # Room set aside for files that are arriving: {item: bytes}. A row holds no bytes until its file is whole.
        self._claims = {}
        # Reading and hearing go first. Making vectors waits its turn behind them.
        self._jobs, self._order = queue.PriorityQueue(), itertools.count()
        self._worker = None
        self.run("CREATE TABLE IF NOT EXISTS archive (id TEXT PRIMARY KEY, owner TEXT NOT NULL, course TEXT NOT NULL, "
                 "kind TEXT NOT NULL, title TEXT NOT NULL, ext TEXT NOT NULL, bytes INTEGER NOT NULL, created REAL NOT NULL, "
                 "session TEXT, state TEXT NOT NULL, note TEXT NOT NULL, size REAL, words TEXT NOT NULL, lang TEXT NOT NULL, "
                 "lost TEXT NOT NULL DEFAULT '[]', cut INTEGER NOT NULL DEFAULT 0)")
        have = [column[1] for column in self.run("PRAGMA table_info(archive)")]
        for name, made in (("lost", "TEXT NOT NULL DEFAULT '[]'"), ("cut", "INTEGER NOT NULL DEFAULT 0")):
            if name not in have:
                self.run(f"ALTER TABLE archive ADD COLUMN {name} {made}")
        self.run("CREATE TABLE IF NOT EXISTS archive_vectors (item TEXT NOT NULL, n INTEGER NOT NULL, tag TEXT NOT NULL, "
                 "vector BLOB NOT NULL, PRIMARY KEY(item,n)) WITHOUT ROWID")
        self.run("CREATE TABLE IF NOT EXISTS archive_parts (item TEXT NOT NULL, n INTEGER NOT NULL, place REAL NOT NULL, "
                 "upto REAL NOT NULL, text TEXT NOT NULL, PRIMARY KEY(item,n)) WITHOUT ROWID")
        # A stopped server leaves work half done. Hearing costs money, so the trainer starts it again
        # and it carries on from the last piece saved. Reading costs nothing and is queued again.
        self.run("UPDATE archive SET state=?, note=? WHERE state=?", (FAILED, "archive_interrupted", HEARING))
        for (lost,) in self.run("SELECT id FROM archive WHERE state IN (?,?)", (EMPTY, ARRIVING)):
            self.remove(lost)
        for (waiting,) in self.run("SELECT id FROM archive WHERE state=?", (READING,)):
            self._queue(self.read, waiting)
        if meaning is not None:
            # Passages read before the encoder was here, or by another encoder, are given their vectors now.
            for (key,) in self.run(
                    "SELECT id FROM archive a WHERE state=? AND (SELECT COUNT(*) FROM archive_parts p WHERE p.item=a.id) > "
                    "(SELECT COUNT(*) FROM archive_vectors v WHERE v.item=a.id AND v.tag=?)", (READY, meaning.tag)):
                self._queue(self.embed, key, later=True)

    def run(self, sql, args=(), *, many=False):
        with closing(sqlite3.connect(self.database, timeout=10)) as db, db:
            return (db.executemany if many else db.execute)(sql, args).fetchall()

    def _moved(self, sql, args):
        """Whether an UPDATE changed a row. A state is claimed this way: of two requests, one finds it already taken."""
        with closing(sqlite3.connect(self.database, timeout=10)) as db, db:
            return db.execute(sql, args).rowcount > 0

    # Rows

    def _row(self, row):
        item = dict(zip(FIELDS.split(","), row))
        item["kind"] = kind(item["ext"])
        item["lost"] = json.loads(item["lost"])  # the pages some text was left out of
        item["cut"] = bool(item["cut"])          # the file is longer than was read
        return item

    def items(self, owner, courses=None, states=None):
        rows = [self._row(r) for r in self.run(f"SELECT {FIELDS} FROM archive WHERE owner=? ORDER BY created DESC, id", (owner,))]
        return [r for r in rows if (courses is None or r["course"] in courses) and (states is None or r["state"] in states)]

    def item(self, owner, key):
        if type(key) is not str or not re.fullmatch(r"[a-f0-9]{16}", key):
            return None
        rows = self.run(f"SELECT {FIELDS} FROM archive WHERE id=? AND owner=?", (key, owner))
        return self._row(rows[0]) if rows else None

    def used(self):
        return self.run("SELECT COALESCE(SUM(bytes),0) FROM archive")[0][0]

    def path(self, item):
        return self.folder / item["id"] / ("original." + item["ext"])

    def parts(self, key):
        return [dict(n=n, place=place, upto=upto, text=text) for n, place, upto, text in
                self.run("SELECT n,place,upto,text FROM archive_parts WHERE item=? ORDER BY n", (key,))]

    def _set(self, key, **changes):
        names = ",".join(f"{k}=?" for k in changes)
        self.run(f"UPDATE archive SET {names} WHERE id=?", (*changes.values(), key))
        self._terms.pop(key, None)

    def _keep(self, key, rows):
        """Replaces an item's passages in one transaction: [(place, upto, text)].

        An item removed while it was being read or heard keeps nothing. The deletes take the
        database's write lock, so the item cannot be removed between the check and the insert.
        """
        with self._held:
            with closing(sqlite3.connect(self.database, timeout=10)) as db, db:
                db.execute("DELETE FROM archive_parts WHERE item=?", (key,))
                db.execute("DELETE FROM archive_vectors WHERE item=?", (key,))
                there = db.execute("SELECT 1 FROM archive WHERE id=?", (key,)).fetchone() is not None
                if there:
                    db.executemany("INSERT INTO archive_parts (item,n,place,upto,text) VALUES (?,?,?,?,?)",
                                   [(key, n, place, upto, text[:PASSAGE * 2]) for n, (place, upto, text) in enumerate(rows)])
            self._vectors.pop(key, None)
        self._terms.pop(key, None)
        if there and rows and self.meaning is not None:
            self._queue(self.embed, key, later=True)

    def embed(self, key):
        """Gives each passage of an item its vector, for matching by meaning. The item is searchable by words meanwhile."""
        try:
            item = self._one(key)
            if self.meaning is None or item is None:
                return
            have = {n for (n,) in self.run("SELECT n FROM archive_vectors WHERE item=? AND tag=?", (key, self.meaning.tag))}
            for part in self.parts(key):
                if part["n"] in have:
                    continue
                vector = self.meaning.document(item["title"], part["text"])
                if vector is None:
                    return
                import numpy
                # Kept only if the passage is still the one that was read: it may have been replaced meanwhile.
                with self._held:
                    self.run("INSERT OR REPLACE INTO archive_vectors (item,n,tag,vector) SELECT ?,?,?,? WHERE EXISTS "
                             "(SELECT 1 FROM archive_parts WHERE item=? AND n=? AND text=?)",
                             (key, part["n"], self.meaning.tag, numpy.asarray(vector, numpy.float32).tobytes(), key, part["n"],
                              part["text"]))
                    self._vectors.pop(key, None)
                if not self._jobs.empty():
                    # Something else is waiting, perhaps a file just uploaded. It goes first and this carries on after.
                    self._queue(self.embed, key, later=True)
                    return
        except Exception as err:  # matching by words does not depend on this
            logging.getLogger(__name__).warning("Passage vectors not made (%s)", type(err).__name__)

    def _close(self, pool, query):
        """Indexes into pool of the passages nearest the query in meaning, nearest first, with how near each is."""
        if self.meaning is None or not pool:
            return [], {}
        import numpy
        rows, vectors = [], []
        held = {}
        with self._held:
            for key in dict.fromkeys(item["id"] for item, _ in pool):
                if key not in self._vectors:
                    self._vectors[key] = {n: numpy.frombuffer(raw, numpy.float32) for n, raw in self.run(
                        "SELECT n,vector FROM archive_vectors WHERE item=? AND tag=?", (key, self.meaning.tag))}
                held[key] = self._vectors[key]
        for i, (item, part) in enumerate(pool):
            vector = held[item["id"]].get(part["n"])
            if vector is not None:
                rows.append(i)
                vectors.append(vector)
        asked = self.meaning.query(query) if rows else None
        if asked is None or len({len(v) for v in vectors} | {len(asked)}) != 1:
            return [], {}
        near = numpy.stack(vectors) @ numpy.asarray(asked, numpy.float32)
        order = [j for j in numpy.argsort(-near, kind="stable")[:NEAR] if near[j] >= CLOSE]
        return [rows[j] for j in order], {rows[j]: round(float(near[j]), 3) for j in order}

    # Taking a file

    def add(self, owner, course, title, name, size, session, now):
        """A row for a file about to arrive, with room set aside for the size the page declared.

        The room is held until the file is whole, fails, or is given up on. Files arriving at the
        same time are each counted, so together they cannot fill the archive past its size.
        """
        ext = extension(name)
        title = " ".join(title.split()) if type(title) is str else ""
        if not 0 < len(title) <= TITLE or not all(ch.isprintable() for ch in title):
            raise Refused("Give the item a title.", "archive_title")
        if type(size) is not int or size <= 0:
            raise Refused("That file is empty.", "archive_empty")
        if size > self.file_bytes:
            raise Refused(f"One file can be {self.file_bytes // 1_000_000} MB at most.", "archive_large")
        key = secrets.token_hex(8)
        if not self._claim(key, size):
            raise Refused("The archive is full. Remove an item first.", "archive_full")
        try:
            self.run(f"INSERT INTO archive ({FIELDS}) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (key, owner, course, kind(ext), title, ext, 0, now, session, EMPTY, "", None, "", "", "[]", 0))
        except BaseException:
            self._release(key)
            raise
        return key

    def _claim(self, key, size):
        """Sets aside room for an arriving file, or more room for one that is longer than was declared.

        The check and the claim are one step. Two files that each fit alone cannot both be given the last of the room.
        """
        with self._lock:
            others = sum(held for other, held in self._claims.items() if other != key)
            if self.used() + others + size > self.total_bytes:
                return False
            self._claims[key] = size
            return True

    def _release(self, key):
        with self._lock:
            self._claims.pop(key, None)

    def take(self, item, stream):
        """Writes an uploaded file beside its row, checks it is what its name says, and queues the reading.

        One upload per item: a second one for the same row is refused and changes nothing. An upload
        that fails takes its row with it, so the trainer starts again from the form.
        """
        key = item["id"]
        if not self._moved("UPDATE archive SET state=? WHERE id=? AND state=?", (ARRIVING, key, EMPTY)):
            raise Refused("This item already has its file.", "archive_state")
        folder = self.folder / key
        try:
            folder.mkdir(parents=True, exist_ok=True, mode=0o700)
            with self._lock:
                room = self._claims.get(key, 0)
            dest, size = self.path(item), 0
            with open(dest, "wb") as f:
                while chunk := stream.read(262144):
                    size += len(chunk)
                    # A file longer than the page declared is given more room only if the archive still has it.
                    if size > self.file_bytes or size > room and not self._claim(key, size):
                        raise Refused(f"One file can be {self.file_bytes // 1_000_000} MB at most, and the archive "
                                      f"holds {self.total_bytes // 1_000_000} MB in all.", "archive_large")
                    room = max(room, size)
                    f.write(chunk)
            if not size:
                raise Refused("That file is empty.", "archive_empty")
            if not sniff(dest, item["ext"]):
                raise Refused("That file is not what its name says. Upload the original file.", "archive_type")
            # The row takes over from the claim in one step, so the room is never counted twice or not at all.
            with self._lock:
                kept = self._moved("UPDATE archive SET bytes=?, state=?, note='' WHERE id=? AND state=?",
                                   (size, READING, key, ARRIVING))
                self._claims.pop(key, None)
            if not kept:
                raise Refused("That item was removed while its file was arriving.", "archive_missing")
        except BaseException as err:
            # Removed from another tab as it arrived: its folder went with it, which is not a fault in the file.
            gone = isinstance(err, OSError) and self._one(key) is None
            self.remove(key)
            if gone:
                raise Refused("That item was removed while its file was arriving.", "archive_missing") from None
            raise
        self._terms.pop(key, None)
        self._queue(self.read, key)

    def sweep(self, now):
        """Drops rows whose file never came: the trainer closed the page between the form and the upload."""
        for (lost,) in self.run("SELECT id FROM archive WHERE state=? AND created<?", (EMPTY, now - 3600)):
            self.remove(lost)

    def reread(self, key):
        self._set(key, state=READING, note="")
        self._queue(self.read, key)

    def material(self, owner, sessions):
        """Each class's items a trainee can open: {class id: [dict(id, kind, title, course)]}, recordings first."""
        out = {}
        for item in reversed(self.items(owner, None, OPEN)):
            if item["session"] in sessions:
                out.setdefault(item["session"], []).append(
                    dict(id=item["id"], kind=item["kind"], title=item["title"], course=item["course"]))
        return {sid: sorted(items, key=lambda i: i["kind"] != "recording") for sid, items in out.items()}

    def remove(self, key):
        """Takes an item away: its row, passages and vectors in one transaction, then its room and its files.

        Work still running on it finds the row gone and keeps nothing (see _keep).
        """
        with self._held:
            with closing(sqlite3.connect(self.database, timeout=10)) as db, db:
                db.execute("DELETE FROM archive WHERE id=?", (key,))
                db.execute("DELETE FROM archive_parts WHERE item=?", (key,))
                db.execute("DELETE FROM archive_vectors WHERE item=?", (key,))
            self._vectors.pop(key, None)
        self._release(key)
        self._terms.pop(key, None)
        shutil.rmtree(self.folder / key, ignore_errors=True)

    def edit(self, key, **changes):
        self._set(key, **changes)

    # Reading

    def _queue(self, work, *args, later=False):
        with self._lock:
            self._jobs.put((int(later), next(self._order), work, args))
            if self._worker is None or not self._worker.is_alive():
                self._worker = threading.Thread(target=self._work, daemon=True)
                self._worker.start()

    def _work(self):
        while True:
            try:
                _, _, work, args = self._jobs.get(timeout=.5)
            except queue.Empty:
                with self._lock:
                    if self._jobs.empty():
                        self._worker = None
                        return
                continue
            try:
                work(*args)
            except Exception as err:  # the worker outlives any one item
                key = args[0]
                self._set(key, state=FAILED, note=getattr(err, "code", "archive_unreadable"))
            finally:
                self._jobs.task_done()

    def wait(self):
        """Returns when the queued reading and hearing is done. For tests and scripts."""
        self._jobs.join()

    def _one(self, key):
        rows = self.run(f"SELECT {FIELDS} FROM archive WHERE id=?", (key,))
        return self._row(rows[0]) if rows else None

    def read(self, key):
        """A document's text into passages. A recording's length, and its saved captions if it has them."""
        item = self._one(key)
        if not item:
            return
        path = self.path(item)
        if item["kind"] == "recording":
            seconds = length(path)
            if not seconds:
                raise Refused("That recording could not be read.", "archive_unreadable")
            self.run("UPDATE archive SET size=? WHERE id=?", (seconds, key))
            # Captions may have arrived while this waited its turn. Without them it is played and not searched.
            self.run("UPDATE archive SET state=?, note='' WHERE id=? AND state=?", (KEPT, key, READING))
            return
        lost, cut = [], []
        pages = pdf(path, lost, cut) if item["ext"] == "pdf" else READERS[item["ext"]](path, cut)
        rows = [(float(number), float(number), text) for number, page in pages for text in pieces(page)]
        self._keep(key, rows)
        self._set(key, size=float(len(pages)), state=READY if rows else KEPT, note="" if rows else "archive_no_text",
                  lost=json.dumps(lost), cut=int(bool(cut)),
                  words="text" if rows else "", lang=tongue(" ".join(r[2] for r in rows[:60])))

    def caption(self, item, raw):
        """Gives a recording its words from a captions file. The lines are kept to show under the picture."""
        if (item["kind"] != "recording" or item["state"] not in (READING, KEPT, READY, FAILED)
                or item["state"] == FAILED and not item["size"]):
            raise Refused("Captions go with a recording that has uploaded.", "archive_state")
        if len(raw) > CAPTIONS:
            raise Refused("That captions file is too large.", "archive_captions")
        try:
            lines = cues(raw.decode("utf-8-sig"))
        except UnicodeDecodeError:
            raise Refused("That captions file is not UTF-8.", "archive_captions") from None
        # Captions can arrive before the recording has had its turn to be read, so its length is measured here too.
        seconds = item["size"] or length(self.path(item))
        if seconds and lines[-1][0] > seconds + 5:
            raise Refused("Those captions run longer than the recording. Check they belong to it.", "archive_captions")
        if seconds and not item["size"]:
            self.run("UPDATE archive SET size=? WHERE id=?", (seconds, item["id"]))
        with self._captions:
            # Two files sent at once for one recording: the lines shown and the passages searched are the same file's.
            (self.folder / item["id"] / "cues.json").write_text(json.dumps(lines, ensure_ascii=False))
            self._words(item["id"], lines, "captions")

    def track(self, item):
        """The recording's own caption lines as a WebVTT file, or None when it was not given any."""
        if item["words"] != "captions":
            return None
        try:
            lines = json.loads((self.folder / item["id"] / "cues.json").read_text())
        except (OSError, ValueError):
            return None
        stamp = lambda t: f"{int(t) // 3600:02d}:{int(t) % 3600 // 60:02d}:{t % 60:06.3f}"
        return "WEBVTT\n\n" + "\n\n".join(
            f"{stamp(a)} --> {stamp(b)}\n{words.replace('-->', '->')}" for a, b, words in lines) + "\n"

    def _words(self, key, lines, source, lang=None):
        rows = spans(lines)
        self._keep(key, rows)
        text = " ".join(r[2] for r in rows[:60])
        self._set(key, state=READY, note="", words=source,
                  lang=lang or ("hi" if tongue(text) == "hi" or ask.roman_hindi(text) else "en"))

    # Hearing

    def unheard(self, item):
        """Seconds of a recording the speech service has not yet put into words."""
        done = sum(b - a for a, b, _ in self._progress(item["id"]).get("done", []))
        return max(0.0, (item["size"] or 0) - done)

    def cost(self, item):
        """(minutes, rupees) to transcribe what is left of a recording, or None when its length is unknown."""
        if not item["size"]:
            return None
        minutes = self.unheard(item) / 60
        return round(minutes, 1), round(minutes * self.price, 2)

    def _progress(self, key):
        try:
            return json.loads((self.folder / key / "heard.json").read_text())
        except (OSError, ValueError):
            return {}

    def transcribe(self, item, engine):
        """Queues a recording to be put into words by the speech service."""
        if item["kind"] != "recording" or item["state"] not in (KEPT, FAILED) or not item["size"] or engine is None:
            raise Refused("This item cannot be transcribed.", "archive_state")
        seconds = self.unheard(item)
        with self._lock:
            if seconds > self.sound:
                raise Refused("This server's transcription allowance does not cover that recording.", "archive_allowance")
            # The caller read the item a moment ago. Its state is claimed as it is now, so of two requests
            # for one recording only the first takes minutes from the allowance.
            if not self._moved("UPDATE archive SET state=?, note='0' WHERE id=? AND state IN (?,?)",
                               (HEARING, item["id"], KEPT, FAILED)):
                raise Refused("This item cannot be transcribed.", "archive_state")
            self.sound -= seconds
        self._terms.pop(item["id"], None)
        self._queue(self.hear, item["id"], engine, seconds)

    def hear(self, key, engine, reserved=0.0):
        """Sends the recording's sound a piece at a time. What is heard is saved after every piece,
        so a failure costs one piece and a second try starts where the first stopped.

        reserved is the seconds transcribe() took from the allowance for this. Whatever is not sent goes back.
        """
        item = self._one(key)
        if not item:
            self._back(reserved)  # removed while it waited its turn
            return
        path, saved = self.path(item), self.folder / key / "heard.json"
        try:
            progress = self._progress(key)
            if progress.get("bytes") != item["bytes"] or "cuts" not in progress:
                progress = dict(bytes=item["bytes"], cuts=cuts(path, item["size"]), done=[], langs=[])
        except Exception:
            self._back(reserved)  # nothing was sent
            raise
        done = {round(a, 3) for a, _, _ in progress["done"]}
        try:
            with tempfile.TemporaryDirectory(dir=self.folder / key) as folder:
                for number, (start, end) in enumerate(progress["cuts"]):
                    if round(start, 3) in done:
                        continue
                    if not self._one(key):
                        self._refund(progress)
                        return  # removed while it was being heard
                    words, lang = engine.hear(clip(path, start, end, folder), "audio/mpeg")
                    progress["done"].append([start, end, " ".join(words.split())])
                    progress["langs"].append(lang)
                    saved.write_text(json.dumps(progress, ensure_ascii=False))
                    self._set(key, note=str(int(100 * (number + 1) / len(progress["cuts"]))))
        except Exception as err:  # the service, the sound tools or the disk
            self._refund(progress)
            reason = getattr(err, "reason", None)
            self._set(key, state=FAILED, note="archive_" + reason if reason in ("limit", "busy", "down") else "archive_sound")
            return
        lines = sorted((a, b, w) for a, b, w in progress["done"] if w)
        if not lines:
            self._set(key, state=KEPT, note="archive_no_speech")
            return
        common = Counter(l for l in progress["langs"] if l).most_common(1)
        self._words(key, lines, "speech", common[0][0] if common else None)

    def _refund(self, progress):
        """Gives back the allowance for the pieces that were not sent."""
        self._back(sum(b - a for a, b in progress["cuts"]) - sum(b - a for a, b, _ in progress["done"]))

    def _back(self, seconds):
        with self._lock:
            self.sound += max(0.0, seconds)

    # Finding

    def _counted(self, key, parts):
        """Each passage's terms, counted once and kept for as long as the passages are the ones that were counted."""
        texts = [p["text"] for p in parts]
        held = self._terms.get(key)
        if held is None or held[0] != texts:
            held = self._terms[key] = (texts, [Counter(terms(text)) for text in texts])
        return held[1]

    def find(self, owner, courses, query, extra="", k=8, only=None):
        """The passages that best match, best first: [dict(item, n, place, upto, text, score, terms, marks, near)].

        A passage matches by sharing the question's words, or, when an encoder is here, by meaning:
        the same thing said in other words or in the other language. extra holds other spellings of
        the query, such as Roman Hindi read as English. near is how close the meaning is, when known.
        """
        items = [i for i in self.items(owner, courses, (READY,)) if only is None or i["id"] == only]
        pool, counted = [], []
        for item in items:
            parts = self.parts(item["id"])
            pool += [(item, p) for p in parts]
            counted += self._counted(item["id"], parts)
        asked = set(terms(f"{query} {extra}"))
        ranked = rank(f"{query} {extra}", counted, max(k, NEAR))
        scores = dict(ranked)
        # A question with no subject word in it ("what is this?") has no meaning to match either. A word or
        # two typed, that the archive holds, is a lookup: the passages with those words are what was asked for.
        lookup = ranked and len(query.split()) <= 2
        close, near = self._close(pool, query) if asked and not lookup else ([], {})
        order = joined([i for i, _ in ranked], close, k) if close else [i for i, _ in ranked][:k]
        # marks are the passage's own words that matched, as written, for a page to highlight.
        return [dict(item=pool[i][0], **pool[i][1], score=scores.get(i, 0.0), terms=sorted(asked & set(counted[i])),
                     marks=sorted({written for written, key in words(pool[i][1]["text"]) if key in asked}), near=near.get(i))
                for i in order]

    def around(self, item, place, reach=1):
        """The passages at a place and beside it: the page being read, or the minute being played."""
        parts = self.parts(item["id"])
        at = [i for i, p in enumerate(parts) if p["place"] <= place <= p["upto"]] or \
             [i for i, p in enumerate(parts) if p["place"] <= place][-1:]
        if not at:
            return parts[:reach + 1]
        return parts[max(0, at[0] - reach):at[-1] + reach + 1]
