"""Record the prepared explanations as voice clips, so Listen works with no speech service connected.

    python scripts/voice_pack.py                         # what would be made: no calls, no cost
    SARVAM_API_KEY=... python scripts/voice_pack.py --make

Each clip is the explanation exactly as the learner app serves it, in English and in Hindi. A clip
is named by its words, its language and its voice, so an explanation a teacher later edits simply
has no clip until this is run again. An explanation with formulas is read from its spoken form in
content/spoken.json, written and checked by a person: "(s−2)² + 1" becomes "the quantity s minus two,
squared, plus one". A formula explanation with no such entry (a teacher changed it since) is put
into words by the model, and the ledger says so. Every new clip is transcribed back and compared
with what was meant to be said. The ledger media/voice/pack.json keeps the words, the spoken form,
who wrote it and that comparison for a reader to check. It holds no key.
"""
from __future__ import annotations

import argparse
import difflib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from learning import ask, learner, speech, voice
from learning.learner import COURSES
from learning.server import create_app

LEDGER = voice.PACK / "pack.json"
SPOKEN = ROOT / "content" / "spoken.json"
WINDOW = 25  # seconds of a clip transcribed in one request


class NoSearch:
    def within(self, *args, **options): return None
    def search(self, *args, **options): return None


def explanations():
    """Every prepared explanation as served: [dict(lesson, topic, lang, text)], one for each wording."""
    seen, out = set(), []
    with tempfile.TemporaryDirectory() as home:
        app = create_app(home, finder=NoSearch())
        for reader in ("en", "hi"):
            client = app.test_client()
            client.get("/api/state")
            for course in COURSES:
                client.post("/api/path", json=dict(course=course))
            if reader != "en":
                client.post("/api/language", json=dict(lang=reader))
            for course in COURSES.values():
                for lesson in course["lessons"]:
                    length = learner.length(lesson)
                    if not learner.external(lesson):
                        client.post("/api/view", json=dict(lesson=lesson["id"], position=length, ranges=[[0, length]]))
                    for topic, chapter in enumerate(lesson["chapters"]):
                        if learner.external(lesson):
                            client.post("/api/section", json=dict(lesson=lesson["id"], topic=topic))
                        item = client.post("/api/study", json=dict(lesson=lesson["id"], at=chapter["end"], kind="explain", topic=topic)).get_json()
                        text, lang = voice.narration(item["title"], item["steps"]), item.get("lang", "en")
                        key = voice.name(text, lang)
                        if key not in seen:
                            seen.add(key)
                            out.append(dict(lesson=lesson["id"], topic=topic, lang=lang, key=key, text=text))
    return out


def reviewed():
    """The checked spoken forms: {(lang, text on the page): words to say}."""
    return {(row["lang"], row["text"]): row["said"] for row in json.loads(SPOKEN.read_text())}


def smaller(sound, folder):
    """The clip as mono speech at 40 kbit/s: a third of the size it arrives at, with no audible loss for a voice."""
    raw, out = Path(folder) / "in.mp3", Path(folder) / "out.mp3"
    raw.write_bytes(sound)
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(raw), "-ac", "1", "-ar", "24000", "-b:a", "40k", str(out)],
                   check=True, timeout=60)
    return out.read_bytes()


def seconds(path):
    shown = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                           capture_output=True, text=True, check=True, timeout=30).stdout
    return float(shown.strip())


def heard(engine, path, folder):
    """The clip transcribed back, a window at a time: the service takes half a minute at most."""
    said, length, at = [], seconds(path), 0
    while at < length - .2:
        part = Path(folder) / f"part{at}.mp3"
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-ss", str(at), "-t", str(WINDOW), "-i", str(path),
                        "-c", "copy", str(part)], check=True, timeout=60)
        said.append(engine.hear(part.read_bytes(), "audio/mpeg")[0])
        at += WINDOW
    return " ".join(said)


UNITS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
# One spelling for what sounds the same: a fraction, an ordinal, a Hindi number word, "per cent".
ALIKE = {"half": "2", "fourth": "4", "quarter": "4", "fifth": "5", "first": "1 st", "second": "2 nd", "percent": "%", "प्रतिशत": "%",
         "शून्य": "0", "एक": "1", "दो": "2", "तीन": "3", "चार": "4", "पांच": "5", "छह": "6", "छः": "6", "सात": "7",
         "आठ": "8", "नौ": "9", "दस": "10", "बीस": "20", "सौ": "100"}


def words(text):
    """The words as compared. What sounds the same is one token however it is written:
    "twenty eight" and "28", "one half" and "1/2", "2t" and "2 t", "metres" and "meters", "आठ" and "8"."""
    out = []
    # Hindi written with or without the nukta, with chandrabindu or anusvara, is the same word said.
    text = unicodedata.normalize("NFD", text.casefold()).replace("\u093c", "").replace("\u0901", "\u0902")
    # "-1" is "minus one".
    text = re.sub(r"(?<!\w)[-−](?=\d)", " minus ", text.replace("_", " "))
    for word in re.findall(r"[\w\u0900-\u0963\u0966-\u097F]+|%", text):
        if word in UNITS:
            if out and out[-1] in ("20", "30", "40", "50", "60", "70", "80", "90") and UNITS.index(word) < 10:
                out[-1] = str(int(out[-1]) + UNITS.index(word))
            else:
                out.append(str(UNITS.index(word)))
        elif word in TENS:
            out.append(str(20 + 10 * TENS.index(word)))
        elif word == "hundred" and out and out[-1].isdigit():
            out[-1] = str(int(out[-1]) * 100)
        elif word in ALIKE:
            out.extend(ALIKE[word].split())
        else:
            # British and American spellings of one word: colour, metre, neighbouring.
            word = re.sub(r"tre(s?)$", r"ter\1", re.sub(r"(?<=[a-z]{2})our", "or", word))
            out.extend(re.findall(r"\d+|[^\d]+", word))
    return out


def alike(said, back):
    return round(difflib.SequenceMatcher(None, words(said), words(back)).ratio(), 3)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--make", action="store_true", help="make the missing clips. This costs money.")
    parser.add_argument("--characters", type=int, default=45000, help="most characters to have read aloud in this run")
    parser.add_argument("--only", nargs="*", help="lesson ids")
    parser.add_argument("--score", action="store_true", help="compare again what each clip was heard to say with what was meant. No calls.")
    args = parser.parse_args()
    if args.score:
        rows = json.loads(LEDGER.read_text())
        for row in rows:
            row["similarity"] = alike(row["said"], row["heard"])
        LEDGER.write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n")
        low = sorted(rows, key=lambda row: row["similarity"])[:5]
        print(len(rows), "clips. Lowest:", ", ".join(f"{row['lesson']}.{row['topic']} {row['lang']} {row['similarity']}" for row in low))
        return 0
    wanted = [e for e in explanations() if not args.only or e["lesson"] in args.only]
    ledger = {row["key"]: row for row in json.loads(LEDGER.read_text())} if LEDGER.is_file() else {}
    checked = reviewed()
    # A clip is made when there is none, or when its spoken form has been rewritten since it was recorded.
    stale = lambda e: (e["lang"], e["text"]) in checked and ledger.get(e["key"], {}).get("said") != checked[e["lang"], e["text"]]
    missing = [e for e in wanted if not (voice.PACK / (e["key"] + ".mp3")).is_file() or stale(e)]
    print(f"{len(wanted)} explanations, {len(missing)} to record, "
          f"{sum(len(checked.get((e['lang'], e['text']), e['text'])) for e in missing)} characters to read")
    if not args.make or not missing:
        return 0
    engine = speech.Sarvam(speech.credential(), questions=len(missing) + 5, clips=3 * len(missing), characters=args.characters, timeout=60)
    voice.PACK.mkdir(parents=True, exist_ok=True)
    try:
        for e in missing:
            with tempfile.TemporaryDirectory() as folder:
                said = checked.get((e["lang"], e["text"]))
                by = "reviewed" if said else "as written" if ask.speakable(e["text"]) else "model"
                said = said or ask.spoken(engine, e["text"])
                if not said:
                    print("SKIP", e["lesson"], e["topic"], e["lang"], "could not be put into spoken words")
                    continue
                dest = voice.PACK / (e["key"] + ".mp3")
                temp = dest.with_suffix(".part")
                temp.write_bytes(smaller(engine.say(said, e["lang"]), folder))
                back = heard(engine, temp, folder)
                temp.replace(dest)
                ledger[e["key"]] = dict(e, said=said, by=by, heard=back, seconds=round(seconds(dest), 1), bytes=dest.stat().st_size,
                                        similarity=alike(said, back))
                print(f"{ledger[e['key']]['similarity']:.2f} {e['lesson']}.{e['topic']} {e['lang']} {ledger[e['key']]['seconds']}s", flush=True)
    except speech.ServiceError as err:
        print("Stopped:", err)
    finally:
        # Only clips that an explanation still uses stay in the ledger.
        kept = [ledger[e["key"]] for e in explanations() if e["key"] in ledger]
        for row in kept:
            if checked.get((row["lang"], row["text"])) == row["said"]:
                row["by"] = "reviewed"
        LEDGER.write_text(json.dumps(kept, ensure_ascii=False, indent=1) + "\n")
        print("left", engine.left())
    return 0


if __name__ == "__main__":
    sys.exit(main())
