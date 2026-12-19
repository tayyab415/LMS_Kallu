"""Simple baselines. Each returns a System with contract-shaped functions.

The popularity baselines see enrolment counts from the split's observed
histories, which a real candidate cannot. That makes them a hard bar.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, Optional


@dataclass
class System:
    name: str
    kind: str                       # candidate | baseline | smoke | ceiling
    recommend: Optional[Callable] = None
    plan: Optional[Callable] = None
    reason: Optional[Callable] = None
    truth_aware: bool = False       # ceiling only: functions receive the learner record
    pass_catalog: bool = False      # opt-in: also pass catalog= to plan and reason
    source: dict = field(default_factory=dict)


def _open(catalog, state):
    enrolled = set(state.get("enrolled") or [])
    return [c for c in catalog if c["id"] not in enrolled]


def _rank(catalog, state, k, score):
    opens = _open(catalog, state)
    order = sorted(range(len(opens)), key=lambda i: (-score(opens[i]), i))
    return [opens[i]["id"] for i in order[:k]]


def _req_skills(course):
    return {r for l in course["lessons"] for r in l["requires"]}


def rec_order(catalog, state, k=3):
    return [c["id"] for c in _open(catalog, state)][:k]


def make_rec_popularity(counts):
    def rec(catalog, state, k=3):
        return _rank(catalog, state, k, lambda c: counts.get(c["id"], 0))
    return rec


def rec_interest(catalog, state, k=3):
    """Direct interest matches, then skills that share a course with an interest."""
    ints = set(state.get("interests") or [])
    near = {s for c in catalog if set(c["skills"]) & ints for s in c["skills"]} - ints

    def score(c):
        sk = set(c["skills"])
        return (len(sk & ints) + 0.5 * len(_req_skills(c) & ints)
                + 0.5 * len(sk & near) / max(1, len(sk)))
    return _rank(catalog, state, k, score)


def _recent_skills(catalog, state, decay=0.9):
    skill_of = {l["id"]: l["skill"] for c in catalog for l in c["lessons"]}
    w = {}
    events = [(e.get("lesson"), 1.0) for e in state.get("activity") or []]
    events += [(a.get("lesson"), 1.0) for a in state.get("attempts") or []]
    for i, (lid, _) in enumerate(reversed(events)):
        s = skill_of.get(lid)
        if s:
            w[s] = w.get(s, 0.0) + decay ** i
    return w


def rec_recency(catalog, state, k=3):
    w = _recent_skills(catalog, state)
    return _rank(catalog, state, k,
                 lambda c: sum(w.get(s, 0) for s in c["skills"]) + sum(w.get(s, 0) for s in _req_skills(c)))


def make_rec_hybrid(counts):
    def rec(catalog, state, k=3):
        ints = set(state.get("interests") or [])
        w = _recent_skills(catalog, state)
        tot = sum(w.values()) or 1.0
        def score(c):
            i = len(set(c["skills"]) & ints) / max(1, len(c["skills"]))
            r = (sum(w.get(s, 0) for s in c["skills"]) + sum(w.get(s, 0) for s in _req_skills(c))) / tot
            return i + r + 0.15 * math.log1p(counts.get(c["id"], 0))
        return _rank(catalog, state, k, score)
    return rec


# ---- plans ------------------------------------------------------------------
def _plan_fill(course, state, budget, skip_verified):
    prog = state.get("progress") or {}
    latest = {}
    for a in state.get("attempts") or []:
        latest[a["skill"]] = a
    watched = {l["id"] for l in course["lessons"]
               if (prog.get(l["id"]) or {}).get("seconds", 0) >= 0.9 * l["duration"]}
    known = {l["skill"] for l in course["lessons"] if l["id"] in watched}

    def ok(skill):
        return latest[skill]["correct"] if skill in latest else skill in known

    out, used, have = [], 0, set()
    for l in course["lessons"]:
        gap = l["skill"] in latest and not latest[l["skill"]]["correct"]
        if l["id"] in watched and not gap:
            continue
        a = latest.get(l["skill"])
        if skip_verified and a and a["correct"] and a.get("kind") in ("diagnostic", "independent"):
            continue
        if not all(ok(r) or r in have for r in l["requires"]):
            continue
        if budget is not None and used + l["duration"] > budget:
            continue
        out.append(l["id"])
        used += l["duration"]
        have.add(l["skill"])
    return out


def plan_order_fill(course, state, budget=None):
    return _plan_fill(course, state, budget, skip_verified=False)


def plan_order_fill_verified(course, state, budget=None):
    return _plan_fill(course, state, budget, skip_verified=True)


def baseline_systems(counts):
    return [
        System("order", "baseline", recommend=rec_order),
        System("popularity", "baseline", recommend=make_rec_popularity(counts)),
        System("interest", "baseline", recommend=rec_interest),
        System("recency", "baseline", recommend=rec_recency),
        System("hybrid", "baseline", recommend=make_rec_hybrid(counts)),
        System("order_fill", "baseline", plan=plan_order_fill),
        System("order_fill_verified", "baseline", plan=plan_order_fill_verified),
    ]


def ceiling_system(world):
    """Uses hidden truth. Shows headroom only; never a target to copy."""
    from .rules import truth_plan
    all_lessons = [l for c in world.catalog for l in c["lessons"]]

    def rec(learner, k=3):
        exp = learner["expected"]
        return sorted(exp, key=lambda c: -exp[c])[:k]

    def plan(learner, course, state, budget):
        return truth_plan(course, state, budget, set(learner["mastered"]), all_lessons)
    return System("ceiling", "ceiling", recommend=rec, plan=plan, truth_aware=True)
