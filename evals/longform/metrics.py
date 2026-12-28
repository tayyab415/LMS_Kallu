"""Caption-only controls and metrics. Times are seconds, intervals are half-open."""
from bisect import bisect_right
from collections import Counter
from math import ceil, sqrt
from statistics import mean, median

from learning.lectures import tokens


def fixed(duration):
    return [t for t in range(240, ceil(duration), 240) if duration - t >= 120]


def lexical(duration, cues):
    """Snap a regular grid to local vocabulary changes, without looking at labels."""
    rows = [(r["start"], Counter(tokens(r["text"]))) for r in cues]

    def similarity(t):
        left, right = Counter(), Counter()
        for when, words in rows:
            if t - 90 <= when < t + 90:
                (left if when < t else right).update(words)
        norm = sqrt(sum(v*v for v in left.values()) * sum(v*v for v in right.values()))
        return sum(v * right[k] for k, v in left.items()) / norm if norm else 1

    cuts = []
    for centre in fixed(duration):
        candidates = [t for t, _ in rows if abs(t - centre) <= 60 and duration - t >= 120]
        cuts.append(min(candidates, key=lambda t: (similarity(t), abs(t - centre), t),
                        default=centre))
    return cuts


def boundary_f1(truth, predicted, tolerance):
    i = j = hits = 0
    while i < len(truth) and j < len(predicted):
        if abs(truth[i] - predicted[j]) <= tolerance:
            i += 1
            j += 1
            hits += 1
        elif truth[i] < predicted[j]:
            i += 1
        else:
            j += 1
    total = len(truth) + len(predicted)
    return 2 * hits / total if total else 1.0


def window_diff(truth, predicted, duration):
    width = max(1, round(duration / (2 * (len(truth) + 1))))

    def count(cuts, t):
        return bisect_right(cuts, t + width) - bisect_right(cuts, t)

    return mean(count(truth, t) != count(predicted, t)
                for t in range(int(duration) - width + 1))


def sections(truth, predicted, duration):
    return {"f1_15": boundary_f1(truth, predicted, 15),
            "f1_30": boundary_f1(truth, predicted, 30),
            "window_diff": window_diff(truth, predicted, duration)}


def trials(probes, duration):
    for probe in probes:
        if probe["evidence"] is None:
            yield probe, "absent", duration
        else:
            start, end = probe["evidence"]
            yield probe, "early", start - 1
            yield probe, "known", min(end + 120, duration)


def outcome(probe, kind, hits):
    row = dict(lang=probe["lang"], kind=kind, suggested=bool(hits))
    if kind == "known":
        a, b = probe["evidence"]
        row["rank"] = next((i for i, h in enumerate(hits, 1)
                            if h["start"] <= a and b <= h["end"]), None)
    return row


def rates(rows):
    groups = {key: [r for r in rows if r["kind"] == key] for key in ("known", "early", "absent")}

    def rate(key, predicate):
        return mean(predicate(r) for r in groups[key]) if groups[key] else None

    return dict(counts={k: len(v) for k, v in groups.items()},
                hit1=rate("known", lambda r: r["rank"] == 1),
                hit3=rate("known", lambda r: r["rank"] in (1, 2, 3)),
                early=rate("early", lambda r: r["suggested"]),
                absent=rate("absent", lambda r: r["suggested"]))


def summary(rows):
    times = sorted(r["ms"] for r in rows)
    first = sorted(r["ms"] for r in rows if r["kind"] != "known")
    return dict(overall=rates(rows),
                languages={lang: rates([r for r in rows if r["lang"] == lang])
                           for lang in sorted({r["lang"] for r in rows})},
                first_use_median_ms=median(first) if first else None,
                first_use_p95_ms=first[ceil(.95 * len(first)) - 1] if first else None,
                median_ms=median(times), p95_ms=times[ceil(.95 * len(times)) - 1])
