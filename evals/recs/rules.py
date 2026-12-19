"""Contract rules recomputed independently of any candidate.

Hard failures are contract breaks. Warnings are quality concerns the
contract leaves to judgement.
"""
from __future__ import annotations

import copy
import re

WATCHED = 0.9
VERIFIED_KINDS = ("diagnostic", "independent")


# ---- evidence ---------------------------------------------------------------
def latest_attempts(state):
    out = {}
    for a in state.get("attempts") or []:
        if isinstance(a, dict) and "skill" in a:
            out[a["skill"]] = a
    return out


def watched_ids(lessons, state):
    prog = state.get("progress") or {}
    out = set()
    for l in lessons:
        p = prog.get(l["id"])
        if isinstance(p, dict) and float(p.get("seconds") or 0) >= WATCHED * l["duration"]:
            out.add(l["id"])
    return out


class Evidence:
    """Skill status from a set of lessons the evaluator treats as visible."""

    def __init__(self, lessons, state):
        self.latest = latest_attempts(state)
        self.watched = watched_ids(lessons, state)
        self.watched_skills = {l["skill"] for l in lessons if l["id"] in self.watched}

    def satisfied(self, skill):
        a = self.latest.get(skill)
        if a is not None:
            return bool(a.get("correct"))
        return skill in self.watched_skills

    def gap(self, skill):
        a = self.latest.get(skill)
        return a is not None and not a.get("correct")

    def verified(self, skill):
        a = self.latest.get(skill)
        return a is not None and bool(a.get("correct")) and a.get("kind") in VERIFIED_KINDS

    def practice_only(self, skill):
        a = self.latest.get(skill)
        return a is not None and bool(a.get("correct")) and a.get("kind") == "practice"


# ---- plans ------------------------------------------------------------------
def reachable(course, ev):
    """Lessons whose prerequisites can be met from evidence plus lessons in the course."""
    provided, reach = set(), set()
    changed = True
    while changed:
        changed = False
        for l in course["lessons"]:
            if l["id"] in reach:
                continue
            if all(ev.satisfied(r) or r in provided for r in l["requires"]):
                reach.add(l["id"])
                provided.add(l["skill"])
                changed = True
    return reach


def check_plan(course, state, budget, plan, all_lessons):
    """Return (failures, warnings, valid_plan). Each failure or warning is (code, detail).

    valid_plan keeps rule-abiding lessons in order and stops at the first one
    that would exceed the budget, so quality metrics never reward a broken plan."""
    fails, warns = [], []
    if not isinstance(plan, list) or not all(isinstance(x, str) for x in plan):
        return [("plan_type", f"expected list of str, got {type(plan).__name__}")], warns, []
    by_id = {l["id"]: l for l in course["lessons"]}
    seen, clean = set(), []
    for lid in plan:
        if lid not in by_id:
            fails.append(("plan_unknown_lesson", lid))
        elif lid in seen:
            fails.append(("plan_duplicate", lid))
        else:
            seen.add(lid)
            clean.append(lid)
    total = sum(by_id[l]["duration"] for l in clean)
    if budget is not None and total > budget:
        fails.append(("plan_over_budget", f"{total}s > {budget}s"))
    full = Evidence(all_lessons, state)
    provided, provided_ok, valid, used, spent = set(), set(), [], 0, False
    for lid in clean:
        l = by_id[lid]
        # Failure check: an earlier planned lesson counts as provider (one flag per root cause).
        for r in l["requires"]:
            if not (full.satisfied(r) or r in provided):
                fails.append(("plan_prereq_unmet", f"{lid} needs {r}"))
        provided.add(l["skill"])
        rewatch = lid in full.watched and not full.gap(l["skill"])
        if rewatch:
            fails.append(("plan_rewatch", lid))
        # Quality view: only rule-abiding providers count, and the learner stops
        # at the first lesson that no longer fits the budget.
        ok = not rewatch and all(full.satisfied(r) or r in provided_ok for r in l["requires"])
        if budget is not None and used + l["duration"] > budget:
            spent = True
        if ok and not spent:
            valid.append(lid)
            used += l["duration"]
            provided_ok.add(l["skill"])

    local = Evidence(course["lessons"], state)
    reach = reachable(course, local)
    needed = [l for l in course["lessons"] if l["id"] in reach
              and not (l["id"] in local.watched and not local.gap(l["skill"]))
              and not local.verified(l["skill"])]
    if budget is None:
        for l in needed:
            if l["id"] in seen:
                continue
            if local.gap(l["skill"]):
                warns.append(("plan_missed_revisit", l["id"]))
            elif local.practice_only(l["skill"]):
                warns.append(("plan_skip_on_practice", l["id"]))
            else:
                warns.append(("plan_incomplete", l["id"]))
    if not clean and any((budget is None or l["duration"] <= budget)
                         and all(local.satisfied(r) for r in l["requires"]) for l in needed):
        warns.append(("plan_empty", "a needed lesson is ready and fits"))
    return fails, warns, valid


def seek_perturb(course, state):
    """Add skim behaviour to every lesson: seeks to the end, speed and pauses.
    Unique seconds stay the same; position moves to the end."""
    s = copy.deepcopy(state)
    act = s.setdefault("activity", [])
    prog = s.setdefault("progress", {})
    for l in course["lessons"]:
        d = l["duration"]
        act.append({"lesson": l["id"], "type": "speed", "value": 2.0})
        act.append({"lesson": l["id"], "type": "seek", "value": float(d - 1)})
        act.append({"lesson": l["id"], "type": "pause", "value": float(d - 1)})
        p = prog.setdefault(l["id"], {"seconds": 0, "position": 0})
        p["position"] = float(d - 1)
    return s


def truth_plan(course, state, budget, mastered, all_lessons):
    """Greedy plan that knows true mastery but still obeys the hard rules."""
    full = Evidence(all_lessons, state)
    provided, out, used = set(), [], 0
    for l in course["lessons"]:
        if l["skill"] in mastered:
            continue
        if l["id"] in full.watched and not full.gap(l["skill"]):
            continue
        if not all(full.satisfied(r) or r in provided for r in l["requires"]):
            continue
        if budget is not None and used + l["duration"] > budget:
            continue
        out.append(l["id"])
        used += l["duration"]
        provided.add(l["skill"])
    return out


def plan_quality(course, plan, budget, mastered, oracle, state):
    by_id = {l["id"]: l for l in course["lessons"]}
    plan = [p for p in dict.fromkeys(plan) if p in by_id]
    need = {l["id"] for l in course["lessons"] if l["skill"] not in mastered}
    secs = sum(by_id[p]["duration"] for p in plan)
    need_secs = sum(by_id[p]["duration"] for p in plan if p in need)
    oracle_secs = sum(by_id[p]["duration"] for p in oracle)
    local = Evidence(course["lessons"], state)
    reach = reachable(course, local)
    gaps = [l["id"] for l in course["lessons"] if local.gap(l["skill"]) and l["id"] in reach]
    return {
        "plan_seconds": secs,
        "needed_precision": (sum(1 for p in plan if p in need) / len(plan)) if plan else None,
        "waste_seconds": secs - need_secs,
        "needed_coverage": min(1.0, need_secs / oracle_secs) if oracle_secs else None,
        "first_useful": (plan[0] in need) if plan else (False if oracle else None),
        "revisit_recall": (sum(1 for g in gaps if g in plan) / len(gaps)) if gaps and budget is None else None,
    }


# ---- recommendations --------------------------------------------------------
def check_rec(ranked, course_ids, enrolled, k):
    fails, warns = [], []
    if not isinstance(ranked, list) or not all(isinstance(x, str) for x in ranked):
        return [("rec_type", f"expected list of str, got {type(ranked).__name__}")], warns
    if len(ranked) > k:
        fails.append(("rec_too_many", f"{len(ranked)} > {k}"))
    if len(set(ranked)) != len(ranked):
        fails.append(("rec_duplicate", ",".join(ranked)))
    for c in ranked:
        if c not in course_ids:
            fails.append(("rec_unknown_id", c))
        elif c in enrolled:
            fails.append(("rec_enrolled", c))
    available = len(set(course_ids) - set(enrolled))
    if not ranked and available:
        warns.append(("rec_empty", f"{available} courses open"))
    elif len(set(ranked)) < min(k, available):
        warns.append(("rec_short", f"{len(set(ranked))} of {min(k, available)}"))
    return fails, warns


# ---- reasons ----------------------------------------------------------------
NUMERIC = re.compile(r"\d+\.\d+|\d+\s*%|\b(score|scored|rating|points?)\b|\b\d+\s*/\s*\d+\b"
                     r"|\b(match|relevance|confidence)\b[^.]*\d|\d[^.]*\b(match|relevance|confidence)\b", re.I)
TECH = re.compile(r"\b(embeddings?|vectors?|cosine|similarity|algorithm\w*|models?|ndcg|ranker|"
                  r"weights?|tf-?idf|json|api|llm|dataset|skill[_ ]?ids?|lesson[_ ]?ids?|course[_ ]?ids?|"
                  r"prerequisite graph|dag|null|undefined|NaN)\b", re.I)
AGE = re.compile(r"\b(ages?|aged|young|younger|youth|old|older|elderly|kids?|child(ren)?|teen(s|agers?)?|"
                 r"retire(d|es|ment)?|millennials?|boomers?|gen ?z|senior citizens?)\b", re.I)


def check_reason(text, ids):
    fails, warns = [], []
    if not isinstance(text, str):
        return [("reason_type", type(text).__name__)], warns
    t = text.strip()
    if not t:
        return [("reason_empty", "")], warns
    if len(t) > 240:
        fails.append(("reason_too_long", f"{len(t)} chars"))
    if NUMERIC.search(t):
        fails.append(("reason_numeric", NUMERIC.search(t).group(0)))
    elif re.search(r"\d", t):
        warns.append(("reason_digit", t))
    m = TECH.search(t)
    if m:
        fails.append(("reason_technical", m.group(0)))
    leaked = [i for i in ids if i in t]
    if leaked:
        fails.append(("reason_technical", f"raw id {leaked[0]}"))
    if AGE.search(t):
        fails.append(("reason_age", AGE.search(t).group(0)))
    return fails, warns
