"""Compare displayed bar lengths with the actual number of items sold."""
from .learner import require

# April, May, requested length multiple, position of the factual statement.
_CASES = ((90, 100, 2, 1), (72, 84, 3, 2), (36, 54, 2, 0),
          (120, 160, 3, 1), (44, 52, 2, 2), (60, 84, 3, 0))


def present(history, now):
    index = sum(row["kind"] == "experiment" for row in history) % len(_CASES)
    april, may, multiple, key = _CASES[index]
    choices = ["Sales doubled." if multiple == 2 else "Sales tripled.",
               f"The shop sold {may - april} fewer items."]
    choices.insert(key, f"The shop sold {may - april} more items.")
    return dict(id=f"bars-{index}", skill="baseline", april=april, may=may, multiple=multiple, choices=choices,
                hint="Subtract the axis start from each total to get the visible lengths. "
                     "Use the two totals to compare sales.")


def grade(task, answer):
    require(isinstance(answer, dict) and set(answer) == {"start", "choice"})
    start, choice = answer["start"], answer["choice"]
    april, may, multiple, key = _CASES[int(task["id"].split("-")[1])]
    require(type(start) is int and 0 <= start < april,
            f"Choose an axis start between 0 and {april - 1}.")
    require(type(choice) is int and 0 <= choice < 3, "Choose a statement about sales.")

    # Check visible lengths exactly. A rounded ratio can mask a near miss.
    drawn = may - start == multiple * (april - start)
    interpreted = choice == key
    lengths = f"Starting at {start} makes the bars {april - start} and {may - start} units long."
    fact = f"The shop sold {april} items in April and {may} in May, an increase of {may - april}."
    if drawn:
        lead = "Both parts are right." if interpreted else "The chart fits. Check the sales figures again."
    else:
        target = april - (may - april) // (multiple - 1)
        lead = "You read the sales correctly." if interpreted else "Look at the lengths and the totals separately."
        lengths += f" Start at {target} for lengths of {april - target} and {may - target}."
    tag = {
        (True, True): "matched", (True, False): "sales",
        (False, True): "axis", (False, False): "both",
    }[drawn, interpreted]
    return dict(correct=drawn and interpreted, skill="baseline", tag=tag,
                feedback=f"{lead} {lengths} {fact}")
