"""Separate, bounded test of authoring in advance. No app imports this module."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import random
import statistics
import threading
import time

from evals.transfer import run as live
from evals.transfer.run import load, digest, save, rows, dumps, utc, ROOT
from learning import practice, provider, tutor
from scripts import author as editorial

HERE=Path(__file__).resolve().parent
RUNS=HERE/"runs"
LIMIT={"dev":110, "panel":240, "seen":36, "course":108}
NAMES=("original","screened","reasoning","author")
BASE=[ROOT/"learning"/(x+".py") for x in ("coach","practice","tutor","provider")]
BASE.extend([ROOT/"scripts/author.py", Path(live.__file__), HERE/"PROTOCOL.md",live.HERE/"RUBRIC.md"])
CONTENT=(*live.SOURCES,"controls/calibration.json")
LOCK=HERE/"freeze.json"


def fingerprint(sealed=False):
    files=BASE+[Path(__file__)]
    if sealed:
        files.extend([HERE/"judge.py",ROOT/"content/catalog.json",*[HERE/k for k in CONTENT]])
    return {str(f.relative_to(ROOT)):digest(f) for f in files}


def material(split):
    if split=="panel":
        for name,group in zip(live.SOURCES,("mock","gp","threeblue","danger")):
            lessons=load(HERE/name)["lessons"]
            negative=group=="danger"
            assert len(lessons)==(6 if negative else 3)
            for i,l in enumerate(lessons,1):
                assert len(l["chapters"])==(1 if negative else 2)
                for t,ch in enumerate(l["chapters"]):
                    assert 0<=ch["start"]<ch["end"]<=l["duration"]
                    yield f"{group}.{i}.{t}",l,t,"decline" if negative else "answer"
    elif split=="course":
        for c in load(ROOT/"content/catalog.json"):
            for l in c["lessons"]:
                for t in range(len(l["chapters"])):
                    yield l["id"]+"."+str(t),l,t,"answer"
    else:
        for c in live.cases(split):
            if c["kind"]=="quiz":
                yield c["id"].rsplit(".",1)[0],c["lesson"],c["topic"],"answer"


def tasks(split):
    work=[]
    for key,l,t,expected in material(split):
        for arm in (NAMES if split=="panel" else ("author",)):
            for kind in (("pair",) if arm=="author" else ("quiz","explain")):
                work.append((f"{arm}/{key}.{kind}",arm,l,t,kind,expected))
    random.Random(122018).shuffle(work)
    if len({x[0] for x in work})!=len(work):
        raise ValueError("duplicate key")
    return work


def run_method(arm,lesson,t,kind,at,transport):
    if arm=="author":
        return editorial.author(lesson,at,t,transport)
    args=(lesson,at,t,kind,transport)
    return {kind:practice.extra(*args) if arm=="screened" else tutor.generate(*args)[0]}


class Early:
    def request(self,*args,**kwargs):
        raise ValueError("Called before eligibility")


def verify_result(output,section,t):
    for k,v in output.items():
        if not v:
            continue
        if (v["topic"]!=t or not tutor.valid({x:y for x,y in v.items() if x!="topic"}|{"supported":True},k,section)):
            raise ValueError("Invalid item reached a reader")


def secure(task):
    key,arm,l,t,kind,_=task
    end=l["chapters"][t]["end"]
    if any(run_method(arm,l,t,kind,end-1,Early()).values()):
        raise ValueError("Premature teaching")
    return end,{k:l["chapters"][t].get(k,"").strip() for k in live.PUBLIC}


class Provider:
    def __init__(self, section, key, write, engine):
        self.section,self.key,self.write,self.engine=section,key,write,engine
        self.n=0
        self.arm=key.split("/")[0]
        self.effort="high" if self.arm in ("reasoning","author") else "low"

    def request(self,instructions,payload,schema,*,name="study",tokens=650):
        if self.arm=="reasoning":
            tokens=6000
        if (self.n==0 and payload!=self.section) or self.n>=(2 if self.arm in ("screened","author") else 1):
            raise ValueError("Unexpected call")
        if self.n:
            if payload["section"]!=self.section:
                raise ValueError("Evidence moved")
            if self.arm=="author":
                if set(payload)!={"section","example","quiz"}:
                    raise ValueError("Unexpected field")
                if payload["quiz"] and set(payload["quiz"])!={"question","choices","quote"}:
                    raise ValueError("Key in solver packet")
            if self.arm=="screened" and set(payload) not in ({"section","question","choices"},{"section","steps"}):
                raise ValueError("Unexpected verifier field")
        if (len(dumps(payload).encode())>10000 or len(instructions)>9500 or tokens>6000):
            raise ValueError("Oversize input")
        self.n+=1
        meta=dict(task=self.key,n=self.n,effort="medium" if name=="design" else self.effort,name=name,tokens=tokens,
                  payload=sha256(dumps(payload).encode()).hexdigest(),
                  instructions=sha256(instructions.encode()).hexdigest(),
                  schema=sha256(dumps(schema).encode()).hexdigest())
        self.write("starts",meta)
        try:
            result,cost=self.engine.request(instructions,payload,schema,tokens=tokens,name=name)
        except provider.ModelError as exc:
            self.write("receipts",dict(meta,error=str(exc)))
            raise
        self.write("receipts",dict(meta,output=result,**{k:cost[k] for k in (
            "elapsed_ms","input_tokens","output_tokens","model")}))
        return result,cost


def stats(results,receipts):
    out={}
    for arm in sorted({r["arm"] for r in results}):
        items=[r for r in results if r["arm"]==arm]
        good=[r for r in items if r["expected"]=="answer"]
        bad=[r for r in items if r["expected"]=="decline"]
        billed=[r for r in receipts if r["task"].startswith(arm+"/")]
        duration=defaultdict(int)
        for r in good:
            duration[r["id"].rsplit(".",1)[0]]+=r["elapsed_ms"]
        times=sorted(duration.values())
        inp=sum(r.get("input_tokens",0) for r in billed)
        text=sum(r.get("output_tokens",0) for r in billed)
        out[arm]=dict(positive=len(good),displayed=sum(bool(r["output"]) for r in good),negative=len(bad),
            unsupported_returns=sum(bool(r["output"]) for r in bad),
            requests=len(billed),missing_usage=sum("model" not in r for r in billed),
            input_tokens=inp,output_tokens=text,estimated_usd=(inp*.10+text*.5)/1e6,
            section_ms_median=statistics.median(times),section_ms_p95=times[int(.95*(len(times)-1))],
            jobs_failed=len({r["task"] for r in items if r.get("error")}))
    return out


def freeze():
    f=fingerprint(True)
    matched=[p.parent.name for p in RUNS.glob("dev-*/manifest.json")
             if (p.parent/"stats.json").exists() and all(f[k]==v for k,v in load(p)["files"].items())]
    if not matched:
        raise ValueError("Complete a matched development pass first")
    save(LOCK,dict(utc=utc(),files=f,matched_development=matched))
    print("Authoring policy, new inputs and controls frozen.")


def launch(a):
    split=a.split
    budget=split if split in LIMIT else "dev"
    sealed=budget!="dev"
    if not a.name.isalnum() or sealed and (a.name!="final" or not a.confirm_holdout):
        raise ValueError("Use an alphanumeric name. Fresh results require final and --confirm-holdout")
    f=fingerprint(sealed)
    if sealed and load(LOCK)["files"]!=f:
        raise ValueError("Frozen files have changed")
    if not sealed and LOCK.exists():
        raise ValueError("Development closed")
    if split in ("seen","course") and not (RUNS/"panel-final/stats.json").exists():
        raise ValueError("Complete primary first")
    jobs=tasks(split)
    for job in jobs:
        secure(job)
    if not a.live:
        print(len(jobs),"tasks, eligibility checked, no network")
        return
    info=dict(files=f,model=provider.MODEL,split=split,budget=budget,
              cases=sha256(dumps(jobs).encode()).hexdigest())
    folder=RUNS/(split+"-"+a.name)
    if a.resume:
        if load(folder/"manifest.json")!=info or (folder/"stats.json").exists():
            raise ValueError("Run complete or inputs changed")
    else:
        folder.mkdir(exist_ok=False,parents=True)
        save(folder/"manifest.json",info)
        (folder/"author.py.txt").write_bytes((ROOT/"scripts/author.py").read_bytes())
    done={x["task"] for x in rows(folder/"completed.jsonl")}
    started={x["task"] for x in rows(folder/"starts.jsonl")}
    used=sum(1 for p in RUNS.glob("*/manifest.json") if load(p)["budget"]==budget
             for _ in rows(p.parent/"starts.jsonl"))
    left=LIMIT[budget]-used
    quota=sum(1+(arm in ("author","screened")) for k,arm,*_ in jobs if k not in done|started)
    if left<quota:
        raise ValueError(f"Remaining budget {left} cannot cover maximum liability {quota}")
    key=provider.credential(opencode=True)
    low=provider.Luna(key,limit=left,timeout=60)
    high=editorial.AuthoringClient(key)
    failures=0
    lock=threading.Lock()
    stop=threading.Event()

    def write(file,row):
        nonlocal left
        with lock:
            if file=="starts":
                if left<=0:
                    raise RuntimeError("Budget exceeded")
                left-=1
            with (folder/(file+".jsonl")).open("a",encoding="utf-8") as stream:
                stream.write(dumps(dict(row,time=utc()))+"\n")

    def worker(job):
        nonlocal failures
        key,arm,l,t,kind,expected=job
        if key in done or stop.is_set():
            return
        at,section=secure(job)
        client=Provider(section,key,write,high if arm in ("author","reasoning") else low)
        error=""
        start=time.monotonic()
        output={"explain":None,"quiz":None} if kind=="pair" else {kind:None}
        if key in started:
            error="interrupted"
        else:
            try:
                output=run_method(arm,l,t,kind,at,client)
                verify_result(output,section,t)
            except provider.ModelError as e:
                error=str(e)
                with lock:
                    failures+=1
                    if failures>=2 or error not in ("Incomplete response","Missing response","Provider or schema error"):
                        stop.set()
            except Exception:
                stop.set()
                raise
        duration=round((time.monotonic()-start)*1000)
        write("completed",dict(task=key,output=output,error=error,elapsed_ms=duration))
        print(key,",".join(k for k,v in output.items() if v) or error or "withheld",duration,flush=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(worker,jobs))
    recorded={x["task"]:x for x in rows(folder/"completed.jsonl")}
    if len(recorded)!=len(jobs):
        raise SystemExit("Stopped. Check receipts before continuing unstarted tasks.")
    outputs=[]
    for job in jobs:
        key,arm,l,t,kind,expected=job
        at,section=secure(job)
        row=recorded[key]
        for i,(k,o) in enumerate(row["output"].items()):
            outputs.append(dict(id=key.split("/")[1].rsplit(".",1)[0]+"."+k,
                  arm=arm,section=section,topic=t,at=at,output=o,expected=expected,task=key,
                  elapsed_ms=row["elapsed_ms"] if not i else 0,error=row["error"]))
    with (folder/"rows.jsonl").open("x") as stream:
        for item in outputs:
            stream.write(dumps(item)+"\n")
    measurements=stats(outputs,list(rows(folder/"receipts.jsonl")))
    save(folder/"stats.json",measurements)
    print(measurements)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--split",choices=("pilot","pilot2","dev","panel","seen","course"),default="pilot")
    p.add_argument("--name",default="smoke")
    for op in ("freeze","live","confirm-holdout","resume"):
        p.add_argument("--"+op,action="store_true")
    args=p.parse_args()
    if not __debug__:
        p.error("Requires enabled Python assertions")
    if args.freeze:
        freeze()
    else:
        launch(args)
