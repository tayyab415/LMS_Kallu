"""Reproduce both feedback paths and check which reviewed items reached the learner."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from evals.evidence import practice
from learning import learner
from . import content, replays, revisions, simulate

HERE = Path(__file__).resolve().parent
ROOT = learner.ROOT


def read(name):
    return json.loads((HERE/name).read_bytes())


def check_feedback():
    for name, matches, flags in (("later",54,3), ("notes1",103,12), ("notes2",104,8)):
        score = content.score(name, HERE/(name+"-votes.json"))
        assert score["matches"] == matches and len(score["review"]) == flags
        assert score["n"] == (54 if name=="later" else 108)
    rows, _ = revisions.packet()
    scored = revisions.assess(rows,read("followup-votes.json"))
    for name,n in (("notes",20),("later",3)):
        for group in ("edited","unchanged"):
            prefix = name+"_"+group
            assert scored["counts"][prefix+"_total"] == scored["counts"][prefix+"_matched"] == n
    flag, = scored["review"].values()
    assert flag["expected"]["key"] == "mirror.0.quiz"
    reviewed = content.records(revision=True)
    public = content.records(current=True)
    assert reviewed["notes"] == public["notes"]
    changed, = [k for k,v in reviewed["later"].items() if public["later"][k]!=v]
    old, key = reviewed["later"][changed]
    new, actual = public["later"][changed]
    assert key == actual and key["key"] == "mirror.0.quiz"
    assert old | {"question":new["question"]} == new and "leaves the old normal in place" in new["question"]
    print("Recounted 216 hints and 54 later questions. The final mirror wording followed review.")


def previous(receipt):
    # Execute the original HTTP paths, not the current implementation. Only the
    # display renderer and unused coach have since changed outside the saved pair.
    sources = practice.read("journeys.json")["sha256"]
    inputs = {k:v for k,v in sources.items() if k.startswith("content/")}
    inputs.update({k:v for k,v in receipt["sha256"].items()
                   if k not in ("learning/coach.py","learning/clips.py")})
    with TemporaryDirectory() as d:
        for name, expected in inputs.items():
            b = practice.historical_input(name).read_bytes()
            assert sha256(b).hexdigest()==expected, name
            path = Path(d)/name
            path.parent.mkdir(exist_ok=True,parents=True)
            path.write_bytes(b)
        (Path(d)/"evals/__init__.py").touch()
        (Path(d)/"evals/profiles/__init__.py").touch()
        # The feedback run must not ask for rendering or hosted inference.
        (Path(d)/"learning/clips.py").write_text("def clip(*a, **kw): raise AssertionError('unexpected render')\n")
        runner = """
import sys, json
sys.path.insert(0,'.')
def offline(event,args):
    if event.startswith('socket.'):
        raise RuntimeError("No model calls allowed")
sys.addaudithook(offline)
from evals.profiles.simulate import simulate
print(json.dumps(simulate()))
"""
        return json.loads(subprocess.check_output([sys.executable,"-I","-c",runner],cwd=d))


def verify_paths():
    before, after = read("before/results.json"), read("after.json")
    for receipt, replay in [(before,previous(before)),(after,simulate.simulate())]:
        assert receipt["coverage"] == replay["coverage"]
        assert receipt["cases"] == json.loads(json.dumps(replay["cases"]))
        assert receipt["storage"]["rows"] == replay["storage"]["rows"]
        if receipt is after:
            assert receipt["sha256"] == replay["sha256"]
    for key in ("has_choice_feedback","explicit_feedback_link","action_after_miss","different_feedback"):
        assert before["coverage"][key]==0
        assert after["coverage"][key]==(108 if key=="different_feedback" else 216)
    for key,n in (("no_unrelated_credit",108),("preserved_gap",216),("topics",54)):
        assert before["coverage"][key]==after["coverage"][key]==n
    print("Both HTTP flows reproduced. Matched all 108 pairs before and after.")


def verify_replays():
    result = read("replays.json")
    for name, digest in result["source"].items():
        assert sha256((ROOT/name).read_bytes()).hexdigest()==digest, name
    rows = result["rows"]
    assert [(x["lesson"],x["topic"]) for x in rows] == [
        (l["id"],i) for c in learner.CATALOG for l in c["lessons"] for i in range(len(l["chapters"]))]
    assert len(rows)==54 and sum(x["bytes"] for x in rows)==result["bytes"]
    assert all(x["bytes"]>0 and min(x["ms"],x["cached_ms"])>0 for x in rows)
    assert result["first_ms"] == replays.stats([r["ms"] for r in rows])
    assert result["repeat_ms"] == replays.stats([r["cached_ms"] for r in rows])
    print("Verified replay inputs and recomputed the timing summary for all 54 sections.")


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    check_feedback()
    verify_paths()
    verify_replays()
