"""Compare two training-centre reports and justify a grant decision."""
from .learner import require


# Each monthly cohort reports (finished, enrolled). All rates are whole percentages.
_REPORTS = (
    ("Pune", "Surat", ((18, 30), (36, 40), (32, 40)), ((30, 40), (32, 50), (51, 60))),
    ("Patna", "Kochi", ((24, 40), (27, 30), (32, 40)), ((12, 20), (18, 30), (28, 40))),
    ("Indore", "Jaipur", ((16, 20), (30, 40), (36, 40)), ((25, 50), (32, 40), (28, 40))),
    ("Mysuru", "Agra", ((24, 40), (32, 40), (42, 60)), ((18, 30), (21, 30), (27, 30))),
    ("Raipur", "Bhopal", ((20, 40), (27, 30), (28, 40)), ((14, 20), (18, 30), (45, 50))),
    ("Nashik", "Kota", ((16, 40), (30, 50), (28, 40)), ((30, 50), (35, 50), (42, 60))),
)
_MEASURES = ("finishers", "rate", "march")


def _amount(cohort, measure):
    finished, enrolled = cohort
    return 100 * finished // enrolled if measure == "rate" else finished


def _value(months, measure):
    end = _amount(months[-1], measure)
    return end if measure == "march" else end - _amount(months[0], measure)


def _comparison(rows, measure):
    a, b = [_value(row["months"], measure) for row in rows]
    x, y = [row["name"] for row in rows]
    if measure == "march":
        return f"March totals. {x} had {a} finishers and {y} had {b}."
    unit = "percentage points" if measure == "rate" else "finishers"
    return f"January to March. {x} gained {a} {unit} and {y} gained {b}."


def present(history, now):
    i = sum(row["kind"] == "mission" for row in history) % len(_REPORTS)
    x, y, a, b = _REPORTS[i]
    rows = [dict(name=x, months=a), dict(name=y, months=b)]
    # Vary the evidence order independently of the centre receiving the grant.
    order = _MEASURES[i % 3:] + _MEASURES[:i % 3]
    target = "rate" if i % 2 == 0 else "finishers"
    metric = "completion rate" if target == "rate" else "number of finishers"
    brief = f"Award a grant to the centre with the biggest rise in its {metric} from January to March."
    if target == "rate":
        brief += " Compare percentage points."
    return dict(id=f"grant-{i}", rows=rows, target=target, measures=order,
                skill="rates" if target == "rate" else "trend",
                brief=brief + " Split the grant if the gains are equal.",
                actions=[f"Fund {x}", f"Fund {y}", "Split equally"],
                reasons=[_comparison(rows, m) for m in order],
                hint="Subtract January from March for each centre. A rise from 40% to 55% is 15 percentage points.")


def grade(task, answer):
    require(isinstance(answer, dict) and set(answer) == {"action", "reason"}
            and all(type(v) is int and 0 <= v < 3 for v in answer.values()))
    measure = task["target"]
    a, b = [_value(row["months"], measure) for row in task["rows"]]
    winner = 2 if a == b else int(b > a)
    decision = answer["action"] == winner
    chosen = task["measures"][answer["reason"]]
    evidence = chosen == measure
    if decision and evidence:
        message, tag = "Your decision and evidence agree.", "supported"
    elif evidence:
        message, tag = "Your evidence is right. Check who gained more.", "allocation"
    elif chosen == "march":
        message, tag = "March alone cannot show a change since January.", "endpoint"
    else:
        message, tag = "A change in headcount and a change in share can point to different centres.", "units"
    if decision and not evidence:
        message = "Your allocation is right. " + message
    result = task["actions"][winner]
    return dict(correct=decision and evidence, tag=tag, skill=task["skill"],
                feedback=f"{message} {_comparison(task['rows'], measure)} {result}.")
