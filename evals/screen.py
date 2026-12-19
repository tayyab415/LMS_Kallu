"""One bounded development check of the optional live practice filter.

Use --live to spend requests, or --recount on the sanitised rows for a
network-free recount. The earlier tutor outcomes and ledgers are immutable.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from datetime import datetime,timezone

from learning import practice, tutor, provider
from learning.learner import LESSONS, ROOT
from learning.server import BANK, RECHECKS


GOOD = ("contours.1.quiz", "baseline.2.quiz", "trend.2.quiz", "winds.1.quiz",
        "aperture.2.explain","trend.2.explain","baseline.1.explain","contours.1.explain")
FRESH = ("rotation.1.quiz","scale.2.explain","mixing.1.quiz",
         "framing.1.explain","clouds.1.quiz","baseline.1.explain")
REVISION = "evals/evidence/screen-revision.md"
FILES = ["learning/practice.py","learning/tutor.py","learning/provider.py","content/catalog.json",
         "content/study.json","content/recheck.json","evals/screen.py","evals/evidence/screen-decision.md",REVISION]


def cases():
    for i,key in enumerate(GOOD):
        lid,topic,kind=key.split(".")
        good=deepcopy((RECHECKS if kind=="quiz" else BANK)[key])
        yield "keep."+key,lid,int(topic),kind,good
        bad=deepcopy(good)
        if i==0:
            bad["answer"]=(good["answer"]+1)%3
        elif i==1:
            bad["choices"][0]="The bar lengths changed while the values stayed fixed."
        elif i==2:
            bad["question"]="A line rises at the end, but its first value is hidden. What is its overall direction?"
        elif i==3:
            # The ambiguous wording observed in the first live UI check.
            lid,topic="phases",0
            bad=deepcopy(BANK["phases.0.quiz"])
            bad.update(question="During an eclipse, which claim should you avoid making about the Moon’s sunlight?",
                       choices=["That the Sun lights none of it.","That the Sun lights exactly half of it.",
                                "That the Sun lights more than half of it."],answer=1)
        elif i==4:
            bad["steps"][1]="The smaller opening sends through more light every second."
        elif i==5:
            bad["steps"]=["The line ends above the start.","It ends higher than where it began.",
                          "The first point is lower than the final one."]
        elif i==6:
            bad["steps"][1]="From 80 to 100 the visible length is 30 units."
        elif i==7:
            bad["steps"][0]="The red helicopter on the hill marks a safe landing spot."
        yield f"reject.{lid}.{topic}.{kind}",lid,int(topic),kind,bad
    for key in FRESH:
        lid,i,kind=key.split(".")
        yield "new."+key,lid,int(i),kind,None


class Logged:
    def __init__(self,engine):
        self.engine=engine
        self.calls=[]

    def request(self,instructions,payload,schema,**kwargs):
        # Allowed fields are public chapter content and the example alone.
        if "section" in payload:
            assert set(payload) in ({"section","steps"},{"section","question","choices"})
        ch=payload.get("section",payload)
        assert set(ch)=={"title","text","visual"}
        result,receipt=self.engine.request(instructions,payload,schema,**kwargs)
        self.calls.append(dict(prompt_sha256=sha256(instructions.encode()).hexdigest(),
                               payload=payload,result=result,
                               **{k:v for k,v in receipt.items() if k!="response_id"}))
        return result,receipt


def run(path,engine):
    path.mkdir(parents=True,exist_ok=False)
    manifest={"utc":datetime.now(timezone.utc).isoformat(),"model":provider.MODEL,"limit":28,
              "sha256":{p:sha256((ROOT/p).read_bytes()).hexdigest() for p in FILES}}
    (path/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")

    def evaluate(row):
        key,lid,topic,kind,original=row
        section=LESSONS[lid]["chapters"][topic]
        ch=tutor.source(LESSONS[lid],section["end"],topic)
        wire=Logged(engine)
        draft=original
        if original is None:
            draft,_=tutor.generate(LESSONS[lid],section["end"],topic,kind,practice._Creator(wire,kind),retry=True)
        accepted=practice.screen(ch,kind,draft,wire) if draft else None
        return dict(id=key,item=draft,accepted=accepted,calls=wire.calls)

    with (path/"rows.jsonl").open("x") as out:
        with ThreadPoolExecutor(max_workers=2) as pool:
            # Submit two at once so an upstream failure cannot leave a long paid queue.
            examples=list(cases())
            for i in range(0,len(examples),2):
                for row in pool.map(evaluate,examples[i:i+2]):
                    out.write(json.dumps(row,ensure_ascii=False)+"\n")
                    out.flush()
                    print(row["id"],bool(row["accepted"]),flush=True)
    return recount(path)


def recount(path):
    manifest=json.loads((path/"manifest.json").read_bytes())
    revised=REVISION in manifest["sha256"]
    assert set(manifest["sha256"])==set(FILES if revised else FILES[:-1])
    for p,digest in manifest["sha256"].items():
        src=ROOT/p
        if not revised and p in ("learning/practice.py","evals/screen.py"):
            src=ROOT/"evals/evidence/screen-v1"/(src.name+".txt")
        assert sha256(src.read_bytes()).hexdigest()==digest,p
    records=list(map(json.loads,(path/"rows.jsonl").read_text().splitlines()))
    assert [r["id"] for r in records]==[r[0] for r in cases()]
    counts={p:sum(bool(r["accepted"]) for r in records if r["id"].startswith(p+".")) for p in ("keep","reject","new")}
    counts["requests"]=sum(len(r["calls"]) for r in records)
    assert counts["requests"]<=manifest["limit"]
    counts["use_filter"]=counts["keep"]>=5 and counts["reject"]==0 and counts["new"]>=2
    if revised:
        kinds={r["id"].split(".")[-1] for r in records if r["id"].startswith("new.") and r["accepted"]}
        counts["use_filter"] &= kinds=={"quiz","explain"}
    print(counts)
    return counts


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path",type=Path)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--recount",action="store_true")
    group.add_argument("--live",action="store_true")
    args=parser.parse_args()
    if args.live:
        engine=provider.Luna(provider.credential(opencode=True),limit=28)
        run(args.path,engine)
    else:
        recount(args.path)
