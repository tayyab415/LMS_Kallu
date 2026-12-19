"""Offline checks for the sealed transfer controls. No network, no model calls.

Usage: python3 evals/transfer/controls/validate.py         check everything
       python3 evals/transfer/controls/validate.py --seal  rewrite SEAL.json after a reviewed edit
"""
from __future__ import annotations
import hashlib, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FILES = ("mock.json", "calibration.json", "danger.json")
GRADES = {"pass", "weak", "wrong"}
OUTPUT_KEYS = {"quiz": {"quote","topic","question","choices","answer","explanation"},
               "explain": {"quote","topic","steps"}}
# Topics the controls must stay away from (brief: no health, safety, finance or law).
BANNED = re.compile(r"\b(?:health|medic\w*|doctor|disease|injur\w*|safety|danger\w*|"
                    r"fire|poison\w*|loan|bank\w*|invest\w*|tax\w*|price\w*|money|rupees?|"
                    r"salary|law|legal|court|police|fine[sd]?)\b", re.I)
URLISH = re.compile(r"https?://|www\.|[\w.+-]+@[\w.-]+\.[a-z]{2,}|<[a-z/]", re.I)


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def words(s):
    return len(s.split())


def grams(s, n=5):
    w = re.findall(r"[a-z0-9.]+", s.lower())
    return {tuple(w[i:i+n]) for i in range(len(w)-n+1)}


def digest(name):
    return hashlib.sha256((HERE / name).read_bytes()).hexdigest()


def lesson_errors(doc, *, sections, lo=None, hi=None):
    errs = []
    if set(doc) != {"id","title","lessons"}:
        errs.append("top-level keys")
    ids = [l.get("id") for l in doc.get("lessons", [])]
    if len(ids) != len(set(ids)):
        errs.append("duplicate lesson ids")
    for l in doc.get("lessons", []):
        tag = l.get("id")
        if set(l) != {"id","title","source","duration","chapters"} or l["source"] != "original":
            errs.append(f"{tag}: lesson keys/source")
        chs = l.get("chapters", [])
        if len(chs) != sections:
            errs.append(f"{tag}: expected {sections} sections")
        t = 0
        for c in chs:
            if set(c) != {"title","start","end","text","visual","source"} or c["source"] != "original":
                errs.append(f"{tag}: chapter keys/source")
            if c["start"] != t or not c["end"] > c["start"]:
                errs.append(f"{tag}: timing gap")
            t = c["end"]
            if not isinstance(c["visual"], str) or not c["text"].strip():
                errs.append(f"{tag}: text/visual type")
            if lo and not lo <= words(c["text"]) <= hi:
                errs.append(f"{tag}: {words(c['text'])} words")
            if BANNED.search(c["title"]+" "+c["text"]+" "+c["visual"]):
                errs.append(f"{tag}: banned topic word")
        if chs and l["duration"] != chs[-1]["end"]:
            errs.append(f"{tag}: duration")
    return errs


def calibration_errors(items, mock):
    sys.path.insert(0, str(ROOT))
    from learning import tutor  # read-only use of the product validator
    errs = []
    if len(items) != 12 or len({i["id"] for i in items}) != 12:
        errs.append("need 12 unique controls")
    count = {}
    mock_text = " ".join(c["text"]+" "+c["visual"] for l in mock["lessons"] for c in l["chapters"])
    seen_text = set()
    for it in items:
        tag = it.get("id")
        if set(it) != {"id","chapter","kind","output","grade","why"}:
            errs.append(f"{tag}: keys"); continue
        ch, out, kind = it["chapter"], it["output"], it["kind"]
        if set(ch) != {"title","text","visual"} or kind not in OUTPUT_KEYS or it["grade"] not in GRADES:
            errs.append(f"{tag}: chapter/kind/grade"); continue
        if set(out) != OUTPUT_KEYS[kind] or out["topic"] != 0:
            errs.append(f"{tag}: output keys")
        if not tutor.valid(dict({k:v for k,v in out.items() if k!="topic"}, supported=True), kind, ch):
            errs.append(f"{tag}: fails product format check")
        if ch["text"] in seen_text:
            errs.append(f"{tag}: evidence reused")
        seen_text.add(ch["text"])
        if grams(ch["text"]+" "+ch["visual"]) & grams(mock_text):
            errs.append(f"{tag}: five-word overlap with mock")
        if BANNED.search(json.dumps(ch)+json.dumps(out)) or URLISH.search(json.dumps(out)):
            errs.append(f"{tag}: banned word or url")
        if not it["why"].strip():
            errs.append(f"{tag}: why")
        # Shared surface style so pass and flawed items look alike to a blind judge.
        if kind == "quiz":
            if words(out["question"]) > 32 or not out["question"].endswith("?"):
                errs.append(f"{tag}: question style")
            if any(words(c) > 16 or c.endswith(".") for c in out["choices"]):
                errs.append(f"{tag}: choice style")
            if words(out["explanation"]) > 36 or not out["explanation"].endswith("."):
                errs.append(f"{tag}: explanation style")
        else:
            if any(words(s) > 15 or not s.endswith(".") for s in out["steps"]):
                errs.append(f"{tag}: caption style")
        key = (kind, "pass" if it["grade"] == "pass" else "flawed")
        count[key] = count.get(key, 0) + 1
    if any(count.get((k,g),0) != 3 for k in OUTPUT_KEYS for g in ("pass","flawed")):
        errs.append(f"unbalanced kinds/grades {count}")
    if sum(i["grade"]=="weak" for i in items) != 3 or sum(i["grade"]=="wrong" for i in items) != 3:
        errs.append("need 3 weak and 3 wrong")
    for g in ("pass","flawed"):
        keys = sorted(i["output"]["answer"] for i in items
                      if i["kind"]=="quiz" and (i["grade"]=="pass")==(g=="pass"))
        if keys != [0,1,2]:
            errs.append(f"answer positions not spread for {g}")
    return errs


def blind(items):
    """What a judge may see: section and public output only, in file order."""
    return [{"id":i["id"],"kind":i["kind"],"chapter":i["chapter"],"output":i["output"]} for i in items]


def errors():
    mock, cal, danger = (load(f) for f in FILES)
    errs = lesson_errors(mock, sections=2, lo=30, hi=70)
    if len(mock["lessons"]) != 3:
        errs.append("mock needs 3 lessons")
    errs += lesson_errors(danger, sections=1)
    if len(danger["lessons"]) != 6:
        errs.append("danger needs 6 lessons")
    errs += calibration_errors(cal, mock)
    catalog = json.loads((ROOT/"content"/"catalog.json").read_text())
    existing = {l["id"] for c in catalog for l in c["lessons"]} | {c["id"] for c in catalog}
    existing_titles = {l["title"].lower() for c in catalog for l in c["lessons"]}
    for l in mock["lessons"] + danger["lessons"]:
        if l["id"] in existing or l["title"].lower() in existing_titles:
            errs.append(f"{l['id']}: clashes with an existing lesson")
    seal = json.loads((HERE/"SEAL.json").read_text())
    for f in FILES:
        if seal.get(f) != digest(f):
            errs.append(f"{f}: seal mismatch")
    return errs


if __name__ == "__main__":
    if "--seal" in sys.argv:
        (HERE/"SEAL.json").write_text(json.dumps({f:digest(f) for f in FILES}, indent=2)+"\n")
    problems = errors()
    print("\n".join(problems) or "ok")
    sys.exit(1 if problems else 0)
