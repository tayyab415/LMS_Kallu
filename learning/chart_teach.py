"""Check a structured explanation about change over time. No free text is sent."""
from .learner import require

# Sometimes the final step agrees with the overall direction by chance.
# The learner still needs the endpoints to support that conclusion.
_CASES = (
    ("Library visits", (12, 16, 22, 17)),
    ("Bikes rented", (30, 22, 14, 19)),
    ("Tickets sold", (24, 28, 34, 24)),
    ("Parcels sent", (18, 12, 20, 26)),
    ("Calls answered", (32, 36, 29, 22)),
    ("Books returned", (20, 23, 13, 20)),
)


def present(history, now):
    index = sum(row["kind"] == "teach" for row in history) % len(_CASES)
    subject, values = _CASES[index]
    return {
        "id": f"teach-{index}", "skill": "trend", "subject": subject, "values": list(values),
        "hint": "Cover the middle two points. Compare Thursday with Monday.",
    }


def grade(task, answer):
    require(type(answer) is dict and set(answer) == {"claim", "evidence", "change"})
    claim, evidence, amount = answer["claim"], answer["evidence"], answer["change"]
    require(claim in ("rose", "fell", "held", "unsure"))
    require(evidence in ("ends", "last", "range", "unsure"))
    require(amount is None or type(amount) is int and 0 <= amount <= 999)

    def result(correct, tag, feedback):
        return dict(correct=correct, tag=tag, skill="trend", feedback=feedback)

    if "unsure" in (claim, evidence) or amount is None:
        return result(None, "incomplete",
                      "Your explanation is still open. Try comparing the first day with the last day, "
                      "then give the size of the change.")

    first, _, previous, end = task["values"]
    delta = end - first
    key = "rose" if delta > 0 else "fell" if delta < 0 else "held"
    change = f"{key} by {abs(delta)}" if delta else "stayed the same"
    proof = f"The count went from {first} on Monday to {end} on Thursday. Overall it {change}."
    if evidence == "last":
        return result(False, "last_step",
                      f"From {previous} to {end} describes just the final day’s change. {proof}")
    if evidence == "range":
        return result(False, "range",
                      f"The highest and lowest counts tell us how far apart the extremes are. {proof}")
    if (claim == "held") != (amount == 0):
        return result(False, "inconsistent",
                      f"The direction and size of your change disagree. No change means zero. {proof}")
    if claim != key:
        return result(False, "direction", f"You picked the right days. Check which came first. {proof}")
    if amount != abs(delta):
        return result(False, "amount",
                      f"Your direction is right. Subtract the smaller count from the larger one. {proof}")
    reason = ("Mira got the direction right, but the last step alone cannot prove it."
              if delta * (end - previous) > 0 else
              "Your comparison explains how the last step can tell a different story.")
    return result(True, "explained", f"{proof} {reason}")
