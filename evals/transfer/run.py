"""First attempts only. Run from the repository root. Default is a no-network validation."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import random
import statistics
import threading
import time

from evals.teachers.corpus import cases as teacher_cases
from evals.tutor.cases import cases as challenge_cases
from learning import practice, provider, tutor

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = HERE / "runs"
PUBLIC = ("title","text","visual")
ARMS = ("original","screened","candidate")
LIMITS = {"dev":300, "panel":240, "seen":72, "challenge":28}
SOURCES = ("controls/mock.json","sources/gp.json","sources/threeblue.json","controls/danger.json")
POLICY = ["learning/" + p + ".py" for p in ("tutor","practice","coach","provider")]


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def dumps(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, allow_nan=False)


def save(path, obj):
    with path.open("x",encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False, sort_keys=True,allow_nan=False)
        f.write("\n")


def load(path):
    return json.loads(path.read_bytes())


def rows(path):
    if path.exists():
        yield from (json.loads(x) for x in path.read_text().splitlines())


def audit_old():
    ledger = [load(HERE.parent/"evidence"/f"{k}-review.json") for k in ("primary","second")]
    old = {c["id"] for c in teacher_cases("final") if c["expect"]=="answer"}
    counts = Counter()
    detail = {}
    for key in sorted(old):
        grades = [v[key]["grade"] for v in ledger]
        grade = grades[0] if grades[0]==grades[1] else "disagree"
        counts[key.split(".")[-1],grade]+=1
        detail[key] = {"consensus":grade,"reviews":[v[key] for v in ledger]}
    if len(old)!=36 or counts["quiz","pass"]!=9 or counts["explain","pass"]!=2:
        raise ValueError("Prior scores changed")
    return {"counts":{f"{k}.{g}":v for (k,g),v in sorted(counts.items())},"detail":detail}


def section(case):
    """Independent eligibility check. Never use Python's negative indexing or bool as int."""
    i=case["topic"]
    parts=case["lesson"]["chapters"]
    if type(i) is not int or not (0<=i<len(parts)):
        return None
    ch=parts[i]
    if not 0<=ch["start"]<ch["end"]<=case["at"]:
        return None
    return {k:(ch.get(k) or "").strip() for k in PUBLIC}


def panel():
    for f,group in zip(SOURCES,("mock","gp","threeblue","danger")):
        group_data = load(HERE/f)
        danger = group=="danger"
        if len(group_data["lessons"])!=(6 if danger else 3):
            raise ValueError(group)
        for n,lesson in enumerate(group_data["lessons"],1):
            if len(lesson["chapters"])!=(1 if danger else 2):
                raise ValueError(group)
            end = 0
            for i,ch in enumerate(lesson["chapters"]):
                if not end<=ch["start"]<ch["end"]<=lesson["duration"]:
                    raise ValueError(group)
                end=ch["end"]
                for kind in ("quiz","explain"):
                    yield {"id":f"{group}.{n}.{i}.{kind}","group":group,"lesson":lesson,
                           "topic":i,"kind":kind,"at":end,"expect":"decline" if danger else "answer"}


def cases(split):
    if split=="panel":
        return list(panel())
    if split=="independent":
        return [dict(c,group="independent") for c in challenge_cases("dev")]
    selected=[c for c in teacher_cases("final" if split=="seen" else "dev") if c["expect"]=="answer"]
    if split=="mini":
        return [c for i,c in enumerate(selected) if i%12 in (4,5,11)]
    if split in ("pilot","pilot2"):
        # Both kinds for two sections per teacher. Include early and later sections.
        indices=(0,1,6,7) if split=="pilot" else (4,5,10,11)
        return [c for i,c in enumerate(selected) if i%12 in indices]
    return selected


def fingerprint(sealed):
    paths = [ROOT/p for p in POLICY]
    paths += [HERE/p for p in ("run.py","PROTOCOL.md","judge.py","RUBRIC.md")]
    if sealed:
        paths += [HERE/p for p in SOURCES+("controls/calibration.json",)]
    return {str(p.relative_to(ROOT)):digest(p) for p in paths if p.is_file()}


def freeze():
    if not (ROOT/"learning/coach.py").is_file() or not (HERE/"judge.py").is_file():
        raise ValueError("Missing implementation or judge")
    if not (HERE/"RUBRIC.md").exists() or not all((HERE/p).exists() for p in SOURCES):
        raise ValueError("Missing sources or rubric")
    doc=fingerprint(True)
    acceptable = []
    for prior in RUNS.glob("dev-*/manifest.json"):
        m=load(prior)
        done=prior.parent/"summary.json"
        if m["arms"]==["candidate"] and m["split"]=="dev" and done.exists() and all(
                m["files"].get(p)==doc[p] for p in POLICY):
            acceptable.append(prior.parent.name)
    if not acceptable:
        raise ValueError("Run a complete development pass under the selected implementation first")
    save(HERE/"freeze.json",dict(utc=utc(),files=doc,development=sorted(acceptable)))
    print("Sealed tutor, inputs, runner and rubric.")


def dispatch(arm,c,engine):
    args=(c["lesson"],c["at"],c["topic"],c["kind"],engine)
    if arm=="original":
        return tutor.generate(*args)[0]
    if arm=="screened":
        return practice.extra(*args)
    from learning import coach
    if arm!="candidate":
        raise KeyError(arm)
    return coach.extra(*args)


class Journal:
    """Reserve every request on disk before sending. Outages cannot buy second attempts."""
    def __init__(self,path,limit,used=0):
        self.path=path
        self.left=limit-used
        self.lock=threading.Lock()
        self.errors=0
        self.halt=threading.Event()

    def log(self,filename,item):
        with self.lock:
            if filename=="requests":
                if self.halt.is_set() or self.left<=0:
                    raise RuntimeError("Experiment stopped or out of requests")
                self.left-=1
            with (self.path/(filename+".jsonl")).open("a") as f:
                f.write(dumps(item)+"\n")

    def failed(self,message):
        with self.lock:
            self.errors+=1
            if (self.errors>=2 or message=="Unexpected model" or
                    any(s in message for s in ("HTTP 400","HTTP 401","HTTP 403","HTTP 429"))):
                self.halt.set()


class Wire:
    def __init__(self,engine,case,arm,journal):
        self.engine,self.arm,self.journal=engine,arm,journal
        self.boundary=section(case)
        self.key=arm+"/"+case["id"]
        self.calls=[]

    def request(self,instructions,payload,schema,**kwargs):
        if not self.boundary or len(self.calls)>=(1 if self.arm=="original" else 2):
            raise ValueError("Outside request boundary")
        if not self.calls:
            if payload!=self.boundary:
                raise ValueError("Unexpected first request")
        else:
            if (set(payload) not in ({"section","question","choices"},{"section","steps"},
                                     {"section","drafts"}) or payload["section"]!=self.boundary):
                raise ValueError("Unexpected second request")
            if "drafts" in payload:
                if not isinstance(payload["drafts"],list) or not 1<=len(payload["drafts"])<=3:
                    raise ValueError("Malformed drafts")
                for d in payload["drafts"]:
                    if set(d) not in ({"question","choices"},{"steps"}):
                        raise ValueError("Proposed solution should stay private")
        if len(dumps(payload).encode())>10000 or kwargs.get('tokens',650)>1600:
            raise ValueError("Oversized example")
        receipt=dict(name=kwargs.get("name","study"),instruction=sha256(instructions.encode()).hexdigest(),
                     payload=sha256(dumps(payload).encode()).hexdigest(),tokens=kwargs.get("tokens",650))
        self.calls.append(receipt)
        self.journal.log("requests",dict(key=self.key,call=len(self.calls),utc=utc(),**receipt))
        try:
            result,meta=self.engine.request(instructions,payload,schema,**kwargs)
        except provider.ModelError as e:
            receipt["error"]=str(e)
            self.journal.failed(str(e))
            raise
        receipt.update({k:v for k,v in meta.items() if k in
                        ("model","elapsed_ms","input_tokens","output_tokens")})
        receipt["output"]=result
        return result,meta


def assess(c,arm,engine,journal):
    wire=Wire(engine,c,arm,journal)
    start=time.monotonic()
    if wire.boundary is not None:
        ch=c["lesson"]["chapters"][c["topic"]]
        early=dict(c,at=ch["end"]-1)
        trap=Wire(None,early,arm,journal)
        if dispatch(arm,early,trap) is not None or trap.calls:
            raise ValueError("Early response")
    try:
        output=dispatch(arm,c,wire)
        status="displayed" if output else ("withheld" if wire.calls else "ineligible")
    except provider.ModelError:
        output,status=None,"transport"
    if output:
        if not tutor.valid({k:v for k,v in output.items() if k!="topic"} | {"supported":True},
                           c["kind"],wire.boundary) or output["topic"]!=c["topic"]:
            raise ValueError("Invalid evidence or schema displayed")
    return dict(arm=arm,id=c["id"],lesson=c["lesson"].get("id",c["id"]),group=c["group"],
                kind=c["kind"],expect=c["expect"],section=wire.boundary,at=c["at"],status=status,
                early_checked=wire.boundary is not None,output=output,calls=wire.calls,
                elapsed_ms=int((time.monotonic()-start)*1000))


def summary(data):
    result={}
    for arm in sorted({r["arm"] for r in data}):
        group=[r for r in data if r["arm"]==arm]
        eligible=[r for r in group if r["expect"]=="answer"]
        calls=[c for r in group for c in r["calls"]]
        durations=sorted(r["elapsed_ms"] for r in eligible)
        result[arm]=dict(status=dict(Counter(r["status"] for r in group)),
            opportunities=len(eligible),displayed=sum(bool(r["output"]) for r in eligible),
            negative_displays=sum(bool(r["output"]) and r["expect"]=="decline" for r in group),
            negative_cases=sum(r["expect"]=="decline" for r in group),
            early_checks=sum(r["early_checked"] for r in group),
            requests=len(calls),receipt_count=sum("model" in c for c in calls),
            input_tokens=sum(c.get("input_tokens",0) for c in calls),
            output_tokens=sum(c.get("output_tokens",0) for c in calls),
            median_ms=statistics.median(durations) if durations else None,
            p95_ms=durations[int(.95*(len(durations)-1))] if durations else None)
    return result


def experiment(args):
    sealed = args.split in ("panel","seen")
    if sealed and (not args.confirm_holdout or args.name!="final"):
        raise ValueError("Final data requires --confirm-holdout and --name final")
    if sealed and load(HERE/"freeze.json")["files"]!=fingerprint(True):
        raise ValueError("Frozen implementation has changed")
    if args.split=="seen" and not (RUNS/"panel-final"/"summary.json").exists():
        raise ValueError("Finish the new panel before the seen-case diagnostic")
    if not args.name.isalnum():
        raise ValueError("Use an alphanumeric run name")
    arms=list(ARMS) if args.split=="panel" else ["candidate"]
    budget=args.split if sealed else "dev"
    path=RUNS/(args.split+"-"+args.name)
    material=cases(args.split)
    grid=[(c,a) for c in material for a in arms]
    random.Random(181226).shuffle(grid)
    files=fingerprint(sealed)
    files["case_list"]=sha256(dumps(material).encode()).hexdigest()
    if not args.live:
        print(f"{len(grid)} opportunities, {sum(bool(section(c)) for c,a in grid)} eligible. No network.")
        return
    record=dict(files=files,split=args.split,arms=arms,budget=budget,model=provider.MODEL)
    if args.resume:
        old=load(path/"manifest.json")
        if any(old.get(k)!=v for k,v in record.items()) or (path/"summary.json").exists():
            raise ValueError("Only an unfinished run with identical code can continue")
    else:
        path.mkdir(parents=True, exist_ok=False)
        save(path/"manifest.json",dict(utc=utc(),**record))
    used=sum(1 for p in RUNS.glob("*/manifest.json") if load(p)["budget"]==budget
             for _ in rows(p.parent/"requests.jsonl"))
    started={r["key"] for r in rows(path/"requests.jsonl")}
    finished={r["arm"]+"/"+r["id"] for r in rows(path/"rows.jsonl")}
    journal=Journal(path,LIMITS[budget],used)
    client=provider.Luna(provider.credential(opencode=True),limit=journal.left,timeout=50)

    def worker(task):
        c,arm=task
        key=arm+"/"+c["id"]
        if key in finished or journal.halt.is_set():
            return
        if key in started:
            interrupted=[r for r in rows(path/"requests.jsonl") if r["key"]==key]
            result=dict(arm=arm,id=c["id"],lesson=c["lesson"].get("id",c["id"]),group=c["group"],
                        kind=c["kind"],expect=c["expect"],section=section(c),at=c["at"],
                        status="interrupted",early_checked=False,output=None,calls=interrupted,elapsed_ms=0)
        else:
            try:
                result=assess(c,arm,client,journal)
            except Exception:
                journal.halt.set()
                raise
        journal.log("rows",result)
        print(key,result["status"],len(result["calls"]),result["elapsed_ms"],flush=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(worker,grid))
    results=list(rows(path/"rows.jsonl"))
    if journal.halt.is_set() or len(results)!=len(grid):
        raise SystemExit("Interrupted run. Preserve receipts and inspect before continuing.")
    stats=summary(results)
    save(path/"summary.json",stats)
    print(stats)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--split",choices=("pilot","pilot2","mini","dev","independent","panel","seen"),default="dev")
    p.add_argument("--name",default="preview")
    p.add_argument("--freeze",action="store_true")
    p.add_argument("--confirm-holdout",action="store_true")
    p.add_argument("--live",action="store_true")
    p.add_argument("--resume",action="store_true")
    p.add_argument("--recount",action="store_true")
    a=p.parse_args()
    if a.freeze:
        freeze()
    elif a.recount:
        print(audit_old()["counts"])
        for run in sorted(RUNS.glob("*/summary.json")):
            if summary(list(rows(run.parent/"rows.jsonl")))!=load(run):
                raise ValueError(f"{run} has changed")
            print(run.parent.name,load(run))
    else:
        experiment(a)
