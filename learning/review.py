"""Schedule a different question after a day. Only submitted answers affect the path."""
from __future__ import annotations

DELAY = 24 * 60 * 60


def topic_id(lesson, topic):
    return f"{lesson}.{topic}"


def schedule(data, now):
    """A pending question is never evidence. Old records have no trustworthy dates."""
    candidates = {}
    for index,a in enumerate(data["attempts"]):
        key=(a["lesson"],a.get("topic"))
        if a.get("dismissed") or a["kind"]=="later":
            candidates[key]=None
        elif a["kind"]=="practice" and key[1] is not None and a.get("when") is not None:
            if key in candidates and candidates[key] is None:
                continue
            due=max(a["when"]+DELAY,data.get("snooze",{}).get(topic_id(*key),0))
            candidates[key]=(due,index)
    return {k:v for k,v in candidates.items() if v and v[0]<=now}


def summary(data, now, lessons, latest):
    def describe(key):
        lid,i=key
        ch=lessons[lid]["chapters"][i]
        return dict(lesson=lid,topic=i,title=ch["title"],start=ch["start"],end=ch["end"])

    opened=[describe(k) for k,v in reversed(list(latest.items())) if not v["correct"]]
    ready=schedule(data,now)
    # Take missed topics first, then the oldest outstanding review.
    def priority(k):
        return (latest.get(k,{}).get("correct",True), *ready[k])
    due=[describe(k) for k in sorted(ready,key=priority)]
    counts={k:{"total":0,"correct":0} for k in ("first","retry","later")}
    hints=0
    for a in data["attempts"]:
        if a["kind"] not in ("practice","later"):
            continue
        kind="later" if a["kind"]=="later" else "retry" if a.get("variant")==1 else "first"
        counts[kind]["total"]+=1
        counts[kind]["correct"]+=int(a["correct"])
        hints+=int(kind=="later" and a.get("hint",False))
    return dict(open=opened,due=due,results=counts,hints=hints)
