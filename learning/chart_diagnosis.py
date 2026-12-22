"""Probe whether a learner chooses totals or shares for a particular decision."""
from .learner import require

# Each pair gives (attended, booked). The larger crowd has the lower rate.
_SESSIONS = (
    ((8, 10), (12, 20)),
    ((15, 30), (9, 10)),
    ((24, 40), (35, 70)),
    ((30, 50), (16, 20)),
)
_NAMES = ("Morning", "Evening")
_UNSURE = "I'm not sure yet"


def _question(rows, prompt, choices):
    return dict(rows=rows, prompt=prompt, choices=[*choices, _UNSURE])


def _higher_rate(rows):
    (a, b), (c, d) = rows
    return 0 if a * d > c * b else 1


def present(history, now):
    i = sum(row["kind"] == "diagnosis" for row in history) % len(_SESSIONS)
    rows = _SESSIONS[i]
    higher = _higher_rate(rows)
    first = _question(rows, "Which session had the higher attendance rate?", _NAMES)
    # A correct initial answer gets a change of goal. A possible count error
    # gets an equality test. An uncertain learner gets a simpler comparison.
    badges = _question(rows, "Everyone who attended gets one badge. Which session needs more badges?",
                       [*_NAMES, "They need the same number"])
    n = i + 5
    equal = ((2*n, 4*n), (n, 2*n))
    if higher == 1:
        equal = equal[::-1]
    tie = _question(equal, "On another day, which session had the higher attendance rate?",
                    [*_NAMES, "Both rates were equal"])
    simple = _question(((n, 2*n), (n, 4*n)),
                       "The same number came to both sessions. Which had the higher attendance rate?",
                       ["Morning", "Evening", "Both rates were equal"])
    probes = [tie, tie, simple]
    probes[higher] = badges
    return dict(id=f"attendance-{i}", skill="rates", first=first, probes=probes,
                hint="For a rate, divide the number who came by the number who booked. "
                     "For supplies, count how many people need them.")


def grade(task, answer):
    require(type(answer) is dict and set(answer) == {"first", "second"})
    first, second = answer["first"], answer["second"]
    require(type(first) is int and 0 <= first < len(task["first"]["choices"]))
    probe = task["probes"][first]
    require(type(second) is int and 0 <= second < len(probe["choices"]))

    def result(correct, tag, feedback):
        return dict(correct=correct, tag=tag, feedback=feedback, skill="rates")

    rows = task["first"]["rows"]
    higher = _higher_rate(rows)
    crowd = 1 - higher
    a, b = rows[higher]
    c, d = rows[crowd]
    rates = (f"{_NAMES[higher]} had {a} of {b} attend ({100*a//b}%). "
             f"{_NAMES[crowd]} had {c} of {d} ({100*c//d}%). ")
    unsure = second == len(probe["choices"]) - 1
    if first == 2:
        n = probe["rows"][0][0]
        return result(None, "unsure",
                      ("You found the higher rate. " if second == 0 else "Compare the sizes of the groups. ")
                      + f"Half of the morning group came ({n} of {2*n}). A quarter of the evening group came ({n} of {4*n}). "
                      "Try the two questions again with fresh numbers.")
    if first == higher:
        note = f"{_NAMES[crowd]} needs {c} badges, one for each person who came."
        if unsure:
            return result(None, "unsure", rates + note)
        if second == crowd:
            return result(True, "distinguished", rates + note)
        return result(False, "badge_count", rates + "You found the higher rate. Count people for badges. " + note)

    (x, y), (p, q) = probe["rows"]
    halves = f"On the second day, {x} of {y} and {p} of {q} both mean half."
    if unsure:
        return result(None, "unsure", rates + halves + " Compare each count with its own group size.")
    if second == higher:
        return result(False, "count_for_rate",
                      "You chose the larger crowd twice. Divide attendance by bookings for each session. "
                      + rates + halves)
    if second != 2:
        return result(False, "unequal_rates",
                      rates + halves + " Try writing each fraction as a percentage before comparing.")
    return result(None, "mixed",
                  "You spotted the equal rates on the second day. The first choice could be a slip. "
                  + rates + "Try a fresh comparison to check.")
