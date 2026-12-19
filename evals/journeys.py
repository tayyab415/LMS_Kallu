"""Run every teaching point through the local learner API. No network or demo records.

The ranker benchmark passes a simulated record into its public functions. This
separate regression checks how actual open-book answers are consolidated before
those calls. Compare paths and topic outcomes through the same API as a browser.
"""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from learning.learner import CATALOG, ROOT
from learning.server import BANK, RECHECKS, create_app


def check_topic(client,course,lesson,topic,counts):
    cid,lid=course["id"],lesson["id"]
    duration=lesson["duration"]
    boundary=lesson["chapters"][topic]["end"]

    def post(route,status=200,**body):
        res=client.post("/api/"+route,json=body)
        assert res.status_code==status,(lid,topic,route,res.status_code,res.json)
        return res.json

    def find(record):
        record=record.get("state",record)
        current=next(c for c in record["courses"] if c["id"]==cid)
        return current,next(l for l in current["lessons"] if l["id"]==lid)

    def quiz(i=topic,**options):
        return post("study",kind="quiz",at=duration,lesson=lid,topic=i,**options)

    def grade(q,right):
        item=(RECHECKS if q["followUp"] else BANK)[f"{lid}.{q['topic']}.quiz"]
        assert q["question"]==item["question"] and q["choices"]==item["choices"]
        assert "answer" not in q and not q["live"]
        result=post("check",id=q["id"],choice=(item["answer"]+int(not right))%3)
        assert result["correct"] is right and result["quote"]==item["quote"]
        return result

    assert client.get("/api/state").status_code==200
    post("profile",signals=False,interests=[],name="")
    assert post("reset",confirm=True)["signals"] is False
    initial,_=find(post("path",course=cid))
    assert initial["enrolled"] and lid in initial["path"]
    # A scrub unlocks reference practice, never viewed time or a pass.
    skipped=post("view",lesson=lid,position=duration,ranges=[],
                 events=[{"type":"seek","value":duration},{"type":"speed","value":2}])
    assert skipped["seconds"]==0 and skipped["path"]==initial["path"]
    counts["seek_without_credit"]+=1
    for kind in ("quiz","explain"):
        post("study",400,lesson=lid,kind=kind,at=boundary-1,topic=topic)
        counts["premature_requests_blocked"]+=1
    first=post("study",lesson=lid,kind="quiz",at=boundary,topic=topic)
    duplicate=quiz()
    assert first["counts"] and duplicate["counts"] and first["id"]!=duplicate["id"]
    assert grade(first,False)["counts"]
    assert not grade(duplicate,True)["counts"]
    counts["duplicate_keys_ignored"]+=1
    assert not grade(quiz(fresh=True),True)["counts"]
    counts["unavailable_extras_ungraded"]+=1
    # A full view and a correct answer on a neighbour still leave this topic open.
    watched=post("view",lesson=lid,position=duration,ranges=[[0,duration],[0,duration]])
    assert watched["seconds"]==duration and watched["watched"] and lid in watched["fullPath"]
    other=grade(quiz((topic+1)%len(lesson["chapters"])),True)
    parent,still_open=find(other)
    assert other["counts"] and still_open["reviewTopic"]==topic and lid in parent["path"]
    assert still_open["result"] is False
    counts["unrelated_pass_kept_review"]+=1
    alternate=post("study",lesson=lid,kind="quiz",at=duration)
    assert alternate["topic"]==topic and alternate["followUp"] and alternate["counts"]
    assert alternate["question"]!=first["question"]
    checked=grade(alternate,True)
    parent,closed=find(checked)
    assert checked["counts"] and closed["reviewTopic"] is None and closed["result"] is True
    assert lid not in parent["fullPath"] and len(closed["checks"])==2
    assert not grade(quiz(),False)["counts"]
    assert find(client.get("/api/state").json)==(parent,closed)
    counts["distinct_follow_up_cleared_review"]+=1

    # A learner can also move on after two misses. Closing a review must
    # neither grant a pass nor hide the lesson from the full catalogue.
    post("reset",confirm=True)
    post("path",course=cid)
    post("view",lesson=lid,position=duration,ranges=[])
    assert grade(quiz(),False)["counts"]
    assert grade(quiz(),False)["counts"]
    post("review",400,lesson=lid,topic=topic)
    post("view",lesson=lid,position=duration,ranges=[[0,duration]])
    parent,moved=find(post("review",lesson=lid,topic=topic))
    assert moved["result"] is None and not moved["checks"] and moved["watched"]
    assert lid not in parent["fullPath"] and not quiz()["counts"]
    counts["review_closed_without_pass"]+=1


def run():
    if not __debug__:
        raise SystemExit("Run with Python assertions enabled.")
    counts=Counter()
    with TemporaryDirectory() as store:
        app=create_app(store)
        app.testing=True
        for course in CATALOG:
            for lesson in course["lessons"]:
                for topic in range(len(lesson["chapters"])):
                    check_topic(app.test_client(),course,lesson,topic,counts)
                    counts["topics"]+=1
                counts["lessons"]+=1
            counts["courses"]+=1
    files=["learning/"+s+".py" for s in ("server","learner","practice","recommend","tutor")]
    files+=["content/"+s+".json" for s in ("catalog","study","recheck","vectors")]
    files+=["evals/journeys.py"]
    return {"counts":dict(counts),"sha256":{p:sha256((ROOT/p).read_bytes()).hexdigest() for p in files}}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path,nargs="?")
    path=p.parse_args().output
    result=run()
    if path:
        with path.open("x") as stream:
            json.dump(result,stream,indent=2)
            stream.write("\n")
    print(json.dumps(result["counts"],indent=2))
