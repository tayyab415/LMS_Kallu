"""Four additional development controls for reversed explanations. Never run by the learner."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

from .screen import Logged, practice, provider, LESSONS, BANK, ROOT

REVERSED = {
    "mirror.2.explain": (1, "As the incoming angle shrinks, the reflected angle grows."),
    "shutter.1.explain": (2, "At the same speed, halving the exposure doubles the distance the point travels."),
    "bearing.1.explain": (2, "Every direction turns too. North, once at the top, now points left."),
    "rates.1.explain": (2, "Eight of twenty beats six of ten because eight is the bigger count."),
}
FILES = ("evals/screen_replay.py","evals/evidence/screen-interruption.md","evals/screen.py",
         "learning/practice.py","learning/provider.py","learning/tutor.py","content/catalog.json","content/study.json")


def scenarios():
    for key,(index,line) in REVERSED.items():
        lid,topic,_=key.split(".")
        good=BANK[key]
        bad=deepcopy(good)
        bad["steps"][index]=line
        ch=LESSONS[lid]["chapters"][int(topic)]
        yield "keep."+key,ch,good
        yield "reject."+key,ch,bad


def manifest():
    return {k:sha256((ROOT/k).read_bytes()).hexdigest() for k in FILES}


def run(path):
    path.mkdir(parents=True,exist_ok=False)
    engine=provider.Luna(provider.credential(opencode=True),limit=8)
    (path/"manifest.json").write_text(json.dumps(manifest(),indent=2)+"\n")
    with (path/"rows.jsonl").open("x") as out:
        for key,ch,item in scenarios():
            log=Logged(engine)
            accepted=None
            error=None
            try:
                accepted=practice.screen(ch,"explain",item,log)
            except provider.ModelError as exc:
                error=str(exc)
            row=dict(id=key,item=item,accepted=accepted,calls=log.calls,missing=error)
            out.write(json.dumps(row,ensure_ascii=False)+"\n")
            out.flush()
            print(key,error or bool(accepted),flush=True)


def recount(path):
    assert manifest()==json.loads((path/"manifest.json").read_bytes())
    rows=list(map(json.loads,(path/"rows.jsonl").read_text().splitlines()))
    assert [r["id"] for r in rows]==[k for k,_,_ in scenarios()]
    observed=sum(len(r["calls"])==1 and not r.get("missing") for r in rows)
    keep=sum(bool(r["accepted"]) for r in rows if r["id"].startswith("keep."))
    slipped=sum(bool(r["accepted"]) for r in rows if r["id"].startswith("reject."))
    print(f"Returned {observed}/8 verdicts. Kept {keep}/4. Faulty items accepted {slipped}/4.")
    return observed==8 and slipped==0 and keep>=2


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path",type=Path)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--recount",action="store_true")
    group.add_argument("--live",action="store_true")
    args=parser.parse_args()
    if args.live:
        run(args.path)
    if not recount(args.path):
        raise SystemExit("Replay check inconclusive or failed")
