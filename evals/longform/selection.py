"""Predeclared choices. Only development may call calibrate."""
from random import Random
from statistics import mean

from . import metrics


def paired(lessons, method, control):
    # Each lecture contributes the same number of trials of each kind.
    rng = Random(18122026)
    n = len(lessons)
    draws = [rng.choices(range(n), k=n) for _ in range(10000)]
    out = {}
    for key in ("hit1", "hit3", "early", "absent"):
        changes = [r["search"][method]["overall"][key] - r["search"][control]["overall"][key]
                   for r in lessons.values()]
        samples = sorted(sum(changes[i] for i in draw) / n for draw in draws)
        out[key] = dict(delta=mean(changes), ci95=[samples[249], samples[9749]])
    return out


def hit_gates(result):
    r = result["overall"]
    return (r["hit1"] >= .5 and r["hit3"] >= .7
            and all(v["hit3"] >= .5 for v in result["languages"].values()))


def quiet(r):
    return r["early"] <= .25 and r["absent"] <= .25


def no_louder(r, base):
    return r["early"] <= base["early"] and r["absent"] <= base["absent"]


def beats_controls(search, name):
    result = search[name]
    r = result["overall"]
    return (hit_gates(result) and quiet(r) and result["median_ms"] < 500
            and all(r["hit3"] >= base["hit3"] + .05 and no_louder(r, base)
                    for base in (search["archive"]["overall"], search["bm25"]["overall"])))


def advance_hybrid(hybrid, archive):
    h, a = hybrid["overall"], archive["overall"]
    return (h["hit3"] > a["hit3"] and h["hit1"] >= a["hit1"]
            and hybrid["languages"]["hi"]["hit3"] >= archive["languages"]["hi"]["hit3"])


def calibrate(trials, incoming):
    """A single query-level cutoff pair, fitted on development trial summaries."""
    base = incoming["overall"]
    grid = []
    for i in range(70, 91):
        for j in range(25):
            minimum, margin = i / 100, j / 200
            rows = []
            for row, best, gap in trials:
                accept = best >= minimum and gap >= margin
                rows.append(dict(row, suggested=accept, rank=row.get("rank") if accept else None))
            result = dict(rule=[minimum, margin], overall=metrics.rates(rows),
                          languages={lang: metrics.rates([r for r in rows if r["lang"] == lang])
                                     for lang in incoming["languages"]})
            r = result["overall"]
            preserved = (r["hit1"] >= base["hit1"] and r["hit3"] >= base["hit3"]
                         and all(v["hit3"] >= incoming["languages"][lang]["hit3"]
                                 for lang, v in result["languages"].items()))
            result["priority"] = 2 + int(quiet(r)) if hit_gates(result) else int(preserved)
            grid.append(result)

    def key(result):
        r = result["overall"]
        # One absent probe per two known. Compare integer counts to break exact ties.
        n = r["counts"]["known"]
        objective = 2 * round(n * r["hit3"]) - round(n * r["early"]) - round(n * r["absent"])
        return (result["priority"], objective, -max(r["early"], r["absent"]),
                r["hit1"], -result["rule"][0], -result["rule"][1])

    winner = max(grid, key=key)
    r = winner["overall"]
    accept = (winner["priority"] and no_louder(r, base)
              and (r["early"] < base["early"] or r["absent"] < base["absent"]))
    return dict(selected=winner["rule"] if accept else None, winner=winner, grid=grid)
