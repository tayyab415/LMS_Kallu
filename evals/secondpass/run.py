"""Bounded, paired test. First and alternate drafts are generated independently."""
from __future__ import annotations

import argparse
from collections import defaultdict, Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import random
import threading
import time

from evals.transfer.verify import Tape, require
from evals.workshop import run as before
from evals.workshop.run import digest, dumps, load, rows, save, utc, ROOT
from learning import provider
from scripts import author, contrast, comparison

HERE = Path(__file__).resolve().parent
FREEZE = HERE/"freeze.json"
BUDGET = {"dev":24,"revision":24,"panel":192}
ARMS = ("original","reasoning","author","contrast")


def fingerprint(split):
    files = [*before.BASE, Path(before.__file__), Path(contrast.__file__), Path(__file__),
             HERE/"PROTOCOL.md", HERE/"judge.py", Path(before.live.__file__),
             ROOT/"learning/coach.py", ROOT/"evals/workshop/judge.py"]
    if split!="dev":
        files.extend([HERE/"AMENDMENT.md",Path(comparison.__file__)])
    if split=="panel":
        files.extend(HERE/k for k in before.CONTENT)
    hashes = {str(p.relative_to(ROOT)):digest(p) for p in files}
    if split=="dev":
        hashes["evals/secondpass/run.py"]=digest(HERE/"dev/run.py.txt")
    return hashes


def material(split):
    if split!="panel":
        # Four per group, including all three previously incomplete paired requests.
        for key,lesson,t,expected in before.material("panel"):
            if expected=="answer" and key.split(".")[1] in ("1","2"):
                yield key,lesson,t,expected
        return
    used=set()
    for path,group in zip(before.live.SOURCES,("mock","gp","threeblue","danger")):
        negative=group=="danger"
        lessons=load(HERE/path)["lessons"]
        require(len(lessons)==(6 if negative else 3),"Lesson count")
        for j,lesson in enumerate(lessons,1):
            require(lesson["id"] not in used,"Duplicate lesson")
            used.add(lesson["id"])
            require(len(lesson["chapters"])==(1 if negative else 2),"Section count")
            end=0
            for i,ch in enumerate(lesson["chapters"]):
                require(end<=ch["start"]<ch["end"]<=lesson["duration"],"Time order")
                end=ch["end"]
                yield f"{group}.{j}.{i}",lesson,i,"decline" if negative else "answer"


def jobs(split):
    result=[]
    for key, lesson, topic, expected in material(split):
        for arm in (ARMS if split=="panel" else ["contrast"]):
            for kind in (["pair"] if arm in ("author","contrast") else ["quiz","explain"]):
                result.append((f"{arm}/{key}.{kind}",arm,lesson,topic,kind,expected))
    require(len(result)==(144 if split=="panel" else 12),"Task count")
    random.Random(18122026).shuffle(result)
    return result


def evaluate(job, at, client, method):
    _,arm,lesson,t,kind,_=job
    if arm=="contrast":
        return method.prepare(lesson,at,t,client)
    return before.run_method(arm,lesson,t,kind,at,client)


def secure(job,method):
    _,_,lesson,t,_,_=job
    ch=lesson["chapters"][t]
    at=ch["end"]
    require(not any(evaluate(job,at-1,before.Early(),method).values()),"Activity before pause")
    return at,{k:ch.get(k,"").strip() for k in before.live.PUBLIC}


class Journal:
    def __init__(self, job, section, engine, write):
        self.key,self.arm=job[:2]
        self.section,self.engine,self.write=section,engine,write
        self.n=0

    def request(self,instructions,payload,schema,*,name="study",tokens=650):
        self.n+=1
        paired=self.arm in ("author","contrast")
        if self.arm=="reasoning":
            tokens=6000
        cap=9000 if self.arm=="contrast" else 6000
        require(tokens<=cap and len(instructions)<=9500 and len(dumps(payload).encode())<=10000,"Size")
        if self.n==1:
            require(payload==self.section,"Changed evidence")
            require(name==("design" if paired else self.key.rsplit(".",1)[1]),"Wrong stage")
        else:
            require(paired and self.n==2 and name=="edit","Extra request")
            require(set(payload)=={"section","example","quiz"} and payload["section"]==self.section,
                    "Different solver inputs")
            if payload["quiz"] is not None:
                require(set(payload["quiz"])=={"quote","question","choices"} and
                        set(payload["quiz"]["choices"])=={"first","second","third"},"Key leaked")
            if payload["example"] is not None:
                require(set(payload["example"])=={"quote","case"},"Solution leaked")
        effort="low" if self.arm=="original" else "medium" if name=="design" else "high"
        meta=dict(task=self.key,n=self.n,name=name,effort=effort,tokens=tokens,
                  instructions=sha256(instructions.encode()).hexdigest(),
                  payload=sha256(dumps(payload).encode()).hexdigest(),
                  schema=sha256(dumps(schema).encode()).hexdigest())
        self.write("starts",meta)
        try:
            result,usage=self.engine.request(instructions,payload,schema,name=name,tokens=tokens)
        except provider.ModelError as e:
            self.write("receipts",dict(meta,error=str(e)))
            raise
        self.write("receipts",dict(meta,output=result,**{k:usage[k] for k in (
            "input_tokens","output_tokens","elapsed_ms","model")}))
        return result,usage


def perform(job, engine, write, method):
    at,section=secure(job, method)
    error=""
    try:
        output=evaluate(job,at,Journal(job,section,engine,write),method)
        before.verify_result(output,section,job[3])
    except provider.ModelError as exc:
        error=str(exc)
        output=dict.fromkeys(("quiz","explain") if job[4]=="pair" else (job[4],))
    return dict(task=job[0],output=output,error=error)


def select():
    previous={r["id"] for r in rows(before.RUNS/"panel-final/rows.jsonl") if r["arm"]=="author" and not r["output"]}
    counts=[]
    for key in ("dev","revision"):
        entries,_=reconstruct(key)
        shown={r["id"] for r in entries if r["output"]}
        counts.append((len(shown),len(shown & previous)))
    return comparison if counts[1][0]>counts[0][0] and counts[1][1]>=counts[0][1] else contrast


def chosen(split):
    return select() if split=="panel" else comparison if split=="revision" else contrast


def info(split):
    method=chosen(split)
    plan=jobs(split)
    for job in plan:
        secure(job, method)
    return dict(model=provider.MODEL,files=fingerprint(split),
                cases=sha256(dumps(plan).encode()).hexdigest(),split=split)


def reconstruct(split):
    method=chosen(split)
    folder=HERE/split
    require(info(split)==load(folder/"manifest.json"),"Manifest changed")
    if split=="panel":
        require(load(FREEZE)["manifest"]==info(split) and load(FREEZE)["method"]==method.__name__,"Freeze changed")
    done={r["task"]:r for r in rows(folder/"completed.jsonl")}
    require(len(done)==len(list(rows(folder/"completed.jsonl")))==len(jobs(split)),"Missing or duplicate job")
    logs={}
    for label in ("starts","receipts"):
        logs[label]=defaultdict(list)
        for row in rows(folder/(label+".jsonl")):
            logs[label][row["task"]].append({k:v for k,v in row.items() if k!="time"})
        require(logs[label].keys()==done.keys(),"Missing or unknown request")
    entries=[]
    for job in jobs(split):
        key,arm,_,t,_,expected=job
        event=done[key]
        journal=defaultdict(list)
        tape=Tape(logs["receipts"][key])
        result=perform(job,tape,lambda file,item:journal[file].append(item),method)
        require(all(result[k]==event[k] for k in result) and not tape.calls,"Different result at "+key)
        require(all(journal[k]==logs[k][key] for k in logs),"Journal mismatch at "+key)
        at,section=secure(job, method)
        for i,(kind,output) in enumerate(event["output"].items()):
            entries.append(dict(task=key,arm=arm,topic=t,expected=expected,at=at,section=section,
                id=key.split("/")[1].rsplit(".",1)[0]+"."+kind,output=output,
                elapsed_ms=0 if i else event["elapsed_ms"],error=event["error"]))
    receipts=list(rows(folder/"receipts.jsonl"))
    require(len(receipts)<=BUDGET[split],"Request budget exceeded")
    measurements=before.stats(entries,receipts)
    if split=="panel":
        base=[r for r in entries if r["arm"]=="author"]
        second={r["id"]:r for r in entries if r["arm"]=="contrast"}
        need={r["task"] for r in base if not r["output"]}
        # Count one extra pair per incomplete section. Include the negative cases.
        conditional=[]
        for r in base:
            alt=second[r["id"]]
            alternate=alt["elapsed_ms"] if r["task"] in need else 0
            conditional.append(dict(r,arm="combined",task=r["task"].replace("author/","combined/"),
                output=r["output"] or alt["output"],elapsed_ms=r["elapsed_ms"]+alternate,
                error=r["error"] or (alt["error"] if r["task"] in need else "")))
        actual=[dict(r,task="combined/"+r["task"].split("/")[1]) for r in receipts
                if r["task"].startswith("author/") or
                r["task"].startswith("contrast/") and r["task"].replace("contrast/","author/") in need]
        measurements.update(before.stats(conditional,actual))
        entries.extend(conditional)
    return entries,measurements


def verify(split):
    entries,measurements=reconstruct(split)
    require(measurements==load(HERE/split/"stats.json"),"Stats changed")
    print(split,"verified",len(entries),"activity rows",sum(m["requests"] for a,m in measurements.items()
                                                            if a!="combined"),"requests")


def launch(split, resume):
    method=chosen(split)
    manifest=info(split)
    folder=HERE/split
    if split=="panel":
        require(load(FREEZE)["manifest"]==manifest and load(FREEZE)["method"]==method.__name__,"Different freeze")
    else:
        require(not FREEZE.exists(),"Development closed")
    if resume:
        require(load(folder/"manifest.json")==manifest and not (folder/"stats.json").exists(),"Closed or changed")
    else:
        folder.mkdir(exist_ok=False)
        save(folder/"manifest.json",manifest)
    started=list(rows(folder/"starts.jsonl"))
    completed={r["task"] for r in rows(folder/"completed.jsonl")}
    require({r["task"] for r in started}==completed and len(started)==len(list(rows(folder/"receipts.jsonl"))),
            "Unmatched request. Audit it, never repeat.")
    plan=[j for j in jobs(split) if j[0] not in completed]
    left=BUDGET[split]-len(started)
    require(sum(1+(job[4]=="pair") for job in plan)<=left,"Insufficient allowance")
    key=provider.credential(opencode=True)
    low=provider.Luna(key,limit=left,timeout=60)
    high=author.AuthoringClient(key)
    stop=threading.Event()
    lock=threading.Lock()
    failures=0

    def write(label,row):
        nonlocal left
        with lock:
            if label=="starts":
                require(left>0,"Budget exhausted")
                left-=1
            with (folder/(label+".jsonl")).open("a") as stream:
                stream.write(dumps(dict(row,time=utc()))+"\n")

    def worker(job):
        nonlocal failures
        if stop.is_set():
            return
        start=time.monotonic()
        try:
            item=perform(job,low if job[1]=="original" else high,write,method)
        except Exception:
            stop.set()
            raise
        if item["error"]:
            with lock:
                failures+=1
                if failures>=2 or item["error"]!="Incomplete response":
                    stop.set()
        write("completed",dict(item,elapsed_ms=round((time.monotonic()-start)*1000)))
        print(job[0],item["error"] or sum(bool(o) for o in item["output"].values()),flush=True)

    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(worker,plan))
    if len(list(rows(folder/"completed.jsonl")))!=len(jobs(split)):
        raise SystemExit("Stopped. Inspect journal before proceeding.")
    _,measurements=reconstruct(split)
    save(folder/"stats.json",measurements)
    print(measurements)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("command",choices=("verify","freeze","dev","revision","panel"))
    p.add_argument("--live",action="store_true")
    p.add_argument("--confirm-holdout",action="store_true")
    p.add_argument("--resume",action="store_true")
    opts=p.parse_args()
    if not __debug__:
        p.error("Enable assertions")
    if opts.command=="freeze":
        verify("dev")
        verify("revision")
        save(FREEZE,dict(utc=utc(),method=select().__name__,manifest=info("panel")))
        print("Frozen")
    elif opts.command=="verify":
        verify("dev")
        verify("revision")
        verify("panel")
    else:
        if opts.command=="panel":
            require(FREEZE.exists() and opts.confirm_holdout,"Requires sealed comparison")
        if opts.live:
            launch(opts.command,opts.resume)
        else:
            info(opts.command)
            print("Eligibility and input checks passed. No network.")
