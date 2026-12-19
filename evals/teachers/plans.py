"""Rehearse the product's route and interest choices on three contrasting modules."""
from __future__ import annotations

import argparse
from collections import Counter
import copy
import json
from pathlib import Path

from .corpus import catalog
from evals.recs.rules import check_plan, seek_perturb


def scenarios(course, target):
    """Use only public lesson features and explicit learner events. Each skill is unique."""
    key = target["id"]
    seconds = target["duration"]
    earlier = course["lessons"][:course["lessons"].index(target)]
    foundations = [l for l in earlier if l["skill"] in target["requires"]]

    def attempt(lesson, correct=True, kind="diagnostic"):
        return dict(lesson=lesson["id"], skill=lesson["skill"], kind=kind, correct=correct)

    def played(lesson, fraction=1):
        return {lesson["id"]: {"seconds": fraction * lesson["duration"], "position": fraction * lesson["duration"]}}

    support = [{"type": action, "lesson": key, "value": seconds * .4}
               for action in ("replay", "transcript", "explain", "help")]
    seen = [attempt(l) for l in foundations]
    yield "new", {}
    yield "half_seen", {"progress": played(target, .5)}
    yield "support", {"activity": support * 5}
    yield "entry_correct", {"attempts": [attempt(target)]}
    yield "open_book", {"attempts": [attempt(target, True, "practice")]}
    yield "seen", {"progress": played(target, .92)}
    yield "miss_after_watch", {"attempts": seen + [attempt(target, False, "practice")],
                               "progress": played(target)}
    yield "correct_then_miss", {"attempts": seen + [attempt(target), attempt(target, False, "practice")]}
    yield "recovered", {"attempts": [attempt(target, False, "practice"), attempt(target, True, "independent")]}


def assess(engine, courses=None):
    courses = courses or catalog()
    lessons = [l for c in courses for l in c["lessons"]]
    groups = {}
    for course in courses:
        stats, issues = Counter(), []
        for target in course["lessons"]:
            lid, seconds = target["id"], target["duration"]
            # Reverse the candidates to expose an accidental preference for list order.
            for order in (courses, courses[::-1]):
                explicit = {"interests":[target["skill"]]}
                pick = engine.recommend(order, explicit, k=1)
                stats["interests"] += 1
                if pick != [course["id"]]:
                    stats["wrong_series"] += 1
                    issues.append(dict(lesson=lid, test="explicit interest", result=pick))
            for label, learner in scenarios(course, target):
                learner["enrolled"] = [course["id"]]
                for budget in dict.fromkeys([None, 0, seconds-1, seconds, 1800]):
                    stats["scenarios"] += 1
                    state = copy.deepcopy(learner)
                    route = engine.plan(course, state, budget, catalog=courses)
                    faults, warnings, valid = check_plan(course, learner, budget, route, lessons)
                    noisy = seek_perturb(course, learner)
                    if engine.plan(course, noisy, budget, catalog=courses) != route:
                        faults.append(("seek_changed_plan", lid))
                    if state != learner:
                        faults.append(("changed_record", lid))
                    if label in ("entry_correct", "recovered") and lid in valid:
                        faults.append(("repeated_verified", lid))
                    if label in ("miss_after_watch", "correct_then_miss") and (budget is None or budget >= seconds):
                        stats["possible_reviews"] += 1
                        if lid not in valid:
                            faults.append(("missed_review", lid))
                    if label in ("new", "half_seen", "support", "open_book") and budget is None and lid not in valid:
                        faults.append(("omitted_unverified", lid))
                    if label in ("half_seen", "support"):
                        cold = engine.plan(course, {"enrolled": [course["id"]]}, budget, catalog=courses)
                        if route != cold:
                            faults.append(("false_credit", lid))
                    if faults or warnings:
                        stats["scenarios_with_issues"] += 1
                        stats.update({code for code, _ in faults+warnings})
                        issues.append(dict(lesson=lid, test=label, budget=budget, route=route,
                                           faults=faults, warnings=warnings))
        groups[course["id"]] = dict(counts=dict(stats), issues=issues)
    return groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    from evals.baselines import initial
    from learning import recommend
    result = {label: assess(system) for label, system in (("initial", initial), ("product", recommend))}
    with args.output.open("x") as file:
        json.dump(result, file, indent=2)
        file.write("\n")
    for label, groups in result.items():
        print(label, {k:v["counts"] for k, v in groups.items()})
    if any(g["issues"] for g in result["product"].values()):
        raise SystemExit("Inspect the reported scenarios")


if __name__ == "__main__":
    main()
