"""Measure the class archive on its sample material and a fixed question set.

    python -m evals.archive.run                    reading and search. Free, and the same every time
    python -m evals.archive.run --fetch            first fetch the public documents listed in documents.json
    python -m evals.archive.run --held-out         the 37 questions kept apart from the 72 the search rules were set on
    python -m evals.archive.run --words            search by words alone, as on a machine without the encoder's files
    SARVAM_API_KEY=... python -m evals.archive.run --transcribe   also transcribe the sample class (about 1.1 rupees)
    SARVAM_API_KEY=... python -m evals.archive.run --ask          also put the questions to the tutor (about 10 rupees)

What is measured:
  reading   each sentence of the sample files, as written in scripts/archive_sample.py, found letter for letter
            in what was read. For the public documents: pages read, pages with no text, pages some text was left out of.
  search    for each question, where the first passage that answers it ranks. The sample files stand among
            the public documents, in one course, as a trainer's archive would hold them. Measured twice when
            the encoder's files are on this machine: by words alone, and by words and meaning together.
  transcript  the speech service's words for the sample class against the script, by word.
  tutor     whether the answer rests on the right page or minute, states the fact, and is in the asker's language.

Every question goes through the routes a browser uses.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
from pathlib import Path
import re
import statistics
import sys
import tempfile
import time
import unicodedata
from urllib import request

from evals.ask.run import NoSearch, PRICE, Receipts
from learning import archive, ask, speech
from learning.learner import COURSES, ROOT
from learning.server import create_app
from scripts import archive_sample as sample

HERE = Path(__file__).resolve().parent
FIXTURES = ROOT / "tests" / "fixtures" / "archive"
LOCAL = ROOT / ".local" / "archive-docs"
SAMPLE = dict(handout=("handout.pdf", "Visit handout"), notes=("notes.docx", "Glossary and formulas"),
              deck=("deck.pptx", "Briefing slides"), circular=("circular-hi.pdf", "यात्रा और सुरक्षा निर्देश"),
              **{"class": ("class.mp4", "Briefing class recording")})
COURSE = "sky"


def fetch():
    """Fetches the listed public documents that are not here yet. Each is checked against its recorded hash."""
    LOCAL.mkdir(parents=True, exist_ok=True)
    for doc in json.loads((HERE / "documents.json").read_text())["documents"]:
        path = LOCAL / f"{doc['name']}.pdf"
        if path.exists():
            continue
        try:
            with request.urlopen(request.Request(doc["url"], headers={"User-Agent": "document-check"}), timeout=60) as reply:
                raw = reply.read(20_000_000)
        except OSError as err:
            print(f"  {doc['name']}: not fetched ({type(err).__name__})")
            continue
        same = hashlib.sha256(raw).hexdigest() == doc["sha256"]
        print(f"  {doc['name']}: {len(raw):,} bytes{'' if same else ', changed since it was recorded: not used'}")
        if same:
            path.write_bytes(raw)


def public():
    """The public documents that are here and are the files that were recorded."""
    out = []
    for doc in json.loads((HERE / "documents.json").read_text())["documents"]:
        path = LOCAL / f"{doc['name']}.pdf"
        if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == doc["sha256"]:
            out.append((doc, path))
    return out


class Shelf:
    """An app with a trainer who has uploaded the material, and a trainee on the course."""

    def __init__(self, home, speaker=None, scribe=None, minutes=0, captions=True, others=True, meaning=None):
        self.now = 1_800_000_000.0
        self.app = create_app(home, clock=lambda: self.now, teacher_code="246810", speaker=speaker, scribe=scribe,
                              finder=NoSearch(), shelf=dict(minutes=minutes, price=speech.Sarvam.HEAR_PRICE, meaning=meaning))
        self.c = self.app.test_client()
        self.c.get("/api/state")
        for course in COURSES:
            self.post("path", course=course)
        self.post("teacher/enter", code="246810")
        self.store = self.app.extensions["archive"]
        self.ids, self.others = {}, {}
        for name, (file, title) in SAMPLE.items():
            self.ids[name] = self.upload(FIXTURES / file, title)
        if captions:
            sent = self.c.put(f"/api/teacher/archive/{self.ids['class']}/captions", data=(FIXTURES / "class.vtt").read_bytes(),
                              content_type="text/vtt")
            assert sent.status_code == 200, sent.json
        for doc, path in public() if others else []:
            self.others[doc["name"]] = self.upload(path, doc["about"][:100])
        # The parts of the class as it was recorded: [(start, end)] in seconds, from its own captions.
        lines = json.loads((FIXTURES / "class.json").read_text())
        spans, at = [], 0
        for part in lines["parts"]:
            count = len([s for s in re.split(r"(?<=[.!?।])\s+", part["said"]) if s])
            mine = lines["lines"][at:at + count]
            spans.append((mine[0]["start"], mine[-1]["end"]))
            at += count
        self.spans = spans

    def post(self, route, **payload):
        reply = self.c.post("/api/" + route, json=payload)
        assert reply.status_code == 200, (route, reply.status_code, reply.json)
        return reply.json

    def upload(self, path, title):
        raw = path.read_bytes()
        made = self.post("teacher/archive", course=COURSE, title=title, name=path.name, size=len(raw))
        sent = self.c.put(f"/api/teacher/archive/{made['id']}/file", data=raw, content_type="application/octet-stream")
        assert sent.status_code == 200, (path.name, sent.json)
        self.store.wait()
        return made["id"]

    def listed(self):
        return {i["id"]: i for i in self.c.get("/api/teacher/archive").json["items"]}

    def answers(self, gold, item, place, upto=None, long=False):
        """Whether a passage of this item at this place is one the question's answer is in.

        A caption passage is a few seconds and belongs to the part its middle is in. long is for the
        passages of a transcript, which can run across two parts: it holds a part it covers half of.
        """
        for name, where in gold:
            if self.ids[name] != item:
                continue
            if name == "class":
                start, end = self.spans[where - 1]
                middle = place if upto is None else (place + upto) / 2
                if long and upto is not None:
                    if min(upto, end) - max(place, start) >= (end - start) / 2:
                        return True
                elif start - 1 <= middle <= end + 1:
                    return True
            elif int(place) == where:
                return True
        return False


def encoder():
    """The app's own on-device encoder, as the server gives it to the archive. None when its files are not here."""
    try:
        from learning import encoding
    except ImportError:
        return None
    if not (encoding.PATH / "onnx/model_q4.onnx_data").is_file():
        return None
    return archive.Meaning(encoding.Encoder, encoding.REVISION[:12])


def plain(text):
    return " ".join(unicodedata.normalize("NFC", text).split())


def reading(shelf):
    """Each sentence of the sample files, as written, looked for in what was read from the built file."""
    wanted = dict(
        handout=[line for _, blocks in sample.HANDOUT for _, lines in blocks for line in lines],
        circular=[line for _, blocks in sample.CIRCULAR for _, lines in blocks for line in lines],
        notes=[line for _, lines in sample.NOTES for line in lines],
        deck=[point for _, points, _, _ in sample.CLASS for point in points])
    out = {}
    for name, lines in wanted.items():
        read = plain(" ".join(p["text"] for p in shelf.store.parts(shelf.ids[name])))
        # A paragraph may be several sentences. Each sentence is looked for by itself.
        sentences = [s for line in lines for s in re.split(r"(?<=[.!?।])\s+", line) if s]
        missing = [s for s in sentences if plain(s) not in read]
        out[name] = dict(sentences=len(sentences), found=len(sentences) - len(missing), missing=missing[:5])
    listed = shelf.listed()
    documents = []
    for name, key in shelf.others.items():
        item = listed[key]
        documents.append(dict(name=name, state=item["state"], pages=int(item["size"] or 0), passages=item["passages"],
                              no_text=item["blank"], text_left_out=len(item["lost"])))
    return dict(sample=out, public=documents)


def searching(shelf, questions):
    rows = []
    for q in questions:
        start = time.perf_counter()
        hits = shelf.post("archive/find", q=q["q"], course=COURSE)["hits"]
        took = time.perf_counter() - start
        rank = next((i for i, h in enumerate(hits, 1) if shelf.answers(q.get("gold", []), h["item"]["id"], h["place"], h["upto"])), None)
        rows.append(dict(id=q["id"], kind=q["kind"], q=q["q"], hits=len(hits), rank=rank, ms=round(took * 1000, 1),
                         first=f"{hits[0]['item']['title'][:30]} @ {hits[0]['place']}" if hits else None))
    return rows


def summary(rows):
    kinds = {}
    for row in rows:
        kinds.setdefault(row["kind"], []).append(row)
    out = {}
    for kind, mine in kinds.items():
        if kind == "none":
            out[kind] = dict(questions=len(mine), nothing_found=sum(not r["hits"] for r in mine))
            continue
        ranks = [r["rank"] for r in mine]
        out[kind] = dict(questions=len(mine), first=sum(r == 1 for r in ranks), top3=sum(bool(r) and r <= 3 for r in ranks),
                         top8=sum(bool(r) and r <= 8 for r in ranks),
                         found=sum(bool(r) for r in ranks), mrr=round(sum(1 / r for r in ranks if r) / len(ranks), 3))
    answerable = [r for r in rows if r["kind"] != "none"]
    out["all answerable"] = dict(questions=len(answerable), first=sum(r["rank"] == 1 for r in answerable),
                                 top3=sum(bool(r["rank"]) and r["rank"] <= 3 for r in answerable),
                                 top8=sum(bool(r["rank"]) and r["rank"] <= 8 for r in answerable),
                                 found=sum(bool(r["rank"]) for r in answerable),
                                 mrr=round(sum(1 / r["rank"] for r in answerable if r["rank"]) / len(answerable), 3))
    return out


# A Hindi word keeps its vowel signs: they are marks, which the pattern for a letter alone does not take.
WORD = re.compile(r"(?:[^\W_]|[\u0900-\u0963\u0966-\u097f])+")


def tokens(text):
    """Words as compared, strictly: no case, no punctuation, digits and number words as they are."""
    return WORD.findall(unicodedata.normalize("NFC", text).casefold())


UNITS = dict(zip("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
                 "eighteen nineteen".split(), range(1, 20)))
TENS = dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10)))
ORDINALS = {"1st": "first", "2nd": "second", "3rd": "third", "4th": "fourth", "5th": "fifth"}
SPELT = {"millimeter": "millimetre", "millimeters": "millimetres", "centered": "centred", "बीस": "20", "तीस": "30"}


def normal(text):
    """Words as a listener would count them the same: 'twelve hundred' is 1200, 'millimeters' is 'millimetres',
    'log book' is 'logbook', and in Hindi a nukta, a chandrabindu or a nasal written two ways is one spelling."""
    text = unicodedata.normalize("NFD", text.casefold()).replace("\u093c", "").replace("\u0901", "\u0902")
    text = re.sub("[\u0919\u091e\u0923\u0928\u092e]\u094d(?=[\u0915-\u092e])", "\u0902", text)
    words = [SPELT.get(w, ORDINALS.get(w, w)) for w in WORD.findall(unicodedata.normalize("NFC", text))]
    out, i = [], 0
    while i < len(words):
        w, value, used = words[i], None, 0
        if w in UNITS or w in TENS:
            value, used = UNITS.get(w, TENS.get(w)), 1
            if w in TENS and i + 1 < len(words) and UNITS.get(words[i + 1], 99) < 10:
                value, used = value + UNITS[words[i + 1]], 2
            if i + used < len(words) and words[i + used] == "hundred":
                value, used = value * 100, used + 1
                rest = i + used + (words[i + used:i + used + 1] == ["and"])
                if rest < len(words) and (words[rest] in UNITS or words[rest] in TENS):
                    more, took = UNITS.get(words[rest], TENS.get(words[rest])), 1
                    if words[rest] in TENS and rest + 1 < len(words) and UNITS.get(words[rest + 1], 99) < 10:
                        more, took = more + UNITS[words[rest + 1]], 2
                    value, used = value + more, rest + took - i
        elif w == "hundred":
            value, used = 100, 1
        if value is None:
            out.append(w)
            i += 1
        else:
            out.append(str(value))
            i += used
    return " ".join(out).replace("log book", "logbook").replace("आई पी एस", "आईपीस").split()


def distance(a, b):
    """Words to change, add or drop to turn a into b."""
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        last, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            last, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, last + (x != y))
    return row[-1]


def transcript(home, questions, meaning=None):
    """The sample class through the real speech service: its words against the script, and search over them."""
    scribe = speech.Sarvam(speech.credential(), questions=0, clips=40, characters=0, timeout=60)
    shelf = Shelf(home, scribe=scribe, minutes=5, captions=False, others=False, meaning=meaning)
    key = shelf.ids["class"]
    offer = shelf.listed()[key]["cost"]
    start = time.monotonic()
    shelf.post(f"teacher/archive/{key}/transcribe")
    shelf.store.wait()
    took = time.monotonic() - start  # with the encoder here, this includes making the passages' vectors
    item = shelf.listed()[key]
    parts = shelf.store.parts(key)
    said = json.loads((FIXTURES / "class.json").read_text())["parts"]
    # The transcript's passages do not start and end where the script's parts do. The whole talk is compared,
    # and each language by its own run of words: the Hindi part is the heard text from its first Hindi word to its last.
    heard = " ".join(p["text"] for p in parts)
    hindi = re.search(r"[\u0900-\u097f].*[\u0900-\u097f][^\w]*", heard, re.S)
    by_lang = dict(hi=hindi[0] if hindi else "", en=heard[:hindi.start()] + " " + heard[hindi.end():] if hindi else heard)
    rates = {}
    for lang, name in (("en", "english"), ("hi", "hindi")):
        script = " ".join(part["said"] for part in said if part["lang"] == lang)
        strict, same = (tokens(script), tokens(by_lang[lang])), (normal(script), normal(by_lang[lang]))
        rates[name] = dict(words=len(strict[0]), strict=round(distance(*strict) / len(strict[0]), 3),
                           normalised=round(distance(*same) / len(same[0]), 3), errors_normalised=distance(*same))
    spoken = [q for q in questions if any(name == "class" for name, _ in q.get("gold", []))]
    rows = []
    for q in spoken:
        hits = shelf.post("archive/find", q=q["q"], item=key)["hits"]
        gold = [g for g in q["gold"] if g[0] == "class"]
        rows.append(dict(id=q["id"], rank=next((i for i, h in enumerate(hits, 1)
                                                if shelf.answers(gold, key, h["place"], h["upto"], long=True)), None)))
    return dict(state=item["state"], words=item["words"], passages=item["passages"], offered=offer, seconds_to_make=round(took, 1),
                rupees=round(offer["minutes"] * speech.Sarvam.HEAR_PRICE, 2) if offer else None,
                word_error_rate=rates,
                search_within=dict(questions=len(rows), first=sum(r["rank"] == 1 for r in rows), top3=sum(bool(r["rank"]) and r["rank"] <= 3 for r in rows)),
                missed=[r["id"] for r in rows if r["rank"] != 1],
                said=[part["said"] for part in said], heard=[dict(start=p["place"], end=p["upto"], text=p["text"]) for p in parts],
                left=scribe.left())


def judge(shelf, q, got, status):
    if status != 200:
        return dict(answered=False)
    course = [p for p in got["parts"] if p["basis"] == "course"]
    text = "\n".join(p["text"] for p in got["parts"])
    filed = [s for s in got["sources"] if s.get("kind")]
    if q["kind"] == "none":
        # Nothing in the archive answers it. Any answer must not rest on an archive passage.
        return dict(rests_on_no_archive_passage=not (filed and course))
    checks = dict(answered=got["mode"] == "ai",
                  rests_on_the_right_place=any(shelf.answers(q["gold"], s["item"], s["start"], s["end"]) for s in filed),
                  states_the_fact=any(re.search(pattern, text, re.I) for pattern in q["fact"]))
    if got["mode"] == "ai":
        # A question in Roman Hindi is answered in Roman Hindi, and tagged so the Hindi voice reads it.
        checks["language"] = got["lang"] == {"hinglish": "hi-Latn"}.get(q["lang"], q["lang"])
    return checks


def asking(home, questions, meaning=None):
    speaker = speech.Sarvam(speech.credential(), questions=len(questions) + 10, clips=0, characters=0, timeout=40)
    shelf = Shelf(home, speaker=speaker, meaning=meaning)
    shelf.store.wait()
    receipts = Receipts()
    logging.getLogger("learning.server").addHandler(receipts)
    logging.getLogger("learning.server").setLevel(logging.INFO)
    hindi = shelf.app.test_client()
    hindi.set_cookie("orbit_learner", shelf.c.get_cookie("orbit_learner").value)
    rows = []
    for q in questions:
        shelf.now += 30
        shelf.post("language", lang="hi" if q["lang"] == "hi" else "en")
        before, start = len(receipts.seen), time.monotonic()
        # Asked from a lesson of the course, as a trainee who has not opened the file would.
        reply = shelf.c.post("/api/ask", json=dict(lesson="phases", at=30, q=q["q"], earlier=[]))
        wall = time.monotonic() - start
        got = reply.get_json()
        receipt = receipts.seen[-1] if len(receipts.seen) > before else {}
        checks = judge(shelf, q, got, reply.status_code)
        names = {key: name for name, key in shelf.ids.items()}
        rows.append(dict(id=q["id"], kind=q["kind"], q=q["q"], status=reply.status_code, seconds=round(wall, 2), receipt=receipt,
                         checks=checks, passed=bool(checks) and all(checks.values()),
                         reply={k: got.get(k) for k in ("mode", "why", "lang", "parts", "code")},
                         cited=[[names.get(s.get("item"), s.get("lesson")), s["start"]] for s in got.get("sources", [])]))
        print(f"{'ok  ' if rows[-1]['passed'] else 'MISS'} {q['id']:<10} {wall:5.1f}s {str(got.get('mode', got.get('code'))):<8}"
              f" {' '.join(k for k, v in checks.items() if not v)}", flush=True)
    kinds = {}
    for row in rows:
        kinds.setdefault(row["kind"], []).append(row["passed"])
    times = sorted(r["receipt"]["elapsed_ms"] / 1000 for r in rows if "elapsed_ms" in r["receipt"])
    sent = sum(r["receipt"].get("input_tokens") or 0 for r in rows)
    written = sum(r["receipt"].get("output_tokens") or 0 for r in rows)
    checks = {}
    for row in rows:
        for name, passed in row["checks"].items():
            checks.setdefault(name, []).append(passed)
    return dict(summary=dict(
        questions=len(rows), passed=sum(r["passed"] for r in rows), by_kind={k: f"{sum(v)} of {len(v)}" for k, v in kinds.items()},
        by_check={k: f"{sum(v)} of {len(v)}" for k, v in checks.items()},
        course_parts=dict(claimed_by_the_model=sum(r["receipt"].get("claimed", 0) for r in rows),
                          passed_the_quote_check=sum(r["receipt"].get("course_parts", 0) for r in rows)),
        seconds=dict(median=round(statistics.median(times), 2), longest=times[-1]) if times else {},
        tokens=dict(sent=sent, written=written), rupees=round(sent * PRICE["tokens_in"] + written * PRICE["tokens_out"], 2),
        left=speaker.left()), items=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fetch", action="store_true", help="fetch the public documents that are missing")
    parser.add_argument("--transcribe", action="store_true", help="also transcribe the sample class with the speech service. Paid")
    parser.add_argument("--ask", action="store_true", help="also put the questions to the tutor. Paid")
    parser.add_argument("--only", nargs="*", help="question ids or kinds")
    parser.add_argument("--words", action="store_true", help="search by words alone, without the on-device encoder")
    parser.add_argument("--held-out", action="store_true",
                        help="use held_out.json: questions written after the search rules were fixed, and never used to set them")
    parser.add_argument("--out")
    args = parser.parse_args()
    args.out = args.out or str(HERE / "results" / time.strftime("%Y-%m-%d" + ("-held-out" if args.held_out else "") + ".json"))
    if args.fetch:
        fetch()
    questions = json.loads((HERE / ("held_out.json" if args.held_out else "questions.json")).read_text())
    if args.only:
        questions = [q for q in questions if q["id"] in args.only or q["kind"] in args.only]
    out = Path(args.out)
    result = json.loads(out.read_text()) if out.exists() else {}
    result["run"] = dict(when=time.strftime("%Y-%m-%d %H:%M"), questions=len(questions), public_documents=len(public()),
                         prices=dict(PRICE, heard_minute=speech.Sarvam.HEAR_PRICE))
    by_meaning = None if args.words else encoder()
    with tempfile.TemporaryDirectory() as home:
        start = time.perf_counter()
        shelf = Shelf(home, meaning=by_meaning)
        shelf.store.wait()
        counts = shelf.store.run("SELECT COUNT(*) FROM archive_parts")[0][0]
        vectors = shelf.store.run("SELECT COUNT(*) FROM archive_vectors")[0][0]
        result["shelf"] = dict(items=len(shelf.ids) + len(shelf.others), passages=counts, vectors=vectors,
                               encoder=by_meaning.tag if by_meaning else None, seconds_to_build=round(time.perf_counter() - start, 1))
        result["reading"] = reading(shelf)
        # By words alone first: the same shelf with the encoder put aside.
        shelf.store.meaning = None
        rows = searching(shelf, questions)
        result["search_by_words"] = dict(summary=summary(rows), median_ms=statistics.median(r["ms"] for r in rows), items=rows)
        print(json.dumps(dict(shelf=result["shelf"], reading=result["reading"], search_by_words=result["search_by_words"]["summary"],
                              median_ms=result["search_by_words"]["median_ms"]), ensure_ascii=False, indent=1))
        if by_meaning and not by_meaning.off:
            shelf.store.meaning = by_meaning
            rows = searching(shelf, questions)
            result["search"] = dict(summary=summary(rows), median_ms=statistics.median(r["ms"] for r in rows), items=rows)
            print(json.dumps(dict(search=result["search"]["summary"], median_ms=result["search"]["median_ms"]),
                             ensure_ascii=False, indent=1))
        else:
            result["search"] = result["search_by_words"]
        for row in rows:
            if row["kind"] != "none" and row["rank"] != 1 or row["kind"] == "none" and row["hits"]:
                print(f"  {row['id']:<10} rank {row['rank']}  first: {row['first']}")
    if args.transcribe:
        with tempfile.TemporaryDirectory() as home:
            result["transcript"] = transcript(home, questions, by_meaning)
        print(json.dumps({k: v for k, v in result["transcript"].items() if k not in ("said", "heard")}, ensure_ascii=False, indent=1))
    if args.ask:
        with tempfile.TemporaryDirectory() as home:
            result["tutor"] = asking(home, questions, by_meaning)
        print(json.dumps(result["tutor"]["summary"], ensure_ascii=False, indent=1))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n")
    print("Saved", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
