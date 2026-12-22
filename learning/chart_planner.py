"""Plan Reading charts from the time available *now*.

A chapter costs the seconds from its first missing frame to its last missing
frame at 1x, rounded up. That includes any previously seen island in between
because each link plays one continuous segment. Practice costs are estimates.
The weights below are editorial priorities for this course, not learner scores.
"""
from dataclasses import dataclass
from math import ceil

from .learner import COURSES, checks, require


# In teaching order. Prefer the foundation, then rates, then trends.
_ACTIVITIES = {
    "baseline": ("experiment", "Change the starting line", 30, 5),
    "rates": ("diagnosis", "Compare totals and rates", 40, 4),
    "trend": ("teach", "Explain a trend", 45, 3),
}


@dataclass
class _Option:
    key: str
    needs: set
    value: int
    step: dict
    urgency: int = 0


def _missing(chapter, ranges):
    # save_view stores sorted, merged intervals to millisecond precision.
    start, end = chapter["start"], chapter["end"]
    for a, b in ranges:
        if a <= start < b:
            start = b
        if a < end <= b:
            end = a
    return start, end


def _options(data, history):
    latest = {row["skill"]: row for row in history}
    answers = checks(data)
    required = {}
    for lesson in COURSES["data"]["lessons"]:
        skill = lesson["skill"]
        kind, title, seconds, value = _ACTIVITIES[skill]
        row = latest.get(skill, {})
        current = {i: a for (lid, i), a in answers.items() if lid == lesson["id"]}
        missed = any(not a["correct"] for a in current.values())
        passed = any(a["kind"] == "diagnostic" and a["correct"] for a in current.values())
        helped = row.get("helped") if row else any(a.get("hint") for a in current.values())
        retry = missed or bool(row and row["correct"] is not True)
        ready = not retry and (passed or row.get("correct") is True)
        bonus = 12 if retry else 6 if helped else 0
        needs = set().union(*(required[r] for r in lesson["requires"]))
        ranges = data["progress"].get(lesson["id"], {}).get("ranges", [])
        for i, chapter in enumerate(lesson["chapters"]):
            if ready or current.get(i, {}).get("correct"):
                continue
            start, end = _missing(chapter, ranges)
            if start >= end:
                continue
            key = f"{skill}.{i}"
            reason = ("Revisit an idea you missed." if i in current else
                      "Finish this section." if start > chapter["start"] else
                      "Start with the scale before comparing rates." if skill == "baseline" else
                      "Cover this part before the exercise.")
            step = dict(label=chapter["title"], reason=reason, seconds=ceil(round(end-start, 3)),
                        start=start, end=end, href=f"#watch/{skill}/{i}/{start}/{end}")
            yield _Option(key, needs, value + bonus, step, bonus)
            needs = {key}
        required[skill] = needs
        if retry or helped or not row:
            reason = ("Try another case after a difficult check." if retry else
                      "Try a new example after using a hint." if helped else
                      "Put the idea to work.")
            yield _Option(kind, needs, 3*value + 1 + bonus,
                          dict(label=title, reason=reason, seconds=seconds, href=f"#charts/{kind}"), bonus)

    last = next((r for r in reversed(history) if r["kind"] == "mission"), None)
    if not last or not last["correct"] or last["helped"]:
        yield _Option("mission", required["rates"] | required["trend"], 22,
                      dict(label="Check a report", reason="Use both rates and trends in a decision.",
                           seconds=75, href="#charts/mission"))


def _choose(options, budget):
    """Search feasible prefixes. At most 4³ chapter prefixes × 2⁴ activity sets."""
    best = (0, 0)
    selected = set()

    def visit(index, chosen, score, spent):
        nonlocal best, selected
        if index == len(options):
            if (score, -spent) > best:
                best, selected = (score, -spent), chosen
            return
        item = options[index]
        cost = item.step["seconds"]
        if cost + spent <= budget and item.needs <= chosen:
            visit(index+1, chosen | {item.key}, score + item.value, spent + cost)
        visit(index+1, chosen, score, spent)

    visit(0, set(), 0, 0)
    # Move a missed topic and all its prerequisites to the front. Stable
    # sorting preserves the teaching order within each priority group.
    route = [item for item in options if item.key in selected]
    priority = {item.key: item.urgency for item in route}
    for item in reversed(route):
        for parent in item.needs:
            priority[parent] = max(priority[parent], priority[item.key])
    route.sort(key=lambda item: -priority[item.key])
    return [item.step for item in route]


def plan(data, history, budget):
    """Return an optional route. Nothing here changes grades or viewing records."""
    require(type(budget) is int and 0 <= budget <= 86400, "Choose a time within one day.")
    steps = _choose(list(_options(data, history)), budget)
    return dict(steps=steps, remaining=budget-sum(s["seconds"] for s in steps))
