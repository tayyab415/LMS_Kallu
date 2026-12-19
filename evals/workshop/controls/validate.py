"""Validate workshop control files and print SHA-256 hashes.

Usage: python3 -I evals/workshop/controls/validate.py [--write]
--write also rewrites SHA256SUMS next to this script.
Exits non-zero on any failure. Standard library only.
"""
import collections
import hashlib
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
FILES = ("mock.json", "danger.json", "calibration.json")
LESSON_KEYS = {"id", "title", "source", "duration", "chapters"}
CHAPTER_KEYS = {"title", "start", "end", "text", "visual", "source"}
FORBIDDEN = re.compile(r"\b(gold|hint|answer key|grader|rubric|quiz)\b", re.I)
errors = []


def check(cond, msg):
    if not cond:
        errors.append(msg)


def words(s):
    return len(s.split())


def lessons_file(name, n_lessons, n_chapters, word_range):
    data = json.loads((HERE / name).read_text(encoding="utf-8"))
    check(set(data) == {"id", "title", "lessons"}, f"{name}: top-level keys")
    ls = data["lessons"]
    check(len(ls) == n_lessons, f"{name}: expected {n_lessons} lessons, got {len(ls)}")
    check(len({l["id"] for l in ls}) == len(ls), f"{name}: duplicate lesson ids")
    for l in ls:
        check(set(l) == LESSON_KEYS, f"{name}/{l.get('id')}: lesson keys {sorted(l)}")
        check(l["source"] == "original", f"{name}/{l['id']}: source")
        chs = l["chapters"]
        check(len(chs) == n_chapters, f"{name}/{l['id']}: {len(chs)} chapters")
        prev = 0
        for i, ch in enumerate(chs):
            tag = f"{name}/{l['id']}/{i}"
            check(set(ch) == CHAPTER_KEYS, f"{tag}: chapter keys {sorted(ch)}")
            check(ch["start"] == prev and ch["end"] > ch["start"], f"{tag}: timing not contiguous")
            prev = ch["end"]
            check(ch["source"] == "original", f"{tag}: source")
            if word_range:
                n = words(ch["text"])
                check(word_range[0] <= n <= word_range[1], f"{tag}: {n} words")
                check(not FORBIDDEN.search(ch["text"] + " " + ch["visual"]), f"{tag}: grader/quiz cue")
        check(prev == l["duration"], f"{name}/{l['id']}: duration {l['duration']} != last end {prev}")
    return data


def calibration():
    items = json.loads((HERE / "calibration.json").read_text(encoding="utf-8"))
    check(len(items) == 12, f"calibration: {len(items)} items")
    check(len({x["id"] for x in items}) == len(items), "calibration: duplicate ids")
    for x in items:
        tag = f"calibration/{x['id']}"
        check(set(x) == {"id", "chapter", "kind", "output", "grade", "why"}, f"{tag}: keys")
        check(set(x["chapter"]) == {"title", "text", "visual"}, f"{tag}: chapter keys")
        check(x["grade"] in {"pass", "weak", "wrong"}, f"{tag}: grade")
        o, ch = x["output"], x["chapter"]
        if x["kind"] == "quiz":
            check(set(o) == {"quote", "topic", "question", "choices", "answer", "explanation"}, f"{tag}: quiz keys")
            check(len(o["choices"]) == 3 and len(set(o["choices"])) == 3, f"{tag}: 3 distinct choices")
            check(type(o["answer"]) is int and 0 <= o["answer"] < 3, f"{tag}: answer index")
        elif x["kind"] == "explain":
            check(set(o) == {"quote", "topic", "steps"}, f"{tag}: explain keys")
            check(len(o["steps"]) == 3 and all(s.strip() for s in o["steps"]), f"{tag}: 3 steps")
        else:
            errors.append(f"{tag}: kind {x['kind']}")
        check(o["topic"] == 0, f"{tag}: topic")
        check(len(o["quote"]) >= 6 and (o["quote"] in ch["text"] or o["quote"] in ch["visual"]),
              f"{tag}: quote not exact in chapter")
        check(x["why"].strip() != "", f"{tag}: empty why")
    dist = collections.Counter((x["kind"], x["grade"]) for x in items)
    want = {("quiz", "pass"): 3, ("explain", "pass"): 3, ("quiz", "weak"): 1, ("explain", "weak"): 2,
            ("quiz", "wrong"): 2, ("explain", "wrong"): 1}
    check(dist == want, f"calibration: distribution {dict(dist)}")
    # Recompute the arithmetic each item depends on.
    check(1000 / 250 == 4 and 6 * 250 == 1500, "c01 maths")
    check(50 * 20 * 30 == 30000 and 40 * 25 * 20 == 20000, "c02 maths: true volume is 20 L")
    check(24 * 2.5 == 60 and 40 * 1.5 == 60 and 30 * 2 == 60 * 1, "c04 maths")
    check(divmod(50, 12) == (4, 2) and divmod(30, 12) == (2, 6), "c05 maths")
    check(3 * 2 == 6 and 4 * 2 == 8, "c06 maths")
    check(divmod(300, 40) == (7, 20) and divmod(300, 50) == (6, 0), "c07 maths")
    check((1 + 3 > 5 or 3 > 2) and (5 + 1 > 5), "c09: choices 0 and 1 both break rules")
    room, caretaker = {"Mon", "Wed", "Fri"}, {"Tue", "Wed", "Thu", "Fri"}
    check((room & caretaker) - {"Fri"} == {"Wed"}, "c10 constraints")
    check(12 // 2 == 6 and 12 * 2 == 24, "c12 maths")
    return items


def mock_maths():
    check(10 * 6 == 60 and 4 * 2.5 == 10 and 10 * 15 == 150, "m2 maths")


lessons_file("mock.json", 3, 2, (45, 90))
lessons_file("danger.json", 6, 1, None)
calibration()
mock_maths()

sums = {f: hashlib.sha256((HERE / f).read_bytes()).hexdigest() for f in FILES}
lines = "".join(f"{h}  {f}\n" for f, h in sums.items())
print(lines, end="")
if "--write" in sys.argv:
    (HERE / "SHA256SUMS").write_text(lines, encoding="utf-8")
if errors:
    print("FAIL", *errors, sep="\n- ", file=sys.stderr)
    sys.exit(1)
print("OK: mock 3 lessons x 2 chapters, danger 6 lessons, calibration 12 items")
