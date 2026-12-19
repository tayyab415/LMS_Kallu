"""Audit optional practice from the recorded, sanitised model messages. No API key required."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from evals import screen, screen_replay
from learning import practice
from learning.learner import LESSONS, ROOT

HERE=Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE/name).read_bytes())


def rows(folder):
    return list(map(json.loads,(HERE/folder/"rows.jsonl").read_text().splitlines()))


def historical_input(name):
    # The two learner files changed with later reviews and SQLite storage.
    # Use the dated source copies only for the original HTTP journey receipt.
    if name in ("learning/server.py", "learning/learner.py"):
        return HERE.parent/"profiles/before"/(Path(name).name+".txt")
    return ROOT/name


def replay_journeys(receipt):
    """Execute the original app in an isolated directory without substituting live learner code."""
    with tempfile.TemporaryDirectory() as folder:
        base=Path(folder)
        for name,expected in receipt["sha256"].items():
            source=historical_input(name).read_bytes()
            assert sha256(source).hexdigest()==expected, name
            target=base/name
            target.parent.mkdir(exist_ok=True,parents=True)
            target.write_bytes(source)
        # Imports only. The journey exercises local questions, never generation or rendering.
        for name in ("__init__","provider","clips"):
            p=Path("learning")/(name+".py")
            (base/p).write_bytes((ROOT/p).read_bytes())
        (base/"evals/__init__.py").touch()
        runner="import sys; sys.path.insert(0,'.'); from evals.journeys import run; import json; print(json.dumps(run()))"
        result=subprocess.check_output([sys.executable,"-I","-c",runner],cwd=base,text=True)
        assert json.loads(result)==receipt, "Dated journey no longer reproduces"
    print("Reproduced the dated learner API and original journey hashes for all 54 topics.")


class Recorded:
    def __init__(self,row):
        self.messages=list(row["calls"])

    def request(self,instructions,payload,schema,**kwargs):
        call=self.messages.pop(0)
        assert call["prompt_sha256"]==sha256(instructions.encode()).hexdigest()
        assert call["payload"]==payload
        assert call["model"]=="gpt-6-luna" and "response_id" not in call
        return call["result"],{}


def replay(folder):
    outcomes=Counter()
    for row in rows(folder):
        category,lid,i,kind=row["id"].split(".")
        if row.get("missing"):
            assert not row["accepted"] and not row["calls"]
            outcomes["missing"]+=1
            continue
        lesson=LESSONS[lid]
        topic=int(i)
        ch=lesson["chapters"][topic]
        wire=Recorded(row)
        if category=="new":
            accepted=practice.extra(lesson,ch["end"],topic,kind,wire,retry=True)
        else:
            accepted=practice.screen(ch,kind,row["item"],wire)
        assert accepted==row["accepted"] and not wire.messages, row["id"]
        outcomes[(category,bool(accepted))]+=1
    return outcomes


def verify():
    if not __debug__:
        raise SystemExit("Run with assertions enabled.")
    receipt=read("screen-v2/continuation.json")
    for p,digest in receipt.get("sha256",receipt).items():
        assert sha256((ROOT/p).read_bytes()).hexdigest()==digest,p
    replay_journeys(read("journeys.json"))
    for folder in ("screen-v1","screen-v2"):
        screen.recount(HERE/folder)
    assert screen_replay.recount(HERE/"screen-reverse")
    assert replay("screen-v2")==Counter({("keep",True):7, ("reject",False):7,
                                       ("new",True):4, ("new",False):2,"missing":2})
    assert replay("screen-reverse")==Counter({("keep",True):4,("reject",False):4})
    assert sum(len(r["calls"]) for r in rows("screen-v2"))==24
    assert {r["id"] for r in rows("screen-v2") if r.get("missing")}=={
        "keep.aperture.2.explain","reject.aperture.2.explain"}
    print("Revision: seven positive controls kept, seven faulty controls blocked, two outcomes missing.")
    print("Four of six new activities displayed. Independent reversal check passed on all eight examples.")
    # Application follows the checked path even if the upstream model was unavailable.
    smoke=read("screen-v2/browser.json")
    assert not smoke["failures"] and smoke["video"]==[18,1152,648] and smoke["count"]==2
    assert not smoke["questionLive"] and smoke["explanationLive"]
    assert len(read("ui-audit.json"))==18 and all(not r["violations"] for r in read("ui-audit.json"))
    print("Browser: original feedback retained, extra explanation decoded. 18 automated scans clear.")


if __name__=="__main__":
    verify()
