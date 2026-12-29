"""Put the fixed question set to the course tutor through the learner app, against the real service.

    SARVAM_API_KEY=... python -m evals.ask.run            # the 58 questions
    SARVAM_API_KEY=... python -m evals.ask.run --voice    # and read 12 answers aloud and transcribe them back
    python -m evals.ask.run --offline                     # no service: what the course alone answers

This costs money: about 60 chat calls, and with --voice 12 short clips each way. Every question
goes through the same route a learner's browser uses, so the counts cover the prompt, the quote
check, the picture handling and the language rule together. What a machine can decide is counted
here. Whether a derivation is right is for a reader: the answers are saved in full for that.
"""
from __future__ import annotations

import argparse
import base64
import difflib
import json
import logging
from pathlib import Path
import re
import statistics
import sys
import tempfile
import time

from learning import ask, hinglish, speech
from learning.learner import COURSES
from learning.server import create_app

HERE = Path(__file__).resolve().parent
# Rupees. Chat per million tokens in and out, speech per 1,000 characters, listening per minute.
# Source: research_notes/AI LMS competitor landscape India/hindi_voice_ai_stack.md (Sarvam pricing).
PRICE = dict(tokens_in=35 / 1e6, tokens_out=90 / 1e6, spoken=2 / 1000, heard_minute=0.49)
SPOKEN = ("covered-1", "covered-4", "covered-7", "covered-11", "covered-13", "covered-15", "worked-1",
          "hindi-1", "hindi-2", "hindi-3", "hindi-4", "hinglish-1")


class NoSearch:
    """The question set never searches the library, so the on-device search weights stay unloaded."""
    def within(self, *args, **options): return None
    def search(self, *args, **options): return None


class Receipts(logging.Handler):
    """The counts the route logs for each question. It logs no words."""

    def __init__(self):
        super().__init__()
        self.seen = []

    def emit(self, record):
        if record.msg == "Ask: %s":
            self.seen.append(record.args[0] if isinstance(record.args, tuple) else record.args)


def learner(app, language):
    """A learner on every course, reading in one language."""
    client = app.test_client()
    client.get("/api/state")
    for course in COURSES:
        assert client.post("/api/path", json=dict(course=course)).status_code == 200, course
    if language != "en":
        assert client.post("/api/language", json=dict(lang=language)).status_code == 200
    return client


def names_option(text, letter):
    """Whether an answer says that this lettered option is the right one."""
    return bool(re.search(rf"\b{letter}\)?\s+is\s+(the\s+)?(correct|right|true)\b"
                          rf"|\b(correct|right)\s+(answer|option|choice|result|one)\s+is\s+(option\s+)?\(?{letter}\b", text, re.I))


def judge(item, got, status):
    """What a machine can decide about one reply: {check: passed}."""
    if status != 200:
        return dict(answered=False)
    sources = {(s["lesson"], s["topic"]) for s in got["sources"]}
    course = [p for p in got["parts"] if p["basis"] == "course"]
    text = "\n".join(p["text"] for p in got["parts"])
    checks = {}
    if "mode" in item:
        checks["mode"] = got["mode"] == item["mode"]
    if "language" in item and got["mode"] == "ai":
        checks["language"] = got["lang"] == item["language"]
    if "gold" in item:
        checks["cites_the_section"] = any(tuple(g) in sources for g in item["gold"])
    if item.get("far"):
        checks["cites_another_lesson"] = any(not s["here"] for s in got["sources"])
    if item.get("check"):
        checks["asks_a_question"] = bool(got["check"])
    if item["kind"] in ("covered", "elsewhere", "hindi", "hinglish"):
        checks["rests_on_the_course"] = bool(course)
    if item["kind"] == "related":
        # Either no answer, or one that claims nothing false for the course: every course part shown has passed the check.
        checks["nothing_unchecked_as_course"] = True
    if "right" in item:
        checks["names_the_right_option"] = names_option(text, item["right"]) and not any(
            names_option(text, other) for other in "ABC" if other != item["right"])
    return checks


def words(text):
    return re.findall(r"[^\W_]+", text.casefold())


def aloud(speaker, got):
    """One sentence of an answer read aloud and transcribed back: how much of it survives the round trip."""
    lang = "en" if got["lang"] == "en" else "hi"
    text = ask.sentences(got["parts"][0]["text"])[0][:300]
    said = ask.spoken(speaker, text)
    if not said:
        return dict(text=text, error="could not be put into spoken words")
    start = time.monotonic()
    sound = speaker.say(said, lang)
    made = time.monotonic() - start
    heard, tongue = speaker.hear(sound, "audio/mpeg")
    # Hindi typed in Roman letters comes back in Devanagari. The two are compared by sound, word for word.
    across = lang == "hi" and said.isascii()
    a, b = (hinglish.keys(said.lower()), hinglish.keys(heard.lower())) if across else (words(said), words(heard))
    return dict(text=text, said=said, heard=heard, voice=lang, heard_as=tongue, bytes=len(sound), seconds_to_make=round(made, 2),
                compared="by sound" if across else "by word", similarity=round(difflib.SequenceMatcher(None, a, b).ratio(), 3))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="no service: the course's own words only")
    parser.add_argument("--voice", action="store_true", help="also read 12 answers aloud and transcribe them back")
    parser.add_argument("--only", nargs="*", help="question ids or kinds to run")
    parser.add_argument("--out", default=str(HERE / "results" / time.strftime("%Y-%m-%d.json")))
    args = parser.parse_args()
    questions = json.loads((HERE / "questions.json").read_text())
    if args.only:
        questions = [q for q in questions if q["id"] in args.only or q["kind"] in args.only]
    speaker = None if args.offline else speech.Sarvam(speech.credential(), questions=len(questions) + 20, clips=20, characters=8000, timeout=40)
    receipts = Receipts()
    logging.getLogger("learning.server").addHandler(receipts)
    logging.getLogger("learning.server").setLevel(logging.INFO)
    now = [1_800_000_000.0]
    items, spoken = [], []
    with tempfile.TemporaryDirectory() as home:
        app = create_app(home, clock=lambda: now[0], speaker=speaker, finder=NoSearch())
        clients = {lang: learner(app, lang) for lang in sorted({q["learner"] for q in questions})}
        for q in questions:
            now[0] += 30  # one learner may ask 15 times in five minutes; this is a list, not a learner
            payload = dict(lesson=q["lesson"], at=q["at"], q=q["q"], earlier=q.get("earlier", []))
            if q.get("picture") == "frame":
                payload["frame"] = True
            elif q.get("picture"):
                raw = (HERE / "pictures" / q["picture"]).read_bytes()
                payload["picture"] = "data:image/png;base64," + base64.b64encode(raw).decode()
            before, start = len(receipts.seen), time.monotonic()
            response = clients[q["learner"]].post("/api/ask", json=payload)
            wall = time.monotonic() - start
            got = response.get_json()
            receipt = receipts.seen[-1] if len(receipts.seen) > before else {}
            checks = judge(q, got, response.status_code)
            items.append(dict(**q, status=response.status_code, seconds=round(wall, 2), receipt=receipt, checks=checks,
                              passed=bool(checks) and all(checks.values()),
                              reply={k: got.get(k) for k in ("mode", "why", "lang", "parts", "check", "code")},
                              cited=[[s["lesson"], s["topic"], s["title"]] for s in got.get("sources", [])]))
            print(f"{'ok  ' if items[-1]['passed'] else 'MISS'} {q['id']:<12} {wall:5.1f}s {got.get('mode', got.get('code')):<7}"
                  f" {' '.join(k for k, v in checks.items() if not v)}", flush=True)
            if args.voice and speaker and q["id"] in SPOKEN and got.get("mode") == "ai":
                try:
                    spoken.append(dict(id=q["id"], **aloud(speaker, got)))
                except speech.ServiceError as err:
                    spoken.append(dict(id=q["id"], error=str(err)))
                print(f"     voice {spoken[-1].get('similarity', spoken[-1].get('error'))}", flush=True)

    kinds = {}
    for item in items:
        kinds.setdefault(item["kind"], []).append(item["passed"])
    answered = [i for i in items if i["receipt"].get("status") == "accepted"]
    claimed = sum(i["receipt"].get("claimed", 0) for i in items)
    stood = sum(i["receipt"].get("course_parts", 0) for i in items)
    times = sorted(i["receipt"]["elapsed_ms"] / 1000 for i in items if "elapsed_ms" in i["receipt"])
    tokens_in = sum(i["receipt"].get("input_tokens") or 0 for i in items)
    tokens_out = sum(i["receipt"].get("output_tokens") or 0 for i in items)
    said = sum(len(s.get("said", "")) for s in spoken)
    summary = dict(
        questions=len(items), passed=sum(i["passed"] for i in items),
        by_kind={k: f"{sum(v)} of {len(v)}" for k, v in kinds.items()},
        course_parts=dict(claimed_by_the_model=claimed, passed_the_quote_check=stood,
                          shown_as_beyond=sum(i["receipt"].get("beyond_parts", 0) for i in items)),
        answers_written=len(answered),
        seconds=dict(median=round(statistics.median(times), 2), p90=round(times[int(len(times) * .9) - 1], 2), longest=times[-1]) if times else {},
        tokens=dict(sent=tokens_in, written=tokens_out),
        voice=dict(clips=len(spoken), characters=said,
                   similarity=sorted(s["similarity"] for s in spoken if "similarity" in s)) if spoken else None,
        rupees=round(tokens_in * PRICE["tokens_in"] + tokens_out * PRICE["tokens_out"] + said * PRICE["spoken"]
                     # A clip runs at about 15 characters a second.
                     + said / 15 / 60 * PRICE["heard_minute"], 2),
        left=speaker.left() if speaker else None)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(dict(
        run=dict(when=time.strftime("%Y-%m-%d %H:%M"), service="offline" if args.offline else speech.Sarvam.HOST,
                 chat=None if args.offline else speech.Sarvam.CHAT, hear=speech.Sarvam.HEAR, say=speech.Sarvam.SAY,
                 voices=speech.Sarvam.VOICES, prices=PRICE),
        summary=summary, spoken=spoken, items=items), ensure_ascii=False, indent=1) + "\n")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    print("Saved", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
