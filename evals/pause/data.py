"""Keep the caption cache private and concept references separate from encoder input."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import random
import re

from evals.lecture import timelines
from learning import segments

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CACHE = ROOT/".local"/"pause"
PROBES = HERE/"probes"
LANGUAGES = ("en","hi","hinglish")
SEED = 18122026


def read(p):
    return json.loads(p.read_bytes())


def digest(p):
    h = sha256()
    with p.open("rb") as f:
        for piece in iter(lambda:f.read(1024*1024),b""):
            h.update(piece)
    return h.hexdigest()


def signature(value):
    return sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,allow_nan=False).encode()).hexdigest()


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)
        f.write("\n")


def records():
    old = {v["video_id"] for v in timelines.lessons().values()}
    for kind in ("gp","tb"):
        old.update(v["video_id"] for v in read(CACHE.parent/"moments"/kind/"manifest.json"))
    if len(old)!=42:
        raise ValueError("Cannot establish independence")
    result = {}
    for name in ("gp","tb"):
        folder = CACHE/name
        raw = sorted(read(folder/"manifest.json"),key=lambda v:v["id"])
        if [v["id"] for v in raw] != [f"{name}-b{i}" for i in range(1,7)]:
            raise ValueError("Recording list changed")
        for v in raw:
            lid = v["id"]
            if v.keys()!={"id","video_id","duration","captions"} or v["captions"]!=f"{lid}.json":
                raise ValueError("Bad manifest entry")
            if v["video_id"] in old or not re.fullmatch(r"[\w-]{11}",v["video_id"],re.ASCII):
                raise ValueError("Duplicate or invalid public source")
            old.add(v["video_id"])
            cues = read(folder/v["captions"])
            if (any(c.keys()!={"text","start","end"} for c in cues)
                    or any(a["start"]>b["start"] for a,b in zip(cues,cues[1:]))):
                raise ValueError("Check cue order")
            segments.windows(lid,v["duration"],cues)
            horizon = max(c["end"] for c in cues)
            if cues[0]["start"]>90 or v["duration"]-horizon>120 or horizon<300:
                raise ValueError("Check transcript coverage in "+lid)
            result[lid] = dict(**v,cues=cues,horizon=horizon)
    return result


def roster(videos):
    return {lid:dict(video_id=v["video_id"],duration=v["duration"],horizon=v["horizon"],
                     count=len(v["cues"]),fingerprint=signature(v["cues"]))
            for lid,v in videos.items()}


def corpus(videos):
    # Match ordinary VTT ingestion, whose last cue end is the available horizon.
    return [s for lid,v in videos.items() for s in segments.windows(lid,v["horizon"],v["cues"])]


def expected(group):
    return {f"{name}-b{i}" for name in ("gp","tb") for i in (2*group-1,2*group)}


def validate(rows, group, videos):
    counts = Counter()
    points = defaultdict(set)
    for row in rows:
        key = row["id"]
        if (row.keys()!={"id","lesson","language","q","first","cue","why"}
            or not re.fullmatch(f"p{group}-[0-9]{{3}}",key)):
            raise ValueError("Bad request structure")
        lid,language = row["lesson"],row["language"]
        if (lid not in expected(group) or language not in LANGUAGES
            or not 2<=len(row["q"].strip())<=500 or not row["why"].strip()
            or bool(re.search("[\u0900-\u097f]",row["q"]))!=(language=="hi")):
            raise ValueError("Check metadata "+key)
        first,cue = row["first"],row["cue"]
        counts[lid,language,cue is None]+=1
        if cue is None:
            if first is not None:
                raise ValueError("Bad absent reference "+key)
            continue
        cues = videos[lid]["cues"]
        if not (type(first) is type(cue) is int and 0<=first<=cue<len(cues)):
            raise ValueError("Bad cue "+key)
        answer,begin = cues[cue],cues[first]
        if begin["start"]<120 or answer["end"]-answer["start"]>24:
            raise ValueError("Insufficient history or imprecise cue "+key)
        points[lid].add(cue)
    planned = {(lid,lang,neg):2 if neg else 4 for lid in expected(group)
               for lang in LANGUAGES for neg in (False,True)}
    if counts!=planned or any(len(points[lid])!=12 for lid in expected(group)):
        raise ValueError("Unbalanced or duplicate targets")


def read_set(split,videos):
    if split not in ("dev","test"):
        raise ValueError("Bad split")
    rows = []
    for group in range(1,2 if split=="dev" else 4):
        cases = read(PROBES/f"p{group}.json")
        validate(cases, group, videos)
        rows.extend(cases)
    keys = {" ".join(r["q"].casefold().split()).strip("?.!।") for r in rows}
    if len(rows)!=len(keys) or len({r["id"] for r in rows})!=len(rows):
        raise ValueError("Duplicate request")
    return rows if split=="dev" else rows[72:]


def trials(rows,videos):
    """Only lesson, pause, query reach the scorer. Never pass a cue index or trial label."""
    known = defaultdict(list)
    for row in rows:
        if row["cue"] is not None:
            known[row["lesson"],row["language"]].append(row)
    rng = random.Random(SEED)
    delays = {}
    for key in sorted(known):
        choices = [60,120,180,240]
        rng.shuffle(choices)
        for r,d in zip(sorted(known[key],key=lambda a:a["cue"]),choices,strict=True):
            delays[r["id"]] = d
    for i,r in enumerate(rows):
        lid = r["lesson"]
        end = videos[lid]["horizon"]
        base = dict(request=i,id=r["id"],lesson=lid,language=r["language"])
        if r["cue"] is None:
            yield dict(**base,case="absent",at=end,target=None)
        else:
            cues = videos[lid]["cues"]
            want = cues[r["cue"]]
            yield dict(**base,case="before",at=cues[r["first"]]["start"]-1,target=None)
            after = min(end,want["end"]+delays[r["id"]])
            yield dict(**base,case="after",at=after,target=[want["start"],want["end"]])


def diagnostics(rows,videos):
    def grams(text):
        words = text.casefold().split()
        return set(zip(*(words[i:] for i in range(5))))
    speech = {lid:grams(" ".join(c["text"] for c in v["cues"])) for lid,v in videos.items()}
    return dict(n=len(rows),shared_five=sum(bool(grams(r["q"])&speech[r["lesson"]]) for r in rows),
                length_issues=sum(not 5<=len(r["q"].split())<=22 for r in rows))


if __name__=="__main__":
    entries = records()
    windows = corpus(entries)
    print(len(entries),sum(len(v["cues"]) for v in entries.values()),len(windows),
          signature(list(map(asdict,windows))))
