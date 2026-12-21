"""Learner records and the much smaller view returned to the browser."""
from __future__ import annotations

from contextvars import ContextVar
import hashlib
import json
import math
import time
from pathlib import Path

from . import review
from .recommend import RECENT_TYPES
from .routing import covered, plan, reason, recommend

ROOT = Path(__file__).resolve().parents[1]
CATALOG_FILE = ROOT / "content/catalog.json"
CATALOG = json.loads(CATALOG_FILE.read_text())
COURSES = {c["id"]: c for c in CATALOG}
LESSONS = {l["id"]: l for c in CATALOG for l in c["lessons"]}
PARENT = {l["id"]: c["id"] for c in CATALOG for l in c["lessons"]}
TOPICS = sorted({topic for c in CATALOG for topic in c["skills"]})
VECTORS = {}
EVENTS = {"pause", "replay", "seek", "transcript", "explain", "help", "speed", "watch"}
# Which idea each course entry question checks. A correct answer on a
# different chapter must not erase an earlier request to revisit a topic.
ENTRY_TOPICS = {
    "rotation":2, "phases":1, "eclipse":2, "scale":1, "contours":2, "bearing":1,
    "mirror":1, "prism":2, "mixing":2, "shutter":2, "aperture":0, "framing":1,
    "winds":1, "clouds":1, "rain":0, "baseline":1, "rates":1, "trend":2,
}


def _load_vectors():
    path = ROOT/"content/vectors.json"
    if not path.exists():
        return
    index = json.loads(path.read_text())
    if index["catalog_sha256"] != hashlib.sha256(CATALOG_FILE.read_bytes()).hexdigest():
        raise RuntimeError("Rebuild the lesson index after changing course material")
    VECTORS.update(index["vectors"])
    for c in CATALOG:
        for l in c["lessons"]:
            l["vector"] = VECTORS[l["id"]]
            VECTORS[l["skill"]] = l["vector"]
        c["vector"] = [sum(values)/len(values) for values in zip(*(l["vector"] for l in c["lessons"]))]


_load_vectors()

# Lecture courses belong to one running app, so they travel with the request
# and never join the module-level catalogue that every app shares.
EXTRA = ContextVar("lecture_courses", default=())


def lesson(lid):
    return LESSONS.get(lid) or next(l for c in EXTRA.get() for l in c["lessons"] if l["id"] == lid)


class InputError(Exception):
    """A refused request. The browser words it from the code; the message is the English fallback."""

    def __init__(self, message, code="invalid", status=400):
        super().__init__(message)
        self.code, self.status = code, status


def require(valid, message="Please check your selection and try again.", code="invalid", status=400):
    if not valid:
        raise InputError(message, code, status)


def known_topic(lessons, lid, topic):
    """A stored answer can outlive its lesson or section when the lecture library is rebuilt."""
    return lid in lessons and type(topic) is int and 0 <= topic < len(lessons[lid]["chapters"])


def numeric(x):
    return type(x) is int or (type(x) is float and math.isfinite(x))


# The two seeded students. Asha is the first-visit learner; Ravi has the same number of
# passed checks but a different miss. A duration of None means the whole lesson was watched.
SAMPLES = {
    "asha": dict(name="Asha", lang="en", enrolled=["sky","maps","optics"],
                 interests=["astronomy","geography"],
                 views=[("scale",27),("contours",9),("mirror",24),("prism",25),
                        ("mixing",7),("rotation",25),("phases",13)],
                 answers=[("scale",True),("mirror",True),("prism",False),("rotation",True)]),
    "ravi": dict(name="Ravi", lang="hi", enrolled=["weather","data","maps"],
                 interests=["weather","data"],
                 views=[("winds",None),("baseline",None),("rates",None),("scale",None),
                        ("contours",9),("clouds",12)],
                 answers=[("winds",True),("baseline",True),("rates",True),("scale",False)],
                 # Unaided evidence for the teacher: he passed the entry question of a lesson he has not opened.
                 entry=["trend"]),
}


def new_record(sample=True):
    """True or "asha" seeds Asha, "ravi" seeds Ravi, False is a learner's own blank record."""
    persona = "asha" if sample is True else sample or ""
    require(persona in SAMPLES or not persona)
    seed = SAMPLES.get(persona)
    data = dict(name=seed["name"] if seed else "", enrolled=[], interests=[], activity=[], attempts=[],
                progress={}, pending={}, routes={}, resume="", signals=True, sample=bool(seed),
                persona=persona, lang=seed["lang"] if seed else "en")
    if seed:
        # A returning learner's local workspace. No evaluated case is used here.
        data.update(enrolled=list(seed["enrolled"]), interests=list(seed["interests"]))
        for lid, secs in seed["views"]:
            secs = LESSONS[lid]["duration"] if secs is None else secs
            save_view(data, LESSONS[lid], secs, [[0, secs]])
        from .materials import BANK  # materials reads this module's catalogue first
        for lid, ok in seed["answers"]:
            # Ravi's first answer is a day old, so he opens with one review due.
            when = time.time()-26*60*60 if persona == "ravi" and not data["attempts"] else None
            item = BANK[f"{lid}.1.quiz"]
            # A miss is a real wrong option, so the teacher sees which one was chosen.
            record_answer(data, LESSONS[lid], ok, "practice", topic=1, when=when, item=item,
                          choice=item["answer"] if ok else (item["answer"]+1)%3)
        for lid in seed.get("entry", ()):
            q = LESSONS[lid]["diagnostic"]
            record_answer(data, LESSONS[lid], True, "diagnostic", when=time.time()-50*60*60,
                          choice=q["answer"], item=q)
    return data


def save_view(data, lesson, position, ranges):
    """Merge actual played intervals. Scrubbing, replays and refreshes add no duplicate credit."""
    duration, key = lesson["duration"], lesson["id"]
    require(numeric(position) and 0 <= position <= duration+.5)
    require(isinstance(ranges, list) and len(ranges)<=100)
    previous = data["progress"].get(key, {})
    intervals = list(previous.get("ranges", []))
    for pair in ranges:
        require(isinstance(pair, list) and len(pair)==2 and all(numeric(x) for x in pair))
        a, b = pair
        require(0 <= a <= b <= duration+.5)
        if b-a>.015:
            intervals.append([round(min(a,duration),3),round(min(b,duration),3)])
    merged = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(end, merged[-1][1])
        else:
            merged.append([start, end])
    seconds = round(sum(end-start for start,end in merged),3)
    # A timestamp the learner reached is a ceiling for practice requests.
    # It never earns watch time, even if it came from a seek to the end.
    high = max(previous.get("reached",previous.get("position",0)), min(position,duration))
    data["progress"][key] = {"ranges":merged, "seconds":seconds, "position":round(min(position,duration),2),
                             "reached":high}
    data["resume"] = key
    if seconds - previous.get("seconds",0) > 0.25:
        record_event(data,key,"watch",seconds)
    return {"position":data["progress"][key]["position"],"seconds":seconds}


def record_event(data, lid, action, value):
    require(type(action) is str and action in EVENTS and numeric(value) and 0<=value<=lesson(lid)["duration"]+.5)
    if data["signals"]:
        entry = {"lesson":lid,"type":action,"value":round(value,2)}
        if not data["activity"] or data["activity"][-1]!=entry:
            events=data["activity"]
            if (action=="watch" and lid not in LESSONS and events
                    and (events[-1]["lesson"],events[-1]["type"])==(lid,"watch")):
                # An hour-long lecture saves hundreds of times. Keep one running total, so
                # the 240-event cap below cannot push out the pauses and replays around it.
                events[-1]=entry
                return
            events.append(entry)
            if len(events)>240:
                # Retain the latest study signal per lesson. A run of control events
                # should not erase the ten distinct lessons used for recommendations.
                latest={e["lesson"]:i for i,e in enumerate(events) if e["type"] in RECENT_TYPES}
                protected=set(sorted(latest.values())[-10:])
                del events[next(i for i in range(len(events)) if i not in protected)]


def record_answer(data, lesson, correct, kind, *, topic=None, variant=0, when=None, choice=None, hint=False,
                  item=None):
    if topic is None:
        topic=ENTRY_TOPICS[lesson["id"]]
    entry = dict(skill=lesson["skill"],correct=correct,kind=kind,
                 lesson=lesson["id"],topic=topic,variant=variant)
    if when is not None:
        entry["when"]=when
    if choice is not None:
        entry["choice"]=choice
        if item:
            # The wording as answered. A later edit to the question must not rewrite this history.
            entry.update(choiceText=item["choices"][choice], correctText=item["choices"][item["answer"]])
    if hint:
        entry["hint"]=True
    data["attempts"].append(entry)
    data["attempts"] = data["attempts"][-300:]


def topic_of(attempt):
    topic = attempt.get("topic")
    return topic if topic is not None else ENTRY_TOPICS[attempt["lesson"]]


def checks(data):
    """Last counted result per idea. A dismissed review awards no credit."""
    latest = {}
    for a in data["attempts"]:
        key = (a["lesson"],topic_of(a))
        prev = latest.pop(key,None)
        if not a.get("dismissed"):
            # A successful open-book exercise does not revoke an entry pass.
            # A miss still takes effect immediately, even on the same topic.
            keep_pass = (prev and prev["kind"] == "diagnostic" and prev["correct"]
                         and a["correct"] and a["kind"] in ("practice","later"))
            latest[key] = prev if keep_pass else a
    return latest


def decisions(data):
    """One decision per lesson, preserving unresolved gaps."""
    lessons = {}
    for (lid, _), a in checks(data).items():
        if lid in lessons and a["correct"]:
            earlier = lessons[lid]
            if not earlier["correct"] or earlier["kind"] == "diagnostic":
                continue
        lessons.pop(lid,None)
        lessons[lid] = a
    return lessons


def routing_state(data):
    """What the planner sees. Lecture lessons are outside recommendations, so they stay out."""
    return {**data,"attempts":[a for lid,a in decisions(data).items() if lid in LESSONS],
            "skill_vectors":VECTORS}


def variants_seen(data,lid,topic):
    variants = {a.get("variant",0) for a in data["attempts"]
                if a["lesson"]==lid and a["kind"]=="practice" and topic_of(a)==topic}
    if f"{lid}.{topic}" in data.get("revealed", []):
        variants.add(0)
    return variants


def finishable(data, lid, topic, single):
    """Both prepared questions were used, or the section only has one and it was missed."""
    seen = variants_seen(data,lid,topic)
    return seen=={0,1} or single and seen=={0}


def close_review(data, lid, topic, single=False):
    # Explicitly move on after the prepared examples. Do not turn a replay,
    # a repeated key or a self-report into a correct answer.
    require(type(topic) is int and watched(data,lid) and finishable(data,lid,topic,single))
    current = checks(data).get((lid,topic))
    require(current is not None and not current["correct"])
    current["dismissed"] = True


def set_preferences(data, body):
    if set(body)=={"interests"}:
        # The welcome screen edits just the interests. Keep the current
        # activity choice even if a different tab changed it in the meantime.
        body = dict(body, name=data["name"], signals=data["signals"])
    name, interests, signals = body.get("name"), body.get("interests"), body.get("signals")
    require(isinstance(name,str) and len(name.strip())<=36)
    require(isinstance(interests,list) and all(t in TOPICS for t in interests))
    require(type(signals) is bool)
    data.update(name=name.strip(), interests=list(dict.fromkeys(interests)), signals=signals)
    if not signals:
        data["activity"].clear()


def suggestion(data, course, hidden):
    require(type(hidden) is bool)
    current=data.setdefault("hidden",[])
    if hidden and course not in current:
        require(course not in data["enrolled"])
        current.append(course)
    elif not hidden and course in current:
        current.remove(course)


def watched(data, lid):
    return covered(data["progress"].get(lid,{}).get("seconds",0),lesson(lid)["duration"])


def set_path(data, course, budget, answers, now=None):
    require(budget is None or (type(budget) is int and 1<=budget<=86400))
    require(isinstance(answers,dict))
    ids = [l["id"] for l in course["lessons"]]
    # A lecture course has no entry questions.
    require(course["id"] in COURSES or not answers)
    require(all(lid in ids and type(v) is int and v in range(3) for lid,v in answers.items()))
    cid=course["id"]
    if cid not in data["enrolled"]:
        data["enrolled"].append(cid)
        if cid in data.get("hidden",[]):
            data["hidden"].remove(cid)
    results=[]
    for lid, choice in answers.items():
        l=LESSONS[lid]
        q=l["diagnostic"]
        ok=choice==q["answer"]
        counts=not any(a["lesson"]==lid and a["kind"]=="diagnostic" for a in data["attempts"])
        if counts:
            record_answer(data,l,ok,"diagnostic",choice=choice,when=now,item=q)
        results.append({"lesson":lid,"correct":ok,"counts":counts,"explanation":q["explanation"]})
    data["routes"][cid]={"budget":budget,"before":[lid for lid in ids if watched(data,lid)]}
    return results


def path(data,c,context=None):
    if c["id"] not in COURSES:
        # A lecture course has no entry check, prerequisites or time budget: its lessons in order.
        todo=[l["id"] for l in c["lessons"] if not watched(data,l["id"])]
        return {"budget":None,"remaining":None,"path":todo,"fullPath":todo}
    context = context if context is not None else routing_state(data)
    config = data["routes"].get(c["id"],{})
    budget = config.get("budget")
    remaining = budget
    if budget is not None:
        spent = sum(l["duration"] for l in c["lessons"]
                    if l["id"] not in config["before"] and watched(data,l["id"]))
        remaining = max(0,budget-spent)
    return {"budget":budget,"remaining":remaining,
            "path":plan(c,context,remaining,catalog=CATALOG),
            "fullPath":plan(c,context,None,catalog=CATALOG)}


def tally(data, topics, lessons):
    """"With help" and "on your own", from the latest result per idea in the given lessons.

    Open-book practice is helped, and so is a next-day review answered after opening its hint.
    Entry questions and unhinted reviews are the learner's own. Every view uses this one count.
    """
    out = {k:{"passed":0,"total":0} for k in ("helped","own")}
    for (lid,_),a in topics.items():
        if lid in lessons:
            row = out["helped" if a["kind"]=="practice" or a.get("hint") else "own"]
            row["total"] += 1
            row["passed"] += int(a["correct"])
    return out


def dashboard(data, now=None, single=None):
    """single(lesson, section) says the section has one prepared question. Lectures do by default."""
    single = single or (lambda lid,topic: lid not in LESSONS)
    ctx = routing_state(data)
    extra = list(EXTRA.get())
    known = {**LESSONS,**{l["id"]:l for c in extra for l in c["lessons"]}}
    # A record can hold lecture history from a run that had the lecture library, or a longer lecture.
    answered = {**data,"attempts":[a for a in data["attempts"]
                                   if a["lesson"] in known and known_topic(known,a["lesson"],topic_of(a))]}
    topics = checks(answered)
    latest = decisions(answered)
    picks = recommend(CATALOG,ctx,3)
    def public_lesson(l):
        lid=l["id"]
        prog=data["progress"].get(lid,{})
        answer=latest.get(lid,{})
        files = {} if lid in LESSONS else {
            "media":f"/lectures/{lid}/{l['media']}", "credit":l["credit"],
            "captions":{lang:f"/lectures/{lid}/{name}" for lang,name in l["captions"].items()}}
        return {"id":lid, "title":l["title"], "duration":l["duration"], **files,
                "chapters":[{k:ch[k] for k in ("start","end","text","title","visual")} for ch in l["chapters"]],
                "position":prog.get("position",0), "seconds":prog.get("seconds",0),
                "watched":watched(data,lid), "result":answer.get("correct"), "kind":answer.get("kind"),
                "reviewTopic":topic_of(answer) if answer and not answer["correct"] else None,
                "checks":[{"topic":topic, "correct":a["correct"], "kind":a["kind"],
                           "single":bool(single(lid,topic)),
                           "canFinish":not a["correct"] and bool(finishable(data,lid,topic,single(lid,topic)))}
                          for (key,topic),a in topics.items() if key==lid]}
    courses=[]
    for c in CATALOG+extra:
        cid=c["id"]
        lessons=[public_lesson(l) for l in c["lessons"]]
        total=sum(l["duration"] for l in lessons)
        seen=sum(l["seconds"] for l in lessons)
        courses.append({"id":cid,"title":c["title"],"description":c["description"],
                        "enrolled":cid in data["enrolled"],"lessons":lessons,
                        "duration":total,"viewed":min(100,int(100*seen/total)),
                        "reason":reason(c,ctx,catalog=CATALOG) if cid in picks else "",
                        **({} if cid in COURSES else {"kind":"lecture","source":c["source"]}),
                        **path(data,c,ctx)})
    return {"name":data["name"],"sample":data["sample"],"signals":data["signals"],
            # Rows saved before personas existed: a sample row was always Asha.
            "persona":data.get("persona","asha" if data["sample"] else ""),
            "personas":[{"id":k,"name":v["name"],"lang":v["lang"],"sample":True} for k,v in SAMPLES.items()],
            "summary":tally(data,topics,{l["id"] for c in courses if c["enrolled"] for l in c["lessons"]}),
            "lang":data.get("lang","en"),
            "hidden":data.get("hidden",[]),
            "review":review.summary(answered,time.time() if now is None else now,known,topics),
            "interests":data["interests"],"topics":TOPICS, "courses":courses,
            "resume":data.get("resume") if data.get("resume") in known else "","picks":picks}
