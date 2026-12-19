"""Measure personalised recovery and basic storage on isolated demo records."""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from time import perf_counter_ns
import statistics

from learning.learner import ROOT, CATALOG
from learning.server import BANK, RECHECKS, create_app


def get(app):
    client=app.test_client()
    assert client.get("/api/state").status_code==200
    return client


def post(client,endpoint,code=200,**data):
    reply=client.post("/api/"+endpoint,json=data)
    if reply.status_code!=code:
        raise AssertionError((endpoint,reply.status_code,reply.json))
    return reply.json


def answer(client,lid,i,duration,offset,variant):
    key=f"{lid}.{i}.quiz"
    expected=(BANK if not variant else RECHECKS)[key]
    draft=post(client,"study",lesson=lid,kind="quiz",topic=i,at=duration)
    assert draft["counts"] and draft["followUp"]==bool(variant) and not draft["live"]
    assert draft["question"]==expected["question"]
    assert all(k not in draft for k in ("answer","choiceFeedback","explanation","quote"))
    choice=(expected["answer"]+offset)%3
    graded=post(client,"check",choice=choice,id=draft["id"])
    assert graded["counts"] and graded["correct"]==(offset==0)
    post(client,"check",400,choice=choice,id=draft["id"])
    return choice,graded


def trial(app,course,lesson,i,counts,findings):
    lid=lesson["id"]
    duration=lesson["duration"]
    ch=lesson["chapters"][i]
    outcomes=[{},{}]
    for offset in (1,2):
        client=get(app)
        post(client,"reset",confirm=True)
        post(client,"path",course=course["id"])
        post(client,"view",lesson=lid,position=duration,ranges=[[0,duration]])
        for variant in (0,1):
            choice,graded=answer(client,lid,i,duration,offset,variant)
            counts["wrong_answers"]+=1
            counts["second_chances"]+=variant
            state=graded["state"]
            target=next(l for c in state["courses"] for l in c["lessons"] if l["id"]==lid)
            counts["preserved_gap"]+=int(target["reviewTopic"]==i and target["result"] is False)
            feedback=graded.get("choiceFeedback") or graded["explanation"]
            outcomes[variant][choice]=feedback
            counts["has_choice_feedback"]+=int(bool(graded.get("choiceFeedback")))
            anchor=graded.get("evidence",{})
            counts["explicit_feedback_link"]+=int(anchor.get("lesson")==lid and
                anchor.get("start")==ch["start"] and anchor.get("end")==ch["end"])
            review=state.get("review",{})
            counts["action_after_miss"]+=int(any(x["lesson"]==lid and x["topic"]==i and
                                                     x["start"]==ch["start"] for x in review.get("open",[])))
            assert "attempts" not in state and "pending" not in state
            assert all("choices" not in c for c in state["courses"])
        other=(i+1)%len(lesson["chapters"])
        _,success=answer(client,lid,other,duration,0,0)
        target=next(l for c in success["state"]["courses"] for l in c["lessons"] if l["id"]==lid)
        counts["no_unrelated_credit"]+=int(target["result"] is False)
        post(client,"review",lesson=lid,topic=i)
        post(client,"reset",confirm=True)
    for n,choices in enumerate(outcomes):
        counts["compared_pairs"]+=1
        counts["different_feedback"]+=int(len(set(choices.values()))==2)
        findings.append(dict(lesson=lid,topic=i,variant=n,feedback=choices))
    counts["topics"]+=1


def storage_probe(app,folder):
    c=get(app)
    post(c,"reset",confirm=True)
    for course in CATALOG:
        post(c,"path",course=course["id"])
        for l in course["lessons"]:
            post(c,"view",lesson=l["id"],position=l["duration"],ranges=[[0,l["duration"]]],
                 events=[dict(type="replay",value=float(i)) for i in range(12)])
            for i in range(3):
                answer(c,l["id"],i,l["duration"],1,0)
                answer(c,l["id"],i,l["duration"],0,1)
    reads,writes=[],[]
    for i in range(61):
        start=perf_counter_ns()
        result=c.get("/api/state")
        assert result.status_code==200
        mid=perf_counter_ns()
        post(c,"view",lesson="phases",position=i%25,ranges=[],events=[dict(type="replay",value=i%25)])
        stop=perf_counter_ns()
        if i:
            reads.append((mid-start)/1e6)
            writes.append((stop-mid)/1e6)
    def latency(xs):
        return {"p50_ms":round(statistics.median(xs),3),"p95_ms":round(sorted(xs)[56],3)}
    with sqlite3.connect(Path(folder)/"learners.sqlite3") as db:
        size=db.execute("SELECT SUM(length(CAST(body AS blob))) FROM learners").fetchone()[0]
        tables={t:db.execute('SELECT COUNT(*) FROM "' + t + '"').fetchone()[0]
                for t, in db.execute("SELECT name FROM sqlite_master WHERE type='table'") if t.isidentifier()}
    return {"profile_blob_bytes":size,"response_bytes":len(result.data),"writes":latency(writes),
            "reads":latency(reads),"rows":tables,"sqlite":sqlite3.sqlite_version}


def simulate():
    if not __debug__:
        raise ValueError("Requires Python assertions")
    stats=Counter()
    findings=[]
    with TemporaryDirectory() as store:
        app=create_app(store)
        app.testing=True
        for c in CATALOG:
            for l in c["lessons"]:
                for i in range(len(l["chapters"])):
                    trial(app,c,l,i,stats,findings)
    with TemporaryDirectory() as store:
        store_stats=storage_probe(create_app(store),store)
    files=[*sorted((ROOT/"learning").glob("*.py")),Path(__file__)]
    return {"coverage":dict(stats),"storage":store_stats,"cases":findings,
            "sha256":{str(p.relative_to(ROOT)):sha256(p.read_bytes()).hexdigest() for p in files}}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("path",type=Path)
    args=p.parse_args()
    out=simulate()
    with args.path.open("x") as f:
        json.dump(out,f,ensure_ascii=False,indent=2)
        f.write("\n")
    print(out["coverage"],out["storage"])
