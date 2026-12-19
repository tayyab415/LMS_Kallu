"""Final editorial check on a fixed snapshot. Neither the learner app nor the server grades it."""
from __future__ import annotations

import argparse
from collections import Counter

from .check import HERE, ROOT, LESSONS, judge, load, save, digest, validate

SNAPSHOT=HERE/"assessed-copy.json"
SOURCE=HERE/"edited.json"


def packet():
    items=load(SNAPSHOT)
    validate(items)
    entries=[]
    for key,item in items.items():
        name,part,_=key.split(".")
        entries.append(("copy",key,LESSONS[name]["chapters"][int(part)],item))
    return judge.Study("check",entries,{"copy"},"copy",packets=ROOT/".local/examples",
                       reviews=HERE/"reviews",calibration=HERE.parent/"secondpass/controls/calibration.json")


def assess(study,readers):
    if len(set(readers))!=len(readers) or len(readers)<2:
        raise ValueError("Need distinct readers")
    rows,controls=zip(*(judge.assess_reader(study,r) for r in readers))
    scores={k:[result[arm,k] for result in rows] for arm,k,_,_ in study.entries}
    return dict(sha256=digest(SNAPSHOT),controls=dict(zip(readers,controls)),
                total=len(scores),agreed=sum(all(x["grade"]=="pass" for x in row) for row in scores.values()),
                flagged=sum(any(x["grade"]=="wrong" for x in row) for row in scores.values()),
                per_reader=[dict(Counter(x["grade"] for x in row.values())) for row in rows],votes=scores)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--snapshot",action="store_true")
    p.add_argument("--score",action="store_true")
    p.add_argument("--readers",nargs="+",default=["r1","r2"])
    args=p.parse_args()
    if not __debug__ or not all(r.isalnum() for r in args.readers):
        p.error("Enable assertions and use valid reader ids")
    if args.snapshot:
        with SNAPSHOT.open("xb") as out:
            out.write(SOURCE.read_bytes())
    study=packet()
    for reader in args.readers:
        print(judge.pack(study,reader))
    if args.score:
        s=assess(study,args.readers)
        path=study.reviews/("check-"+"-".join(args.readers)+".json")
        if not path.exists():
            save(path,s)
        assert load(path)==s
        print(s["agreed"],"of",s["total"],"joint passes,",s["flagged"],"flagged",s["per_reader"])
        print({r:(v["binary_correct"],v["severe_detected"],v["qualified"]) for r,v in s["controls"].items()})
        print("Subsequent changes to copy",sorted(k for k,v in load(SNAPSHOT).items() if load(SOURCE).get(k)!=v))
