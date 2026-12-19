"""After scoring, draw three cases per held-back recording without using any search result."""
from __future__ import annotations

import json
from pathlib import Path
import random
from evals.pause import data

REPORT = Path(__file__).with_name("review.json")
PACKET = data.CACHE / "check.json"


def select():
    videos = data.records()
    rows = data.read_set("test",videos)
    rng = random.Random(data.SEED)
    selected = []
    for lid in sorted({r["lesson"] for r in rows}):
        sub = [r for r in rows if r["lesson"]==lid]
        for count,known in ((2,True),(1,False)):
            cohort = sorted((r for r in sub if (r["cue"] is not None)==known),key=lambda r:r["id"])
            for r in rng.sample(cohort,count):
                cues=videos[lid]["cues"]
                end=cues[r["first"]]["start"]-1 if known else videos[lid]["horizon"]
                selected.append(dict(id=r["id"],q=r["q"],lesson=lid,end=end))
    rng.shuffle(selected)
    return selected,videos


def verify(rows,videos):
    decisions=data.read(REPORT)
    if set(decisions)!={r["id"] for r in rows} or len(rows)!=24:
        raise ValueError("Check audit coverage")
    counts={}
    for r in rows:
        item=decisions[r["id"]]
        if (set(item)!={"answer","evidence","why"} or item["answer"] not in ("present","absent","uncertain")
                or not item["why"].strip() or not isinstance(item["evidence"],list)):
            raise ValueError("Check judgement "+r["id"])
        cues=videos[r["lesson"]]["cues"]
        if (item["answer"]=="present" and not item["evidence"]) or any(
                type(i) is not int or i<0 or i>=len(cues) or cues[i]["end"]>r["end"]
                for i in item["evidence"]):
            raise ValueError("Invalid cue "+r["id"])
        case="absent" if r["end"]==videos[r["lesson"]]["horizon"] else "before"
        count=counts.setdefault(case,{})
        count[item["answer"]]=count.get(item["answer"],0)+1
    return counts


if __name__=="__main__":
    sample,videos=select()
    if not PACKET.exists():
        data.save(PACKET,sample)
    if data.read(PACKET)!=sample:
        raise ValueError("Sampling changed")
    print(len(sample),data.digest(PACKET))
    if not REPORT.exists():
        raise SystemExit("The independent review is missing")
    print(json.dumps(verify(sample,videos)))
