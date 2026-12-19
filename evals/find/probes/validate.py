"""Hygiene checks for the find probes. Internal only.

Usage: python3 -m evals.find.probes.validate   (prints problems, exit 1 if any)
       python3 -m evals.find.probes.validate --seal   (rewrites MANIFEST.json)

Checks structure, split, coverage, scripts and answer leakage. It never runs a
retriever, model or embedding.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CATALOG = ROOT / "content" / "catalog.json"
MANIFEST = HERE / "MANIFEST.json"
KINDS = {"en", "hi", "hinglish", "visual", "unknown"}
KEYS = {"id", "kind", "query", "targets", "why"}
UNKNOWN_COUNT = {"dev": 4, "test": 8}
ID_PREFIX = {"dev": "fd", "test": "ft"}
STOP = {"a", "an", "the", "of", "in", "on", "to", "and", "is", "it", "for", "at", "by"}


def catalog():
    return json.loads(CATALOG.read_text())


def splits(cat=None):
    """dev = first lesson of each course; test = second and third."""
    cat = cat or catalog()
    dev, test = [], []
    for course in cat:
        ids = [l["id"] for l in course["lessons"]]
        dev.append(ids[0])
        test.extend(ids[1:3])
    return {"dev": dev, "test": test}


def chapters(cat=None):
    cat = cat or catalog()
    out = {}
    for course in cat:
        for lesson in course["lessons"]:
            for i, ch in enumerate(lesson["chapters"]):
                out[f"{lesson['id']}.{i}"] = {
                    "lesson": lesson["id"],
                    "lesson_title": lesson["title"],
                    **ch,
                }
    return out


def load(split):
    return json.loads((HERE / f"{split}.json").read_text())


def tokens(text):
    text = unicodedata.normalize("NFKC", text).lower()
    return re.findall(r"[\w']+", text)


def ngrams(toks, n):
    return {tuple(toks[i:i + n]) for i in range(len(toks) - n + 1)}


def devanagari_share(text):
    letters = [c for c in text if c.isalpha() or unicodedata.category(c).startswith("M")]
    if not letters:
        return 0.0
    return sum("ऀ" <= c <= "ॿ" for c in letters) / len(letters)


def has_devanagari(text):
    return any("ऀ" <= c <= "ॿ" for c in text)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(split, probes=None, cat=None):
    cat = cat or catalog()
    probes = probes if probes is not None else load(split)
    chs = chapters(cat)
    lessons = splits(cat)[split]
    own = [f"{l}.{i}" for l in lessons for i in range(3)]
    problems = []
    bad = problems.append

    ids = [p.get("id") for p in probes]
    if len(set(ids)) != len(ids):
        bad("duplicate ids")
    lesson_ids = {c["lesson"] for c in chs.values()}

    seen = {}
    for p in probes:
        pid = p.get("id")
        if set(p) != KEYS:
            bad(f"{pid}: keys {sorted(p)}")
            continue
        if not re.fullmatch(ID_PREFIX[split] + r"\d{3}", pid):
            bad(f"{pid}: id format")
        kind, q, targets = p["kind"], p["query"], p["targets"]
        if kind not in KINDS:
            bad(f"{pid}: kind {kind}")
        if not isinstance(q, str) or not 8 <= len(q) <= 220 or q != q.strip():
            bad(f"{pid}: query length or whitespace")
        if not isinstance(p["why"], str) or len(p["why"]) < 8:
            bad(f"{pid}: why missing")
        if not isinstance(targets, list) or len(set(targets)) != len(targets):
            bad(f"{pid}: targets not a unique list")
            continue
        missing = [t for t in targets if t not in chs]
        for t in missing:
            bad(f"{pid}: unknown target {t}")
        if missing:
            continue
        if kind == "unknown":
            if targets:
                bad(f"{pid}: unknown probe has targets")
            continue
        if not targets:
            bad(f"{pid}: answerable probe without targets")
            continue
        primary = targets[0]
        if primary not in own:
            bad(f"{pid}: primary target {primary} outside the {split} split")
        if len(targets) > 3:
            bad(f"{pid}: more than two alternatives")
        group = "para" if kind in ("hi", "hinglish") else kind
        seen.setdefault(primary, {}).setdefault(group, []).append(p)

        # Scripts.
        if kind == "hi" and devanagari_share(q) < 0.9:
            bad(f"{pid}: hi probe is not Devanagari")
        if kind in ("en", "visual", "hinglish") and has_devanagari(q):
            bad(f"{pid}: {kind} probe contains Devanagari")
        if kind == "hinglish" and any(ord(c) > 127 for c in q if c.isalpha()):
            bad(f"{pid}: hinglish probe uses non-Latin letters")

        # Leakage: answer ids, lesson ids as labels, titles and copied text.
        if re.search(r"\b[a-z]+\.\d\b", q) or re.search(r"\b(?:" + "|".join(lesson_ids) + r")\s*[.#:]\s*\d", q, re.I):
            bad(f"{pid}: query contains a chapter id")
        qt = tokens(q)
        qtext = " " + " ".join(qt) + " "
        for cid, ch in chs.items():
            for title in (ch["title"], ch["lesson_title"]):
                tt = tokens(title)
                if len([w for w in tt if w not in STOP]) >= 2 and " " + " ".join(tt) + " " in qtext:
                    bad(f"{pid}: query repeats the title '{title}'")
        ch = chs[primary]
        source = tokens(" ".join([ch["text"], ch["visual"], ch["title"], ch["lesson_title"]]))
        shared = ngrams(qt, 4) & ngrams(source, 4)
        if shared:
            bad(f"{pid}: copies a 4-word run from its chapter: {sorted(shared)[0]}")

    # Coverage: one en, one Hindi-or-Hinglish and one visual per teaching point.
    for cid in own:
        groups = seen.get(cid, {})
        for g in ("en", "para", "visual"):
            if len(groups.get(g, [])) != 1:
                bad(f"{cid}: expected one {g} probe, found {len(groups.get(g, []))}")
    extra = set(seen) - set(own)
    if extra:
        bad(f"probes for chapters outside the split: {sorted(extra)}")

    # Scripts alternate chapter by chapter in catalogue order.
    for i, cid in enumerate(own):
        para = seen.get(cid, {}).get("para", [])
        want = "hi" if i % 2 == 0 else "hinglish"
        if para and para[0]["kind"] != want:
            bad(f"{cid}: expected {want} paraphrase, found {para[0]['kind']}")

    n_unknown = sum(p.get("kind") == "unknown" for p in probes)
    if n_unknown != UNKNOWN_COUNT[split]:
        bad(f"{n_unknown} unknown probes, expected {UNKNOWN_COUNT[split]}")
    if len(probes) != 9 * len(lessons) + UNKNOWN_COUNT[split]:
        bad(f"{len(probes)} probes, expected {9 * len(lessons) + UNKNOWN_COUNT[split]}")

    # Near duplicates within the split.
    toks = [(p.get("id"), set(tokens(p.get("query", "")))) for p in probes]
    for i in range(len(toks)):
        for j in range(i + 1, len(toks)):
            a, b = toks[i][1], toks[j][1]
            if a and b and len(a & b) / len(a | b) >= 0.7:
                bad(f"{toks[i][0]} and {toks[j][0]} are near duplicates")
    return problems


def check_all():
    cat = catalog()
    problems = []
    for split in ("dev", "test"):
        problems += [f"{split}: {m}" for m in check(split, cat=cat)]
    dq = {p["query"].casefold() for p in load("dev")}
    tq = {p["query"].casefold() for p in load("test")}
    if dq & tq:
        problems.append("dev and test share queries")
    if MANIFEST.exists():
        man = json.loads(MANIFEST.read_text())
        for split in ("dev", "test"):
            if man.get(f"{split}.json") != sha256(HERE / f"{split}.json"):
                problems.append(f"{split}.json does not match MANIFEST.json")
    else:
        problems.append("MANIFEST.json missing")
    return problems


def seal():
    MANIFEST.write_text(json.dumps({f: sha256(HERE / f) for f in ("dev.json", "test.json")}, indent=1) + "\n")


if __name__ == "__main__":
    if "--seal" in sys.argv:
        seal()
    found = check_all()
    for line in found:
        print(line)
    print(f"{len(found)} problems")
    sys.exit(1 if found else 0)
