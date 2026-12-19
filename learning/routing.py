"""Translate the live catalogue and millisecond playback records for the ranking engine.

Course subject tags describe interests. Only an available lesson can teach a prerequisite.
The same coverage decision is used for scheduling, recommendations and the dashboard.
"""
from __future__ import annotations

import math

from . import recommend as engine
from . import suggestions


def covered(seconds,duration):
    """Compare integers at the precision at which playback intervals are saved."""
    if not (math.isfinite(seconds) and math.isfinite(duration) and duration>0):
        return False
    milliseconds=round(duration*1000)
    return milliseconds>0 and round(seconds*1000)*10>=9*milliseconds


def _evidence(state,courses):
    """Adjust only the copy given to the engine at exact floating-point boundaries."""
    state=engine._dict(state)
    progress={}
    index=engine._index(courses)
    for lid,record in engine._dict(state.get("progress")).items():
        if lid not in index or not isinstance(record,dict):
            continue
        seconds=record.get("seconds",0)
        if type(seconds) not in (int,float):
            continue
        duration=engine._duration(index[lid])
        threshold=engine.WATCHED*duration
        if covered(seconds,duration):
            seconds=max(seconds,threshold)
        elif seconds>=threshold:
            seconds=math.nextafter(threshold,0.)
        progress[lid]=dict(record,seconds=seconds)
    return dict(state,progress=progress)


def _active(course):
    lessons=[l for l in engine._lessons(course) if engine._available(l) and engine._duration(l)>0]
    return dict(course,lessons=lessons)


def _visible(catalog,state):
    hidden=set(engine._strs(engine._dict(state).get("hidden")))
    courses=[_active(c) for c in engine._list(catalog)
             if isinstance(c,dict) and c.get("id") not in hidden and engine._available(c)]
    courses=[c for c in courses if c["lessons"]]
    # The ranker also uses subjects when scoring routes to a goal. Don't give a
    # survey the ability to unlock a skill just because it shares the same tag.
    required={s for c in courses for s in engine._external_requires(c)}
    for c in courses:
        taught={l.get("skill") for l in c["lessons"]}
        tags=engine._strs(c.get("skills"))
        c["skills"]=[s for s in tags if s not in required or s in taught]
    return courses


def recommend(catalog,state,k=3):
    courses=_visible(catalog,state)
    return suggestions.recommend(courses,_evidence(state,courses),k)


def reason(course,state,*,catalog=None):
    pool=engine._list(catalog)
    if not any(c.get("id")==course.get("id") for c in pool if isinstance(c,dict)):
        pool=pool+[course]
    courses=_visible(pool,state)
    active=next((c for c in courses if c.get("id")==course.get("id")),None)
    if active is None:
        return ""
    return engine.reason(active,_evidence(state,courses),catalog=courses)


def plan(course,state,budget=None,*,catalog=None):
    # A learner can still open and plan a course they chose to hide from suggestions.
    sources=engine._list(catalog)+[course]
    return engine.plan(course,_evidence(state,sources),budget,catalog=catalog)
