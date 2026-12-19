"""Blind requests. The only field the query encoder receives is q."""
from __future__ import annotations

from collections import Counter
import re
import unicodedata

from .smoke import HERE, read, sha

PATH = HERE / "probes"
LANGS = ("en","hi","hinglish")


def fingerprint():
    return {f"m{i}":sha((PATH/f"m{i}.json").read_bytes()) for i in (1,2,3)}


def normalized(text):
    return " ".join(unicodedata.normalize("NFKC",text).casefold().split()).strip("?!।., ")


def validate(rows, group, records):
    lessons = {f"{teacher}-a{n}" for teacher in ("gp","tb")
               for n in (group*2-1,group*2)}
    expected = Counter({(lid,kind,lang):2 for lid in lessons
                        for kind in ("visual","concept") for lang in LANGS})
    expected.update({(None,"unknown",lang):4 for lang in LANGS})
    seen = Counter()
    times = {lid:set() for lid in lessons}
    for r in rows:
        if r.keys() != {"id","lesson","at","kind","language","q","why","evidence"}:
            raise ValueError("Incorrect probe structure")
        lid,kind,language = r["lesson"],r["kind"],r["language"]
        k = (lid,kind,language)
        if k not in expected or not re.fullmatch(fr"m{group}-[0-9]{{3}}", r["id"]):
            raise ValueError("Unexpected label or group")
        if (not 2<=len(r["q"].strip())<=500 or not r["why"].strip()
                or (language=="hi") != bool(re.search("[\u0900-\u097f]", r["q"]))
                or re.search(r"gp-a\d|tb-a\d|\b\d+:\d\d\b|[?&]v=",r["q"],re.I)):
            raise ValueError("Invalid request "+r["id"])
        seen[k] += 1
        i = r["evidence"]
        if lid is None:
            if r["at"] is not None or i is not None:
                raise ValueError("A negative cannot have a target")
            continue
        v = records[lid]
        if type(i) is not int or i<0 or type(r["at"]) not in (int,float):
            raise ValueError("Invalid source reference")
        if kind=="concept":
            cue = v.cues[i]
            a,b = cue["start"],cue["end"]
        else:
            if i>=len(v.frames):
                raise ValueError("No such preview")
            a,b = i*v.interval, min(v.duration,(i+1)*v.interval)
        canonical = round((a+b)/2,3)
        if abs(r["at"]-canonical)>.001001 or not 0<=r["at"]<v.duration or not 0<=canonical<v.duration:
            raise ValueError("Wrong source timing for "+r["id"])
        # Author roundoff cannot decide which side of a window wins.
        r["at"] = canonical
        times[lid].add(canonical)
    if seen!=expected or min(map(len,times.values()))<6:
        raise ValueError("Unbalanced cases or too few distinct moments")


def load(split, records):
    if split not in ("dev","test"):
        raise ValueError("Bad split")
    rows = []
    for group in range(1,2 if split=="dev" else 4):
        group_rows = read(PATH/f"m{group}.json")
        validate(group_rows,group,records)
        rows.extend(group_rows)
    if (len({r["id"] for r in rows})!=len(rows)
            or len({normalized(r["q"]) for r in rows})!=len(rows)):
        raise ValueError("Duplicate ID or request")
    return rows if split=="dev" else rows[60:]


def hygiene(rows,records):
    # Report overlaps, never silently discard an authored query.
    def grams(s):
        words = normalized(s).split()
        return set(zip(*(words[k:] for k in range(5))))
    speech = set()
    for v in records.values():
        speech.update(grams(" ".join(c["text"] for c in v.cues)))
    return dict(requests=len(rows),words_outside_preference=sum(not 5<=len(r["q"].split())<=22 for r in rows),
                shared_five_words=sum(bool(grams(r["q"]) & speech) for r in rows),
                unique_times=len({(r["lesson"],r["at"]) for r in rows if r["lesson"]}))
