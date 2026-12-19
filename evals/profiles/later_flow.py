"""Exercise the real endpoints with a fake clock, including competition between tabs."""
from __future__ import annotations

from collections import Counter
from pathlib import Path
import json
from tempfile import TemporaryDirectory

from learning import learner, review, server
from .simulate import post, get, answer


def run():
    counts = Counter()
    now = 1_800_000_000.
    with TemporaryDirectory() as store:
        app = server.create_app(Path(store),clock=lambda:now)
        app.testing=True
        for lesson in learner.LESSONS.values():
            for i,ch in enumerate(lesson["chapters"]):
                lid=lesson["id"]
                ref=dict(lesson=lid, topic=i)
                key=f"{lid}.{i}.quiz"
                original=server.BANK[key]
                retry=server.RECHECKS[key]
                later=server.LATER[key]
                for hint,success in ((False,True),(True,True),(True,False),(False,False)):
                    c=get(app)
                    post(c,"reset",confirm=True)
                    post(c,"path",course=learner.PARENT[lid])
                    post(c,"view",lesson=lid,position=ch["end"],ranges=[[0,lesson["duration"]]])
                    answer(c,lid,i,ch["end"],1,0)
                    answer(c,lid,i,ch["end"],2,1)
                    now+=review.DELAY-1
                    assert not c.get("/api/state").json["review"]["due"]
                    post(c,"later",400,**ref)
                    now+=1
                    issued=post(c,"later",**ref)
                    assert not issued["hint"]
                    assert "answer" not in issued and "explanation" not in issued
                    assert issued["question"]==later["question"] not in (original["question"],retry["question"])
                    assert issued["choices"]==later["choices"]
                    if hint:
                        shown=post(c,"later",**ref,action="hint")
                        assert shown==dict(text=ch["text"],start=ch["start"],end=ch["end"])
                        counts["hints"]+=1
                    if not success:
                        # The same open tab cannot use a stale nonce, even once the item returns.
                        post(c,"later",**ref,action="snooze")
                        now+=review.DELAY-1
                        post(c,"later",400,**ref)
                        now+=1
                        post(c,"check",400,id=issued["id"],choice=0)
                        issued=post(c,"later",**ref)
                        counts["snoozes"]+=1
                    second=post(c,"later",**ref)
                    assert bool(second["hint"])==hint
                    graded=post(c,"check",id=issued["id"],choice=(later["answer"]+int(not success))%3)
                    assert graded["correct"]==success and graded["hintUsed"]==hint and graded["counts"]
                    post(c,"check",400,id=second["id"],choice=later["answer"])
                    state=graded["state"]
                    tally=state["review"]["results"]
                    assert tally["later"]==dict(total=1,correct=int(success))
                    assert tally["first"]==tally["retry"]==dict(total=1,correct=0)
                    assert state["review"]["hints"]==int(hint)
                    assert not state["review"]["due"] and bool(state["review"]["open"])!=success
                    assert not {"attempts","hints","pending","activity"}.intersection(state)
                    if not success:
                        dismissed=post(c,"review",**ref)
                        assert not dismissed["review"]["open"] and dismissed["review"]["results"]==tally
                        counts["dismissed_without_credit"]+=1
                    now+=review.DELAY*10
                    assert not c.get("/api/state").json["review"]["due"]
                    counts["cases"]+=1
                    counts["other_tab_blocked"]+=1
                    counts["reported_later_correct"]+=int(success)
                    counts["reported_later_missed"]+=int(not success)
                counts["topics"]+=1
    return dict(counts)


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Use assertions")
    result=run()
    path=Path(__file__).with_name("later-flow.json")
    if path.exists():
        assert result==json.loads(path.read_bytes())
    else:
        path.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print(result)
