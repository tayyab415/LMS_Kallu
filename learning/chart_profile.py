"""Report the latest saved result per chart skill with its own hint evidence."""

SKILLS = ("baseline", "rates", "trend")


def _status(attempts):
    if not attempts:
        return "untested"
    last = attempts[-1]
    if last["correct"] is None:
        return "unscored"
    if not last["correct"]:
        return "revisit"
    if last["helped"] is None:
        return "unknown_help"
    return "hinted" if last["helped"] else "no_hint_recorded"


def summary(history):
    """Use submission order. A later retry never alters an earlier result."""
    groups = {skill: [] for skill in SKILLS}
    for row in history:
        skill = row.get("skill")
        if skill not in groups:
            continue
        # Missing evidence cannot certify an answer or the absence of help.
        correct, helped = row.get("correct"), row.get("helped")
        groups[skill].append({
            "kind": row["kind"],
            "correct": correct if type(correct) is bool else None,
            "helped": helped if type(helped) is bool else None,
        })
    return {"skills": [
        {"skill": skill, "status": _status(attempts), "attempts": attempts}
        for skill, attempts in groups.items()
    ]}
