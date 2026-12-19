"""Scoring in source seconds. No encoders, external calls or product functions."""
from __future__ import annotations

from collections import defaultdict
from math import inf, nextafter
import numpy as np

NOTES = ("idea","scene","maximum","blend")
CONTROLS = ("dense","captions","frames")


def target(row, hit):
    return row["lesson"] == hit.interval.lesson and hit.interval.start <= row["at"] < hit.interval.end


def within(row, hit):
    return row["lesson"] == hit.interval.lesson and abs(row["at"] - hit.interval.at) <= 30


def tune(rows, ranked):
    """Sweep actual float64 cut points. Exactly one threshold per method on development."""
    n = sum(r["lesson"] is not None for r in rows)
    m = len(rows)-n
    if not n or not m:
        raise ValueError("Need both positive and negative cases")
    sweep = defaultdict(lambda:[0,0])
    for r, hits in zip(rows,ranked,strict=True):
        if r["lesson"] is None:
            if hits:
                sweep[hits[0].score][1] += 1
        elif any(target(r,h) for h in hits):
            sweep[max(h.score for h in hits if target(r,h))][0] += 1
    # Integer arithmetic avoids deciding ties on a floating-point roundoff.
    best = (0,0,0)
    threshold = nextafter(max((h.score for hits in ranked for h in hits),default=1.),inf)
    good, bad = 0,0
    for t, (plus, minus) in sorted(sweep.items(), reverse=True):
        good += plus
        bad += minus
        quality = (good*m-bad*n,good,-bad)
        if quality > best:
            threshold, best = t,quality
    return threshold


def choose(results):
    def key(name):
        d = results[name]["overall"]
        h, b = d["hit"],d["suggested"]
        return h*d["negative"] - b*d["known"], h, -b
    # First two require one extra vector, last two require two. Stable ties prefer the first.
    return max(NOTES, key=key)


def outcome(r, raw, visible):
    known = r["lesson"] is not None
    return dict(id=r["id"],language=r["language"],kind=r["kind"],lesson=r["lesson"],
                known=int(known),negative=int(not known),suggested=int(not known and bool(visible)),
                shown=int(known and bool(visible)),raw=int(any(target(r,h) for h in raw)),
                first=int(bool(visible) and target(r,visible[0])),
                hit=int(any(target(r,h) for h in visible)),
                near=int(any(within(r,h) for h in visible)),
                video=int(any(h.interval.lesson == r["lesson"] for h in visible)))


def totals(rows):
    return {k:sum(r[k] for r in rows) for k in
            ("known","negative","suggested","shown","raw","first","hit","near","video")}


def report(rows):
    def by(field):
        groups = defaultdict(list)
        for r in rows:
            label = r[field] if field != "teacher" else (r["lesson"] or "")[:2]
            if label:
                groups[label].append(r)
        return {k:totals(v) for k,v in groups.items()}
    return dict(overall=totals(rows), by_kind=by("kind"), by_language=by("language"),
                by_teacher=by("teacher"), by_recording=by("lesson"))


def paired(candidate, control):
    gains = defaultdict(list)
    for a,b in zip(candidate,control,strict=True):
        if (a["id"],a["lesson"])!=(b["id"],b["lesson"]):
            raise ValueError("Decisions do not correspond")
        if a["known"]:
            gains[a["lesson"]].append(a["hit"] - b["hit"])
    groups = [gains[lid] for lid in sorted(gains)]
    deltas = np.array([sum(g) for g in groups])
    counts = np.array([len(g) for g in groups])
    rng = np.random.default_rng(18122026)
    samples = rng.integers(0,len(groups),size=(10_000,len(groups)))
    ratios = deltas[samples].sum(axis=1)/counts[samples].sum(axis=1)
    return dict(clusters=len(groups),delta=int(deltas.sum()),
                wins=sum(g.count(1) for g in groups),losses=sum(g.count(-1) for g in groups),
                difference=float(deltas.sum()/counts.sum()),ci95=np.quantile(ratios,[.025,.975]).tolist())


def gates(candidate, control, dense, median_ms):
    a,b = candidate["overall"],control["overall"]
    if a["known"]!=96 or a["negative"]!=24:
        raise ValueError("Gates are for the complete reserve only")
    lang = candidate["by_language"]
    return dict(extra_hits=a["hit"]>=b["hit"]+8,
                beats_dense=a["hit"]>dense["overall"]["hit"],
                language=all(v["hit"]>=control["by_language"][k]["hit"]-2 for k,v in lang.items()),
                negative=a["suggested"] <= min(6,b["suggested"]+2),
                speed=median_ms<500)
