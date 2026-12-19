"""Lock before scoring. Save the exact ranked evidence intervals for an offline recount."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import gzip
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import platform

import numpy as np

from learning import encoding
from . import controls, e5, intent, methods, metrics, prepare, queries, study

HERE=prepare.HERE
ROOT=prepare.ROOT
RESULTS=HERE/"results"
LOCK=HERE/"freeze.json"
START=HERE/"test-start.json"
FILES=("learning/segments.py","learning/retrieval.py","learning/recordings.py",
       "learning/encoding.py","scripts/recordings.py","scripts/setup_search.py")
INPUTS={"dev":"82a27c868529a79382f014943d95a77f8bc7b3cf8fa8f229df2a53d93327ada6",
        "test":"b6faa1820be9245bc47a144ed7a568dc637f910828bff7d5441e9f94a1b04ff0"}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("x",encoding="utf-8") as f:
        json.dump(obj,f,indent=2,ensure_ascii=False,allow_nan=False,sort_keys=True)
        f.write("\n")


def fingerprint():
    files=[ROOT/p for p in FILES]
    files+=list(HERE.glob("*.py"))+[HERE/f for f in ("PROTOCOL.md","EXTENSION.md","INTENT.md","read_board.swift")]
    files.extend(ROOT/"evals"/folder/f"{author}.json" for folder in queries.SOURCES
                 for author in ("gp","threeblue"))
    probes={k:digest(queries.PROBES/(k+".json")) for k in INPUTS}
    if probes!=INPUTS:
        raise ValueError("Search requests changed")
    return {"code":{str(p.relative_to(ROOT)):digest(p) for p in sorted(files)},
            "requests":probes}


def check_weights():
    weights={name:digest(encoding.PATH/name) for name in encoding.FILES}
    if weights!=read(ROOT/".local/find/manifest.json")["weights"]:
        raise ValueError("Unexpected embedding model")
    e5.install(True)
    return dict(gemma=weights,e5={name:value[1] for name,value in e5.FILES.items()})


def report_path(split):
    return RESULTS/(split+".json")


def raw_path(split):
    return RESULTS/(split+"-rankings.json.gz")


def publish(split,report,rows,timing):
    if report["query_file"]!=INPUTS[split] or split!=report["split"]:
        raise ValueError("Wrong request file")
    raw=json.dumps(rows,sort_keys=True,allow_nan=False,separators=(",",":")).encode()
    RESULTS.mkdir(exist_ok=True)
    with raw_path(split).open("xb") as f:
        f.write(gzip.compress(raw,mtime=0))
    write(report_path(split),dict(results=report,preparation_seconds=timing,
                                   rows_sha256=prepare.digest(raw),evaluated=now()))


def assert_records(rows,split,expected,method):
    if len(rows)!=len(expected):
        raise ValueError("Missing attempts")
    for row,gold in zip(rows,expected,strict=True):
        if (row["id"],row["kind"],row["target"])!=(gold["id"],gold["kind"],gold["target"]):
            raise ValueError("Mismatched judgement")
        top=row["top"]
        if len(top)>3:
            raise ValueError("Extra slots")
        for i,(lesson,at,start,end,score) in enumerate(top):
            if not (0<=start<=at<end and np.isfinite(score)):
                raise ValueError("Invalid evidence interval")
            if i and score>top[i-1][-1]:
                raise ValueError("Rank inversion")
            if method!="reviewed" and any(l==lesson and abs(t-at)<30 for l,t,*_ in top[:i]):
                raise ValueError("Nearby repeats")


def recount(split):
    packet=read(report_path(split))
    report=packet["results"]
    raw=gzip.decompress(raw_path(split).read_bytes())
    if prepare.digest(raw)!=packet["rows_sha256"]:
        raise ValueError("Saved rankings changed")
    rows=json.loads(raw)
    config=report["selection"]
    target=queries.targets(split)
    questions=queries.read(split)
    truth=[metrics.entry(r,[],target) for r in questions]
    truth=json.loads(json.dumps(truth))
    known=[r for r in truth if r["target"]]
    thresholds=config["thresholds"]
    if report["split"]!=split or report["query_file"]!=INPUTS[split]:
        raise ValueError("Unexpected result")
    assert set(rows["library"])==set(thresholds)==set(report["methods"])==set(report["versus_gemma"])
    for k,data in rows["library"].items():
        assert_records(data,split,truth,k)
        if split=="dev":
            assert metrics.tune(data)==thresholds[k]
        assert metrics.summary(data,thresholds[k])==report["methods"][k],k
        assert metrics.paired(rows["library"]["gemma"],data,thresholds["gemma"],
                              thresholds[k])==report["versus_gemma"][k]
    if split=="dev":
        assert config["selected"]==methods.choose(report["methods"])
        assert config["alternative"]==methods.choose(report["methods"],extension=True)
    for k,groups in rows["restricted"].items():
        for scope,data in groups.items():
            assert_records(data,split,known,k)
            assert metrics.summary(data,thresholds[k])==report["audits"][k][scope]
            for row in data:
                for lid,_,_,end,_ in row["top"]:
                    assert lid==row["target"][0]
                    assert scope!="paused" or end<=row["target"][3]
        assert report["audits"][k]["replayed"]==len(truth)
    for key,data in rows["controls"]["known"].items():
        assert_records(data,split,known,key)
        for row in data:
            for lid,_,_,end,_ in row["top"]:
                assert lid==row["target"][0] and end<=row["cutoff"]
    assert set(rows["controls"]["absent"])=={r["id"] for r in truth if r["target"] is None}
    assert controls.recount(rows["controls"],thresholds["gemma"])==report["controls"]
    return report


def show(report):
    print(report["split"],"selected",report["selection"]["selected"],
          "extension",report["selection"]["alternative"])
    print("method, raw@3, visible@3, visible@1, visible interval coverage, negative requests shown")
    for k,row in report["methods"].items():
        visible=row["visible"]
        print(k,row["raw"]["hit"],visible["hit"],visible["first"],visible["covers"],visible["suggested"])


def dev():
    if LOCK.exists() or START.exists() or report_path("test").exists():
        raise ValueError("Development has closed")
    if any(p.exists() for p in (raw_path("dev"),report_path("dev"))):
        raise ValueError("Development report already exists")
    fingerprint()
    check_weights()
    publish("dev",*study.evaluate("dev",check=True))
    show(recount("dev"))


def routing(split,*,verify_only=False,replay=False):
    path=RESULTS/(split+"-intent.json")
    if split=="dev" and not verify_only and LOCK.exists():
        raise ValueError("Development has closed")
    config=read(report_path(split))["results"]["selection"]
    library=_restored(split)["library"]
    if not verify_only or replay:
        requests=queries.read(split)
        q,_=queries.query_data(requests,"gemma",True)
        model=None if split=="dev" else read(RESULTS/"dev-intent.json")["model"]
        result,times=intent.evaluate(q,requests,split,library,config["thresholds"],model)
        if not verify_only:
            write(path,dict(result,median_decision_ms=float(np.median(times))))
    saved=read(path)
    if replay:
        assert result=={k:v for k,v in saved.items() if k!="median_decision_ms"}
    if split=="test":
        assert saved["model"]==read(RESULTS/"dev-intent.json")["model"]
    stats=intent.metrics_for(library,saved["decisions"],config["thresholds"])
    assert saved["report"]==stats
    print(split,"routed",stats["routed"]["visible"],"intent correct",stats["agree"])


def freeze():
    if LOCK.exists() or START.exists():
        raise ValueError("Already frozen")
    report=recount("dev")
    # An actual replay catches a stale result even if the source changed after development.
    repeated,rows,_=study.evaluate("dev",check=True)
    assert repeated==report and rows==_restored("dev")
    routing("dev",verify_only=True,replay=True)
    bench=read(RESULTS/"runtime.json")
    if bench["index"]!=report["index"]["timeline"] or bench["selection"]!=report["selection"]["alternative"]:
        raise ValueError("Runtime was measured on a different release")
    env={name:version(name) for name in ("scikit-learn","numpy","scipy","Pillow","onnxruntime","tokenizers")}
    env.update(python=platform.python_version(),machine=platform.machine(),platform=platform.system())
    write(LOCK,dict(time=now(),files=fingerprint(),weights=check_weights(),environment=env,
                    index=report["index"],selection=report["selection"],
                    dev=digest(report_path("dev")),runtime=digest(RESULTS/"runtime.json"),
                    intent=digest(RESULTS/"dev-intent.json")))
    print("Frozen",digest(LOCK))


def _restored(split):
    # JSON writes ordinary tuples as lists. Recreate only the evaluator's target tuples.
    source=json.loads(gzip.decompress(raw_path(split).read_bytes()))
    sets=list(source["library"].values())+list(source["controls"]["known"].values())
    sets.extend(rows for record in source["restricted"].values() for rows in record.values())
    for rows in sets:
        for row in rows:
            if row["target"] is not None:
                row["target"]=tuple(row["target"])
    return source


def validate_lock(*,local=False):
    if not LOCK.is_file():
        raise ValueError("Freeze the development choice first")
    lock=read(LOCK)
    if (lock["files"]!=fingerprint() or lock["dev"]!=digest(report_path("dev"))
            or lock["intent"]!=digest(RESULTS/"dev-intent.json")
            or lock["runtime"]!=digest(RESULTS/"runtime.json")):
        raise ValueError("Frozen experiment or index changed")
    if local and check_weights()!=lock["weights"]:
        raise ValueError("Weights changed")
    return lock


def assess(confirm):
    if not confirm or START.exists() or raw_path("test").exists() or report_path("test").exists():
        raise ValueError("The final run needs confirmation and an unused split")
    lock=validate_lock(local=True)
    if study.index(check=True)[2]!=lock["index"]:
        raise ValueError("Documents, timing or metadata changed")
    write(START,dict(time=now(),freeze=digest(LOCK)))
    result,rows,timing=study.evaluate("test",config=lock["selection"])
    assert result["index"]==lock["index"] and result["selection"]==lock["selection"]
    publish("test",result,rows,timing)
    show(recount("test"))
    routing("test")
    print("Test receipt",digest(report_path("test")))


def verify(replay=False):
    lock=validate_lock(local=replay)
    if read(START)["freeze"]!=digest(LOCK):
        raise ValueError("Start record mismatch")
    for split in INPUTS:
        result=recount(split)
        routing(split,verify_only=True,replay=replay)
        assert result["index"]==lock["index"] and result["selection"]==lock["selection"]
        if replay:
            saved=_restored(split)
            new,outputs,_=study.evaluate(split,check=True,config=lock["selection"] if split=="test" else None)
            assert new==result and saved==outputs,split
        print(split,"replay" if replay else "recount","OK",len(result["methods"]),"methods")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("dev","intent","freeze","test","verify"))
    p.add_argument("--confirm-holdout",action="store_true")
    p.add_argument("--replay",action="store_true",help="Require original local caches and recompute every score")
    a=p.parse_args()
    if not __debug__:
        p.error("Run with assertions enabled")
    if a.action=="test":
        assess(a.confirm_holdout)
    elif a.action=="verify":
        verify(a.replay)
    elif a.action=="intent":
        routing("dev")
    elif a.action=="freeze":
        freeze()
    else:
        dev()
