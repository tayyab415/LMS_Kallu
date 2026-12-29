"""Builds the sample class material the archive is tested and measured with.

    python scripts/archive_sample.py            the handout, the Hindi circular, the notes and the deck (free)
    python scripts/archive_sample.py --only circular   one of them, leaving the rest as they are
    python scripts/archive_sample.py --narrate  also records the class with the speech service (paid, about 5 rupees)

Everything lands in tests/fixtures/archive/. The material is a made-up briefing for an observatory
visit by the trainees of the night-sky course. Its facts are its own: none of them is in a lesson,
so a question about them can only be answered from the archive.

Needs Chrome, ffmpeg, python-docx and python-pptx. Only a rebuild needs them: the built files are kept.
"""
import argparse
import html
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "tests" / "fixtures" / "archive"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

HANDOUT = [
    ("Observatory field visit: trainee handout", [
        ("Where and when", [
            "The visit is on Friday 15 January 2027. Assemble at Gate 3 at 18:15. The bus leaves at 18:30 and does not wait.",
            "Observing runs from 19:30 to 22:00. The bus is back at the training centre by 23:00.",
            "If the sky is fully clouded at 17:00, the visit moves to Friday 22 January 2027. The duty trainer confirms by message.",
            "The duty trainer for the visit is on extension 214.",
        ]),
        ("What to bring", [
            "A red torch, a pencil, your log book and a warm layer. The observing deck is about 6 degrees Celsius colder than the town.",
            "Do not bring a laser pointer. Aircraft use the corridor above the observatory.",
        ]),
    ]),
    ("Rules on the observing deck", [
        ("Light", [
            "Only red light is allowed on the observing deck after 19:30. White torches stay in your bag.",
            "Set your phone to its night mode and its lowest brightness before you step onto the deck.",
            "Eyes need 20 to 30 minutes in the dark to adapt fully. Plan to arrive on the deck by 19:10.",
        ]),
        ("The telescope", [
            "Each group of four trainees shares one 200 mm Dobsonian reflector. That is an 8 inch mirror.",
            "The focal length of the telescope is 1200 mm. Each group gets two eyepieces: 25 mm and 10 mm.",
            "Magnification is the focal length of the telescope divided by the focal length of the eyepiece. "
            "The 25 mm eyepiece gives 48 times. The 10 mm eyepiece gives 120 times.",
            "The highest useful magnification is about twice the mirror's width in millimetres: 400 times for this telescope.",
        ]),
    ]),
    ("Observing tasks", [
        ("Task 1: measure angles with your hand", [
            "Hold your arm straight out. A closed fist covers about 10 degrees of sky. The tip of the little finger covers about 1 degree.",
            "The Moon is about half a degree across, so the tip of your little finger hides it twice over. Check this and note it.",
        ]),
        ("Task 2: find a target by star hopping", [
            "Start from a bright pattern you know. Step to the target one bright star at a time, and confirm each step in the finder scope.",
            "Use the 25 mm eyepiece to find the target. Change to the 10 mm eyepiece only when the target is centred.",
        ]),
        ("Task 3: keep the log", [
            "For every object write the time in Indian Standard Time, the eyepiece used, and the seeing on a scale of 1 to 5, where 5 is the steadiest air.",
            "Sketch what you see in the eyepiece. A sketch with labels counts for more than a long description.",
        ]),
    ]),
    ("Assessment", [
        ("The practical test", [
            "The practical test on telescope handling is out of 100 marks. The pass mark is 70 percent.",
            "Setting up the telescope carries 30 marks. Finding a named target carries 40 marks. The log book carries 30 marks.",
            "A trainee who does not pass may take the test again once, within 14 days of the visit.",
        ]),
        ("Deadlines", [
            "Hand in the log book by 17:00 on Monday 18 January 2027.",
            "A log book handed in late loses 5 marks for each working day.",
        ]),
    ]),
]

# The class as it was taught: a slide, and what the trainer said over it.
CLASS = [
    ("Briefing class: the observatory visit", ["Why red light", "Star hopping", "Magnification", "Three mistakes"], "en",
     "Good evening, everyone. This is the briefing class before Friday's visit to the observatory. In the next few "
     "minutes I will cover four things: why we use red light, how to find a target by star hopping, how to work out "
     "magnification, and the mistakes that damage a telescope."),
    ("Why red light", ["Rod cells take over in the dark", "White light bleaches rhodopsin", "Recovery: 20 to 30 minutes"], "en",
     "First, red light. In the dark, your eyes switch from the cone cells to the rod cells. The rods use a pigment "
     "called rhodopsin, and bright white light bleaches it. Full dark adaptation takes twenty to thirty minutes. One "
     "flash from a white torch or a phone screen undoes it, and you wait twenty minutes again. Dim red light barely "
     "affects the rods. That is why only red torches are allowed on the deck."),
    ("Star hopping", ["Start at Orion's Belt", "Down and left: Sirius", "Up and right: Aldebaran", "Confirm in the finder scope"], "en",
     "Second, star hopping. You find a faint target by stepping from bright stars you already know. Start at Orion's "
     "Belt, the three stars in a row. Follow the line of the belt down and to the left, and you reach Sirius, the "
     "brightest star in the night sky. Follow the same line the other way, up and to the right, and you reach "
     "Aldebaran, the orange eye of Taurus. Always confirm the pattern in the finder scope before you look through "
     "the main eyepiece."),
    ("Magnification", ["telescope focal length / eyepiece focal length", "1200 / 25 = 48 times", "1200 / 10 = 120 times",
                       "Find at low power, then switch"], "en",
     "Third, magnification. Divide the focal length of the telescope by the focal length of the eyepiece. Our "
     "telescope has a focal length of twelve hundred millimetres. With the twenty five millimetre eyepiece, that is "
     "forty eight times. With the ten millimetre eyepiece, it is one hundred and twenty times. Start with the low "
     "power eyepiece, because it shows a wider patch of sky and the target is easier to find. Switch to high power "
     "only after the target is centred."),
    ("Three mistakes", ["Never touch the glass", "Never force the tube", "Never point at the Sun"], "en",
     "Fourth, three mistakes to avoid. Never touch the glass of an eyepiece or the mirror. Fingerprints scatter "
     "light, and the coating scratches. Never force the tube. If it does not move, a clamp is still tight. And "
     "never point any telescope at the Sun. Without a certified solar filter over the front of the tube, it can "
     "damage your eye for good in an instant."),
    ("संक्षेप में", ["डेक पर केवल लाल टॉर्च", "अँधेरे की आदत: 20 से 30 मिनट", "पहले कम आवर्धन", "दूरबीन सूरज की ओर कभी नहीं"], "hi",
     "अब संक्षेप में, हिंदी में। डेक पर केवल लाल टॉर्च का इस्तेमाल करें। आँखों को अँधेरे की आदत पड़ने में बीस से तीस मिनट "
     "लगते हैं, और सफ़ेद रोशनी की एक झलक इसे ख़त्म कर देती है। लक्ष्य ढूँढ़ने के लिए पहले कम आवर्धन वाला आईपीस लगाएँ। "
     "और दूरबीन को कभी भी सूरज की ओर न घुमाएँ।"),
    ("Before Friday", ["Questions to the duty trainer by Thursday noon", "Bring your log book: 30 of 100 marks", "Gate 3"], "en",
     "That is all for today. Send your questions to the duty trainer before Thursday noon. Bring your log book on "
     "Friday. It carries thirty of the hundred marks. See you at Gate three."),
]

NOTES = [
    ("Glossary", [
        "Aperture: the width of the telescope's main mirror or lens. A wider aperture collects more light.",
        "Dobsonian: a reflecting telescope on a simple mount that swings up and down and turns left and right.",
        "Finder scope: the small low power telescope fixed to the tube, used to aim the main telescope.",
        "Seeing: how steady the air is. Poor seeing makes stars shimmer and blurs fine detail.",
        "Terminator: the line between the lit part and the dark part of the Moon. Craters stand out most along it.",
    ]),
    ("Formulas", [
        "Magnification = focal length of the telescope / focal length of the eyepiece.",
        "Focal ratio = focal length of the telescope / aperture. For the visit telescope: 1200 / 200 = 6, written f/6.",
        "True field of view = apparent field of the eyepiece / magnification. A 50 degree eyepiece at 48 times shows about 1 degree of sky.",
    ]),
]

# A circular in Hindi. Its facts are in no other file, so a question about them is answered from Hindi or not at all.
CIRCULAR = [
    ("वेधशाला भ्रमण: यात्रा और सुरक्षा निर्देश", [
        ("यात्रा", [
            "दो बसें चलेंगी। बस संख्या 1 में समूह क और ख बैठेंगे। बस संख्या 2 में समूह ग और घ बैठेंगे।",
            "यात्रा में लगभग 45 मिनट लगते हैं। रास्ते में कोई ठहराव नहीं है।",
            "अपना संस्थान पहचान पत्र साथ रखें। इसके बिना वेधशाला के द्वार पर प्रवेश नहीं मिलेगा।",
        ]),
        ("भोजन", [
            "रात का भोजन 21:00 बजे वेधशाला के भोजनालय में मिलेगा। भोजन शाकाहारी है।",
            "पानी की बोतल साथ लाएँ। डेक पर खाने की कोई चीज़ न ले जाएँ।",
        ]),
    ]),
    ("सुरक्षा", [
        ("डेक पर", [
            "अवलोकन डेक ज़मीन से 12 मीटर ऊँचा है। रेलिंग पर न झुकें और सीढ़ियों पर दौड़ें नहीं।",
            "बारिश होने पर दूरबीन को तुरंत ढक दें और प्रशिक्षक के कहने पर ही नीचे उतरें।",
        ]),
        ("आपात स्थिति", [
            "आपात स्थिति में ड्यूटी प्रशिक्षक को एक्सटेंशन 214 पर फ़ोन करें।",
            "प्राथमिक उपचार पेटी बस संख्या 1 में और डेक के प्रवेश द्वार पर रखी है।",
        ]),
        ("वापसी", [
            "वापसी की बस 22:15 बजे चलेगी। सभी प्रशिक्षुओं की गिनती पूरी होने तक बस नहीं चलेगी।",
        ]),
    ]),
]

STYLE = """body{font:15px/1.5 Helvetica,Arial,sans-serif;color:#111;margin:0}
section{page-break-after:always;padding:8mm 6mm}section:last-child{page-break-after:auto}
h1{font-size:24px;margin:0 0 14px}h2{font-size:17px;margin:20px 0 6px}p{margin:0 0 9px}"""
SLIDE = """<!doctype html><meta charset="utf-8"><style>
html,body{{margin:0;height:100%;background:#101826;color:#f4f1ea;font-family:Helvetica,Arial,'Kohinoor Devanagari',sans-serif}}
main{{box-sizing:border-box;height:100%;padding:70px 90px}}small{{color:#e9b44c;font-size:22px;letter-spacing:.04em}}
h1{{font-size:58px;margin:18px 0 34px}}li{{font-size:36px;margin:0 0 20px}}ul{{margin:0;padding-left:44px}}
</style><main><small>Briefing class {n} of {total}</small><h1>{title}</h1><ul>{points}</ul></main>"""


def chrome(*args):
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", *args],
                   check=True, capture_output=True, timeout=120)


def printed(name, title, content, style=STYLE):
    pages = "".join(
        "<section><h1>{}</h1>{}</section>".format(html.escape(head), "".join(
            f"<h2>{html.escape(sub)}</h2>" + "".join(f"<p>{html.escape(line)}</p>" for line in lines)
            for sub, lines in blocks)) for head, blocks in content)
    source = OUT / f"{name}.html"
    source.write_text(f'<!doctype html><meta charset="utf-8"><title>{html.escape(title)}</title>'
                      f"<style>{style}</style>{pages}\n")
    chrome(f"--print-to-pdf={OUT / f'{name}.pdf'}", "--no-pdf-header-footer", source.as_uri())


def handout(folder):
    printed("handout", "Observatory field visit: trainee handout", HANDOUT)


def circular(folder):
    # Chrome writes Hindi as joined shapes with the text they stand for noted beside them, as most tools do.
    printed("circular-hi", CIRCULAR[0][0], CIRCULAR,
            STYLE.replace("Helvetica,Arial,sans-serif", "'Kohinoor Devanagari','Noto Sans Devanagari',sans-serif"))


def notes():
    import docx
    doc = docx.Document()
    doc.add_heading("Field visit: glossary and formulas", 0)
    for head, lines in NOTES:
        doc.add_heading(head, 1)
        for line in lines:
            doc.add_paragraph(line)
    doc.save(OUT / "notes.docx")


def deck():
    from pptx import Presentation
    deck = Presentation()
    for title, points, _, _ in CLASS:
        slide = deck.slides.add_slide(deck.slide_layouts[1])
        slide.shapes.title.text = title
        slide.placeholders[1].text = "\n".join(points)
    deck.save(OUT / "deck.pptx")


def slides(folder):
    out = []
    for n, (title, points, _, _) in enumerate(CLASS, 1):
        page = folder / f"slide{n}.html"
        page.write_text(SLIDE.format(n=n, total=len(CLASS), title=html.escape(title),
                                     points="".join(f"<li>{html.escape(p)}</li>" for p in points)))
        chrome(f"--screenshot={folder / f'slide{n}.png'}", "--window-size=1280,720", page.as_uri())
        out.append(folder / f"slide{n}.png")
    return out


def seconds(path):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                                capture_output=True, text=True, check=True).stdout)


def narrate(folder, pictures):
    """Records each part with the speech service, then joins slides and sound into one film with its captions."""
    from learning import speech
    engine = speech.Sarvam(speech.credential(), questions=0, clips=0, characters=4000, timeout=60)
    gap, films, lines, at = .7, [], [], 0.0
    for n, ((_, _, lang, said), picture) in enumerate(zip(CLASS, pictures), 1):
        sound = folder / f"part{n}.mp3"
        sound.write_bytes(engine.say(said, lang))
        length = seconds(sound)
        film = folder / f"part{n}.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", "5", "-i", str(picture), "-i", str(sound),
                        "-af", f"apad=pad_dur={gap}", "-t", f"{length + gap:.3f}", "-c:v", "libx264", "-tune", "stillimage",
                        "-pix_fmt", "yuv420p", "-crf", "30", "-c:a", "aac", "-b:a", "64k", "-ac", "1", "-ar", "24000",
                        str(film)], check=True, capture_output=True)
        films.append(film)
        # Captions: the sentences of the part, each given its share of the part's time by its length.
        import re
        sentences = [s for s in re.split(r"(?<=[.!?।])\s+", said) if s]
        total, start = sum(map(len, sentences)), at
        for sentence in sentences:
            end = start + length * len(sentence) / total
            lines.append((start, end, sentence))
            start = end
        at += seconds(film)
    listing = folder / "films.txt"
    listing.write_text("".join(f"file '{f}'\n" for f in films))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy",
                    "-movflags", "+faststart", str(OUT / "class.mp4")], check=True, capture_output=True)
    stamp = lambda t: f"{int(t) // 3600:02d}:{int(t) % 3600 // 60:02d}:{t % 60:06.3f}"
    (OUT / "class.vtt").write_text("WEBVTT\n\n" + "\n\n".join(f"{stamp(a)} --> {stamp(b)}\n{s}" for a, b, s in lines) + "\n")
    (OUT / "class.json").write_text(json.dumps(dict(
        seconds=round(seconds(OUT / "class.mp4"), 2), characters=sum(len(c[3]) for c in CLASS),
        parts=[dict(title=t, lang=lang, said=said) for t, _, lang, said in CLASS],
        lines=[dict(start=round(a, 2), end=round(b, 2), text=s) for a, b, s in lines]), ensure_ascii=False, indent=1) + "\n")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--narrate", action="store_true", help="Record the class with the speech service. Paid.")
    p.add_argument("--only", choices=["handout", "circular", "notes", "deck"], nargs="*",
                   help="Build these and leave the other files as they are.")
    args = p.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for name, build in (("handout", lambda: handout(folder)), ("circular", lambda: circular(folder)),
                            ("notes", notes), ("deck", deck)):
            if not args.only or name in args.only:
                build()
        if args.narrate:
            narrate(folder, slides(folder))
    for f in sorted(OUT.iterdir()):
        print(f"{f.stat().st_size:>9,}  {f.name}")


if __name__ == "__main__":
    main()
