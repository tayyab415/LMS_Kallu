"""Learner records and the much smaller view returned to the browser."""
from __future__ import annotations

from contextvars import ContextVar
import hashlib
import json
import math
import os
import re
import time
from pathlib import Path

from . import answers, nextstep, review, tutor
from .recommend import RECENT_TYPES
from .cohort import reason, recommend
from .routing import covered, plan

ROOT = Path(__file__).resolve().parents[1]
CATALOG_FILE = ROOT / "content/catalog.json"
# Real lectures live in their own file. The lesson and search indexes are tied to
# the bytes of catalog.json, so the six original courses stay exactly as indexed.
LECTURES_FILE = ROOT / "content/lectures.json"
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


def external(lesson):
    """A lecture played from its creator's own YouTube upload. Orbit stores no media."""
    return "source" in lesson


def length(lesson):
    """Seconds on the player's clock. A lecture's duration counts its listed sections only."""
    return lesson.get("length", lesson["duration"])


# Every course and lesson id Orbit ships, whether or not the lectures are switched on. Saved
# progress is kept under these ids, so nothing added later may take one.
RESERVED = set(COURSES) | set(LESSONS)


def _load_lectures():
    if not LECTURES_FILE.exists():
        return
    shipped = json.loads(LECTURES_FILE.read_text())
    RESERVED.update(i for c in shipped for i in (c["id"], *(l["id"] for l in c["lessons"])))
    # ORBIT_LECTURES=off leaves the six film courses alone. The dated film evidence
    # sets it, to replay against the catalogue it was recorded for.
    if os.environ.get("ORBIT_LECTURES") == "off":
        return
    for c in shipped:
        if c["id"] in COURSES:
            raise RuntimeError("A lecture course reuses an existing course id")
        for l in c["lessons"]:
            source, last = l["source"], 0
            if (l["id"] in LESSONS or "." in l["id"] or source["kind"] != "youtube"
                    or not re.fullmatch(r"[\w-]{11}", source["video"])):
                raise RuntimeError(f"Invalid lecture {l['id']}")
            for ch in l["chapters"]:
                # Sections are stretches of the real video. They may leave gaps but never overlap.
                if not (type(ch["start"]) is int and type(ch["end"]) is int
                        and last <= ch["start"] < ch["end"] <= source["length"]):
                    raise RuntimeError(f"Invalid section times in {l['id']}")
                last = ch["end"]
            l["length"] = source["length"]
            l["duration"] = sum(ch["end"]-ch["start"] for ch in l["chapters"])
            LESSONS[l["id"]] = l
            PARENT[l["id"]] = c["id"]
            ENTRY_TOPICS[l["id"]] = l["diagnostic"]["topic"]
        COURSES[c["id"]] = c
        CATALOG.append(c)
    TOPICS[:] = sorted({topic for c in CATALOG for topic in c["skills"]})


_load_lectures()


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


def section_seconds(lesson, ranges, topic=None):
    """Played seconds that fall inside the listed sections, or inside one of them."""
    chapters = lesson["chapters"] if topic is None else [lesson["chapters"][topic]]
    return round(sum(max(0, min(end, ch["end"])-max(start, ch["start"]))
                     for ch in chapters for start, end in ranges), 3)


def sections(data, lesson):
    """Which sections of a lecture are finished. Films keep the simpler pause rule."""
    saved = data["progress"].get(lesson["id"], {})
    marked = saved.get("marked", [])
    return [i in marked or covered(section_seconds(lesson, saved.get("ranges", []), i), ch["end"]-ch["start"])
            for i, ch in enumerate(lesson["chapters"])]


def finished(data, lesson, at):
    """Topics open for practice or search at this pause.

    A film opens a chapter once the pause is past its end. A lecture also needs 90% of
    that section played, or the learner's own mark when the embed could not play. A seek
    moves the pause point and nothing else.
    """
    reached = tutor.available(lesson, at)
    if not external(lesson):
        return reached
    done = sections(data, lesson)
    return [i for i in reached if done[i]]


def choose_topic(lesson, at, events, previous, ready):
    """Pick the topic for a pause from the finished ones. A film passes straight through."""
    if external(lesson):
        # A reached section that is not finished is hidden by moving its end past the pause.
        lesson = {**lesson, "chapters": [ch if i in ready else {**ch, "end": math.inf}
                                         for i, ch in enumerate(lesson["chapters"])]}
    return tutor.select_topic(lesson, at, events, previous)


def mark_section(data, lesson, topic):
    """The learner says they watched a section elsewhere. It opens practice, never watch time."""
    require(external(lesson) and type(topic) is int and 0 <= topic < len(lesson["chapters"]))
    saved = data["progress"].setdefault(lesson["id"], {"ranges":[], "seconds":0, "position":0, "reached":0})
    saved["marked"] = sorted({*saved.get("marked", []), topic})
    saved["reached"] = max(saved.get("reached", saved.get("position", 0)), lesson["chapters"][topic]["end"])
    data["resume"] = lesson["id"]


SAVES = 8  # openings of one lesson whose save numbers are remembered


def save_view(data, lesson, position, ranges, *, when=None, save=None, playing=False):
    """Merge actual played intervals. Scrubbing, replays and refreshes add no duplicate credit.

    save is (opening id, number) from the player. A number not above the last one taken for
    that opening is a save arriving twice or late. Its played stretches still count, since
    merging a stretch twice adds nothing. The resume point stays, no visit is added, and
    "repeat" in the answer tells the caller to drop the player events that came with it.
    The last SAVES openings of a lesson are remembered. A copy that turns up after that many
    newer openings is taken for a new one.

    playing says the lesson has played since the player's last save. The player sends a stretch
    once, so a watched part played again in the same opening arrives with no stretch at all.
    """
    duration, key = length(lesson), lesson["id"]
    require(numeric(position) and 0 <= position <= duration+.5)
    require(isinstance(ranges, list) and len(ranges)<=100)
    previous = data["progress"].get(key, {})
    saves, late = dict(previous.get("saves", {})), False
    if save:
        opening, number = save
        late = saves.get(opening, 0) >= number
        if not late:
            saves.pop(opening, None)
            saves[opening] = number
            for old in list(saves)[:-SAVES]:
                del saves[old]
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
    # A lecture earns time only inside its listed sections. Intros, sponsor reads and
    # unlisted examples neither help nor hurt.
    seconds = (section_seconds(lesson, merged) if external(lesson)
               else round(sum(end-start for start,end in merged),3))
    if late:
        data["progress"][key] = {**previous, "ranges":merged, "seconds":seconds}
        return {"position":previous["position"],"seconds":seconds,"repeat":True}
    # A timestamp the learner reached is a ceiling for practice requests.
    # It never earns watch time, even if it came from a seek to the end.
    high = max(previous.get("reached",previous.get("position",0)), min(position,duration))
    data["progress"][key] = {"ranges":merged, "seconds":seconds, "position":round(min(position,duration),2),
                             "reached":high}
    if previous.get("marked"):
        data["progress"][key]["marked"] = previous["marked"]
    if saves:
        data["progress"][key]["saves"] = saves
    data["resume"] = key
    # New watch time is always a visit. So is playing a lesson again after watching another one:
    # it adds no time, but the course order follows visits. A seek has no played stretch of its
    # own, so it does not count. Nor does a save with no number: it cannot be told from a copy.
    # For a lecture the stretch must lie in a listed section, like the time it could earn.
    stretches = [[a, b] for a, b in ranges if b-a > .25]
    played = bool(save) and bool(section_seconds(lesson, stretches) > .25 if external(lesson) else stretches)
    last = next((e for e in reversed(data["activity"]) if e["type"] == "watch"), None)
    if seconds - previous.get("seconds",0) > 0.25 or played and (last or {}).get("lesson") != key:
        record_event(data,key,"watch",seconds,when=when)
    elif ((played or playing and save) and last and last["lesson"] == key
          and when is not None and data["signals"]):
        # Watched parts of the same lesson played again: no new visit and no new time, but the
        # learner was here now, and the course order counts time away from this moment.
        last["seen"] = int(when)
    return {"position":data["progress"][key]["position"],"seconds":seconds}


def record_event(data, lid, action, value, *, when=None):
    require(type(action) is str and action in EVENTS and numeric(value) and 0<=value<=length(lesson(lid))+.5)
    if data["signals"]:
        entry = {"lesson":lid,"type":action,"value":round(value,2)}
        if action == "watch" and when is not None:
            entry["when"] = int(when)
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


def wording(item):
    """Names the wording a learner answered: the question and its choices."""
    asked = [item.get("question"), item.get("choices")]
    return hashlib.sha256(json.dumps(asked, ensure_ascii=False).encode()).hexdigest()[:16]


def record_answer(data, lesson, correct, kind, *, topic=None, variant=0, when=None, choice=None, hint=False,
                  item=None, asked=None, took=None):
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
    if asked or item and choice is not None:
        # Which wording of the question this was, for the teacher's counts.
        entry["asked"]=asked or wording(item)
    if hint:
        entry["hint"]=True
    if took is not None and data["signals"]:
        # Seconds from the question being served to the answer arriving. Activity, like a replay.
        entry["took"]=took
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
        for a in data["attempts"]:
            a.pop("took", None)
        # An open question forgets when it was served, so switching back on cannot time it.
        for task in data["pending"].values():
            task.pop("shown", None)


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


def reused(lid):
    """A lecture section's one approved question also serves as its review."""
    return lid not in LESSONS


def due_first(data, answered, now, known, topics):
    """Due reviews with the likeliest miss first, when the learner allows their activity to be used.

    The schedule puts missed topics first, then the oldest. An estimate reorders within that: lowest
    chance of a right answer first, to the nearest tenth, and the schedule's order breaks a tie.
    One due review needs no order, so no estimate is made for it.
    """
    out = review.summary(answered,now,known,topics)
    out["estimated"] = bool(data["signals"]) and len(out["due"])>1
    if out["estimated"]:
        odds = answers.estimates(answered,[(r["lesson"],r["topic"]) for r in out["due"]],now,reused=reused)
        key = lambda r: (r["lesson"],r["topic"])
        out["due"].sort(key=lambda r: (topics.get(key(r),{}).get("correct",True), round(odds[key(r)],1)))
    return out


def helped(attempt):
    """Open-book practice is helped, and so is a next-day review answered after opening its hint."""
    return attempt["kind"]=="practice" or bool(attempt.get("hint"))


def tally(data, topics, lessons):
    """"With help" and "on your own", from the latest result per idea in the given lessons.

    Open-book practice is helped, and so is a next-day review answered after opening its hint.
    Entry questions and unhinted reviews are the learner's own. Every view uses this one count.
    """
    out = {k:{"passed":0,"total":0} for k in ("helped","own")}
    for (lid,_),a in topics.items():
        if lid in lessons:
            row = out["helped" if helped(a) else "own"]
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
        # A YouTube lecture adds where it plays from, who made it and which sections are finished.
        video = {"length":l["length"], "done":sections(data,l),
                 "source":{k:l["source"][k] for k in ("video","channel","title","language")}} if external(l) else {}
        # A library lecture plays from this app's own files.
        files = {} if lid in LESSONS else {
            "media":f"/lectures/{lid}/{l['media']}", "credit":l["credit"],
            "captions":{lang:f"/lectures/{lid}/{name}" for lang,name in l["captions"].items()}}
        return {"id":lid, "title":l["title"], "duration":l["duration"], **files,
                "chapters":[{k:ch[k] for k in ("start","end","text","title","visual")} for ch in l["chapters"]],
                "position":prog.get("position",0), "seconds":prog.get("seconds",0),
                "watched":watched(data,lid), "result":answer.get("correct"), "kind":answer.get("kind"),
                "reviewTopic":topic_of(answer) if answer and not answer["correct"] else None,
                "checks":[{"topic":topic, "correct":a["correct"], "kind":a["kind"], "helped":helped(a),
                           "single":bool(single(lid,topic)),
                           "canFinish":not a["correct"] and bool(finishable(data,lid,topic,single(lid,topic)))}
                          for (key,topic),a in topics.items() if key==lid], **video}
    courses=[]
    for c in CATALOG+extra:
        cid=c["id"]
        lessons=[public_lesson(l) for l in c["lessons"]]
        total=sum(l["duration"] for l in lessons)
        seen=sum(l["seconds"] for l in lessons)
        courses.append({"id":cid,"title":c["title"],"description":c["description"],
                        **({"credit":c["credit"]} if "credit" in c else {}),
                        "enrolled":cid in data["enrolled"],"lessons":lessons,
                        "duration":total,"viewed":min(100,int(100*seen/total)),
                        "reason":reason(c,ctx,catalog=CATALOG) if cid in picks else "",
                        **({} if cid in COURSES else {"kind":"lecture","source":c["source"]}),
                        **path(data,c,ctx)})
    order, scorer = nextstep.ranked(data, courses, now)
    at = time.time() if now is None else now
    return {"name":data["name"],"sample":data["sample"],"signals":data["signals"],
            # Rows saved before personas existed: a sample row was always Asha.
            "persona":data.get("persona","asha" if data["sample"] else ""),
            "personas":[{"id":k,"name":v["name"],"lang":v["lang"],"sample":True} for k,v in SAMPLES.items()],
            "summary":tally(data,topics,{l["id"] for c in courses if c["enrolled"] for l in c["lessons"]}),
            "lang":data.get("lang","en"),
            # A hidden course can outlive its catalogue, for example when lectures are switched off.
            "hidden":[cid for cid in data.get("hidden",[]) if any(c["id"]==cid for c in courses)],
            "review":due_first(data,answered,at,known,topics),
            "interests":data["interests"],"topics":TOPICS, "courses":courses,
            "resume":data.get("resume") if data.get("resume") in known else "","picks":picks,
            "nextCourses":order, "nextCoursesBy":scorer}
