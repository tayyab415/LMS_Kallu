"""Run the predeclared offline audit. Use --rows for tab-separated evidence."""

from collections import Counter
import csv
from dataclasses import dataclass, replace
import json
from pathlib import Path
from random import Random
import sys

from .solve import Item, solve


CONTENT = Path(__file__).resolve().parents[2] / "content"
SEED = 20261218
# Fault family, edited field, old text, new text. No solution indices.
EDITS = {
    "S.aperture.1": ("stale key", "question", "f/5.6", "f/16"),
    "S.baseline.0": ("stale key", "question", "8", "6"),
    "S.baseline.1": ("none", "choice", "20%", "25%"),
    "S.bearing.1": ("stale key", "question", "anticlockwise", "clockwise"),
    "S.contours.1": ("multiple", "choice", "15 metres", "30.0 metres"),
    "S.mirror.1": ("none", "choice", "24° from the normal on the other", "24° from the normal on the same"),
    "S.mirror.2": ("multiple", "choice", "moves out to 80°", "moves in to 20.0°"),
    "S.rates.0": ("none", "question", "6 of 12", "5 of 12"),
    "S.rates.1": ("wrong key",),
    "S.scale.0": ("stale key", "question", "half a bar", "one bar"),
    "S.scale.1": ("multiple", "choice", "7 kilometres", "12 km"),
    "S.scale.2": ("none", "choice", "7 km", "7 metres"),
    "S.trend.0": ("multiple", "choice", "1 day", "7.0 days"),
    "S.trend.1": ("multiple", "choice", "−8", "+8"),
    "R.aperture.1": ("none", "choice", "f/8 is narrower", "f/8 is wider"),
    "R.baseline.0": ("wrong key",),
    "R.baseline.1": ("stale key", "question", "85 instead", "80 instead"),
    "R.bearing.1": ("multiple", "choice", "Half a turn", "Three quarter turns anticlockwise"),
    "R.bearing.2": ("wrong key",),
    "R.contours.1": ("stale key", "question", "downhill", "uphill"),
    "R.contours.2": ("wrong key",),
    "R.mirror.1": ("stale key", "question", "60°", "30°"),
    "R.rates.1": ("none", "choice", "60 percent", "6 percent"),
    "R.rotation.2": ("none", "choice", "thirty minutes", "three minutes"),
    "R.scale.0": ("stale key", "diagram", "2 km", "1 km"),
    "R.scale.1": ("multiple", "choice", "10 bars", "2.50 bars"),
    "R.shutter.1": ("wrong key",),
    "R.trend.0": ("none", "question", "10 and 30", "11 and 30"),
    "R.trend.1": ("multiple", "choice", "She should add them. The change is 41.",
                  "She subtracted the wrong way. It fell by 9.0."),
    "R.trend.2": ("wrong key",),
}


@dataclass(frozen=True)
class Trial:
    item: Item
    key: int
    fault: str = "original"


def originals():
    banks = {tag: json.loads((CONTENT / filename).read_text(encoding="utf-8"))
             for tag, filename in (("S", "study.json"), ("R", "recheck.json"))}
    catalog = json.loads((CONTENT / "catalog.json").read_text(encoding="utf-8"))
    scale, = (lesson for course in catalog for lesson in course["lessons"] if lesson["id"] == "scale")
    for template in EDITS:
        bank, topic = template.split(".", 1)
        record = banks[bank][topic + ".quiz"]
        diagram = scale["chapters"][0]["visual"] if template == "R.scale.0" else ""
        item = Item(template, record["question"], tuple(record["choices"]), diagram)
        key = record["answer"]
        if type(key) is not int or not 0 <= key < len(item.choices):
            raise ValueError(f"Invalid answer index on {template}")
        yield Trial(item, key)


def mutate(trial):
    item = trial.item
    fault, *edit = EDITS[item.template]
    if not edit:
        return Trial(item, (trial.key + 1) % len(item.choices), fault)
    field, before, after = edit
    texts = item.choices if field == "choice" else (getattr(item, field),)
    # Prefer a whole option. "1 day" also occurs inside "21 days".
    if texts.count(before) == 1:
        edited = tuple(after if s == before else s for s in texts)
    else:
        if sum(s.count(before) for s in texts) != 1:
            raise ValueError(f"Edit on {item.template} must have exactly one target")
        edited = tuple(s.replace(before, after) for s in texts)
    changed = replace(item, choices=edited) if field == "choice" else replace(item, **{field: edited[0]})
    return Trial(changed, trial.key, fault)


def shuffled(trial, rng):
    options = trial.item.choices
    identity = list(range(len(options)))
    if len(options) < 2:
        raise ValueError("Need at least two options")
    order = identity.copy()
    while order == identity:
        rng.shuffle(order)
    item = replace(trial.item, choices=tuple(options[i] for i in order))
    return replace(trial, item=item, key=order.index(trial.key))


def batch():
    rng = Random(SEED)
    trials = [shuffled(t, rng) for source in originals() for t in (source, mutate(source))]
    rng.shuffle(trials)
    return trials


def assess(trial):
    try:
        work, matches = solve(trial.item)
    except (ValueError, KeyError, ArithmeticError, IndexError) as exc:
        return "unsupported", str(exc), ()
    if not matches:
        return "none", work, matches
    if len(matches) > 1:
        return "multiple", work, matches
    return ("pass" if matches[0] == trial.key else "wrong key"), work, matches


def results():
    for trial in batch():
        actual, work, matches = assess(trial)
        expected = {"original": "pass", "stale key": "wrong key"}.get(trial.fault, trial.fault)
        yield {"case": trial.item.template, "fault": trial.fault, "diagnosis": actual,
               "exact": actual == expected, "key": trial.key, "matches": ",".join(map(str, matches)),
               "calculation": work, "shuffled_choices": " | ".join(trial.item.choices)}


def write_rows(rows, stream):
    writer = csv.DictWriter(stream, rows[0].keys(), delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    rows = list(results())
    if sys.argv[1:] == ["--rows"]:
        write_rows(rows, sys.stdout)
    elif sys.argv[1:]:
        raise SystemExit("Usage: python3 -m evals.arithmetic.audit [--rows]")
    else:
        counts = Counter(row["fault"] for row in rows)
        hits = Counter(row["fault"] for row in rows if row["exact"])
        for fault in sorted(counts):
            print(f"{fault}: {hits[fault]}/{counts[fault]} exact")
        for row in rows:
            if not row["exact"]:
                print(row)
    sys.exit(0 if all(row["exact"] for row in rows) else 1)
