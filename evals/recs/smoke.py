"""Smoke candidates: one reasonable reference and deliberately broken variants.

Each broken candidate must trip its expected failure code. If it does not,
the evaluator is blind to that bug.
"""
from __future__ import annotations

import random

from .baselines import (System, make_rec_hybrid, plan_order_fill_verified, rec_interest,
                        rec_order)


def _reason_ok(course, state):
    if set(course.get("skills", [])) & set(state.get("interests") or []):
        return f"Covers topics you said you want to learn, starting with {course['lessons'][0]['title'].lower()}."
    return f"A good next step: {course['title']}."


def _rec_enrolled(catalog, state, k=3):
    enrolled = list(state.get("enrolled") or [])
    return (enrolled + rec_order(catalog, state, k))[:k]


def _rec_junk(catalog, state, k=3):
    first = catalog[0]["id"]
    return [first, first, "c-doesnotexist", catalog[1]["id"], catalog[2]["id"]]


def _crash(*a, **kw):
    raise RuntimeError("smoke crash")


def _rec_nondet(catalog, state, k=3):
    ids = [c["id"] for c in catalog if c["id"] not in set(state.get("enrolled") or [])]
    random.SystemRandom().shuffle(ids)
    return ids[:k]


def _rec_mutator(catalog, state, k=3):
    out = rec_interest(catalog, state, k)
    state.setdefault("interests", []).append("s-mutated")
    catalog[0]["title"] = catalog[0]["title"]  # harmless; the state mutation is the bug
    return out


def _rec_wrong_type(catalog, state, k=3):
    return tuple(rec_order(catalog, state, k))


def _rec_random(seed):
    def rec(catalog, state, k=3):
        ids = [c["id"] for c in catalog if c["id"] not in set(state.get("enrolled") or [])]
        rng = random.Random(f"{seed}:{sorted(state.get('enrolled') or [])}:{len(state.get('activity') or [])}")
        rng.shuffle(ids)
        return ids[:k]
    return rec


def _plan_over_budget(course, state, budget=None):
    return plan_order_fill_verified(course, state, None)


def _plan_no_prereq(course, state, budget=None):
    prog = state.get("progress") or {}
    out, used = [], 0
    for l in course["lessons"]:
        if (prog.get(l["id"]) or {}).get("seconds", 0) >= 0.9 * l["duration"]:
            continue
        if budget is None or used + l["duration"] <= budget:
            out.append(l["id"])
            used += l["duration"]
    return out


def _plan_rewatch(course, state, budget=None):
    return [l["id"] for l in course["lessons"]]


def _plan_seek_trust(course, state, budget=None):
    """Treats a lesson as done when the playhead reached the end."""
    prog = state.get("progress") or {}
    s = dict(state)
    s["progress"] = {lid: {**p, "seconds": max(p.get("seconds", 0), p.get("position", 0))}
                     for lid, p in prog.items()}
    return plan_order_fill_verified(course, s, budget)


def _reason_bad(course, state):
    return f"Match score 0.87 from the embedding model for {course['id']}."


def _reason_age(course, state):
    return "Popular with young learners like you."


def smoke_systems(counts):
    hybrid = make_rec_hybrid(counts)

    def S(name, **kw):
        base = dict(recommend=hybrid, plan=plan_order_fill_verified, reason=_reason_ok)
        base.update(kw)
        return System(f"smoke:{name}", "smoke", **base)
    return {
        "reference": S("reference"),
        "random": S("random", recommend=_rec_random(1)),
        "enrolled": S("enrolled", recommend=_rec_enrolled),
        "junk": S("junk", recommend=_rec_junk),
        "crash": S("crash", recommend=_crash, plan=_crash, reason=_crash),
        "nondet": S("nondet", recommend=_rec_nondet),
        "mutator": S("mutator", recommend=_rec_mutator),
        "wrong_type": S("wrong_type", recommend=_rec_wrong_type),
        "over_budget": S("over_budget", plan=_plan_over_budget),
        "no_prereq": S("no_prereq", plan=_plan_no_prereq),
        "rewatch": S("rewatch", plan=_plan_rewatch),
        "seek_trust": S("seek_trust", plan=_plan_seek_trust),
        "bad_reason": S("bad_reason", reason=_reason_bad),
        "age_reason": S("age_reason", reason=_reason_age),
    }


# Hard failure codes each smoke candidate must trip. Empty = must pass clean.
EXPECTED = {
    "reference": set(),
    "random": set(),
    "enrolled": {"rec_enrolled"},
    "junk": {"rec_duplicate", "rec_unknown_id", "rec_too_many"},
    "crash": {"exception"},
    "nondet": {"nondeterministic"},
    "mutator": {"mutated_input"},
    "wrong_type": {"rec_type"},
    "over_budget": {"plan_over_budget"},
    "no_prereq": {"plan_prereq_unmet"},
    "rewatch": {"plan_rewatch"},
    "seek_trust": {"seek_invariance"},
    "bad_reason": {"reason_numeric", "reason_technical"},
    "age_reason": {"reason_age"},
}
