"""Check proposed editorial changes against the study-bank contract. Read-only; no network.

Usage: python3 -I evals/editorial/validate.py
Exits 1 if any proposed entry breaks a hard rule. Unchanged entries that break a
limit are reported as warnings, so the parent can see what the merge leaves behind.
"""
import collections
import importlib.util
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # never write caches into learning/

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent

spec = importlib.util.spec_from_file_location("tutor_ro", ROOT / "learning/tutor.py")
tutor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tutor)

catalog = json.loads((ROOT / "content/catalog.json").read_text())
study = json.loads((HERE / "original.json").read_text())
changes = json.loads((HERE / "changes.json").read_text())

chapters = {f"{l['id']}.{i}": ch for c in catalog for l in c["lessons"] for i, ch in enumerate(l["chapters"])}
FIELDS = {"quiz": {"answer", "choices", "explanation", "question", "quote", "topic"},
          "explain": {"quote", "steps", "topic"}}
AMERICAN = re.compile(r"\b(colou?r(ed|s)?|center\w*|traveling|labeled|counterclockwise|gray|meters?|neighbor\w*)\b", re.I)
AMERICAN_ONLY = {"color", "colored", "colors", "traveling", "labeled", "counterclockwise", "gray", "meter", "meters"}


def words(s):
    return len(s.split())


def problems(key, item):
    out = []
    lesson, idx, kind = key.rsplit(".", 2)
    ch = chapters.get(f"{lesson}.{idx}")
    if ch is None or kind not in FIELDS:
        return [f"unknown key {key}"]
    if set(item) != FIELDS[kind]:
        out.append(f"fields {sorted(item)} != {sorted(FIELDS[kind])}")
        return out
    if item["topic"] != int(idx):
        out.append(f"topic {item['topic']} != chapter {idx}")
    q = item["quote"]
    if not any(q in ch[f] for f in ("text", "visual")):
        out.append("quote is not an exact span of this chapter's text or visual")
    sentence = any(re.search(r"(^|[.!?]\s)" + re.escape(q) + r"$", ch[f]) or
                   re.search(r"(^|[.!?]\s)" + re.escape(q) + r"\s", ch[f]) for f in ("text", "visual"))
    if words(q) < 6 and not (sentence and q.rstrip()[-1:] in ".!?"):
        out.append(f"quote has {words(q)} words and is not a complete sentence")
    seq = item["choices"] if kind == "quiz" else item["steps"]
    if not isinstance(seq, list) or len(seq) != 3:
        out.append("needs exactly 3 choices/steps")
    elif len({x.casefold().strip().rstrip(".") for x in seq}) != 3:
        out.append("choices/steps are not distinct")
    if kind == "quiz":
        if type(item["answer"]) is not int or not 0 <= item["answer"] <= 2:
            out.append("answer must be 0, 1 or 2")
        if words(item["question"]) > 32:
            out.append(f"question {words(item['question'])} words > 32")
        if words(item["explanation"]) > 36:
            out.append(f"explanation {words(item['explanation'])} words > 36")
        for c in seq:
            if words(c) > 16:
                out.append(f"choice {words(c)} words > 16: {c!r}")
    else:
        for i, s in enumerate(seq):
            if words(s) > 15:
                out.append(f"step {i + 1} {words(s)} words > 15")
    output = {**{k: v for k, v in item.items() if k != "topic"}, "supported": True}
    if not tutor.valid(output, kind, {k: ch.get(k, "") for k in ("title", "text", "visual")}):
        out.append("fails learning/tutor.py valid()")
    visible = " ".join([item.get("question", ""), item.get("explanation", ""), *seq])
    found = {m.group(0).lower() for m in AMERICAN.finditer(visible)} & AMERICAN_ONLY
    if found:
        out.append(f"US spelling: {sorted(found)}")
    return out


errors = 0
print(f"study.json: {len(study)} items; changes.json: {len(changes)} proposed replacements")
missing = [k for k in chapters for kind in ("quiz", "explain") if f"{k}.{kind}" not in study]
print(f"chapters: {len(chapters)}; study keys missing: {missing or 'none'}")

print("\n== Proposed changes ==")
for key in sorted(changes):
    if key not in study:
        print(f"ERROR {key}: not a key in content/study.json"); errors += 1; continue
    p = problems(key, changes[key])
    if p:
        errors += 1
        print(f"ERROR {key}: " + "; ".join(p))
    if changes[key] == study[key]:
        errors += 1
        print(f"ERROR {key}: identical to current entry")
print("all proposed entries pass" if not errors else f"{errors} proposed entries fail")

print("\n== Current entries left unchanged ==")
kept_issues = 0
for key in sorted(study):
    if key in changes:
        continue
    p = problems(key, study[key])
    if p:
        kept_issues += 1
        print(f"WARN {key}: " + "; ".join(p))
print(f"{kept_issues} unchanged entries with warnings")

print("\n== Before vs after ==")
merged = {**study, **changes}
for name, bank in (("original", study), ("merged", merged)):
    bad = sum(1 for k, v in bank.items() if problems(k, v))
    dist = collections.Counter(v["answer"] for v in bank.values() if "answer" in v)
    print(f"{name}: {bad} entries break a limit; answer positions 0/1/2 = "
          f"{dist[0]}/{dist[1]}/{dist[2]}")
by_kind = collections.Counter(k.rsplit(".", 1)[1] for k in changes)
print(f"replacements by kind: quiz {by_kind['quiz']}, explain {by_kind['explain']}")
shipped = json.loads((ROOT / "content/study.json").read_text())
last_edits = json.loads((HERE / "final-edits.json").read_text())
if shipped != merged | last_edits:
    print("Shipped items differ from the documented edits")
    errors += 1
for key,item in shipped.items():
    for issue in problems(key,item):
        print("ERROR", key, issue)
        errors += 1
print(f"Shipped {len(shipped)} items. Revised {sum(item != study[k] for k,item in shipped.items())}. Errors {errors}.")
rechecks = json.loads((ROOT / "content/recheck.json").read_text())
draft = json.loads((HERE / "recheck-draft.json").read_text())
if set(rechecks) != {f"{k}.quiz" for k in chapters}:
    print("Incomplete second question set")
    errors += 1
for key, item in rechecks.items():
    for issue in problems(key, item):
        print("ERROR", key, issue)
        errors += 1
    if item["question"] == shipped[key]["question"]:
        print("ERROR", key, "repeated question")
        errors += 1
print(f"Follow-ups {len(rechecks)}. Revised {sum(v != draft[k] for k,v in rechecks.items())}. Errors {errors}.")
sys.exit(1 if errors else 0)

