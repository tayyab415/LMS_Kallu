"""Canvas Network, development quarter only (2015 Q1), with cohort signals.

  python3 -m evals.recs2.canvas tune     # the tune half of users; any number of runs
  python3 -m evals.recs2.canvas check    # the check half; once, after the freeze

The spent holdout quarters are never loaded: every query is built for the
development quarter and nothing else. Aggregates only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from evals.replay import metrics, protocol, run
from evals.replay.methods import BASELINES, build_catalog, build_state
from evals.replay.split import build_queries, fit
from learning import cohort, recommend as original, routing

HERE = Path(__file__).resolve().parent
RELATED_N = 20
QUARTER = protocol.DEV_QUARTERS[0]
assert protocol.DEV_QUARTERS == ("2015 Q1",) and QUARTER not in protocol.HOLDOUT_QUARTERS


def half(user):
    """Fixed before tuning (PROTOCOL section 5)."""
    digit = hashlib.sha256(("recs2-v1|" + user).encode()).hexdigest()[0]
    return "tune" if int(digit, 16) % 2 == 0 else "check"


def related(ds, q, counts):
    """Top co-registered courses, from registrations strictly before q."""
    pairs = Counter()
    for events in ds.events.values():
        past = sorted(cid for cid, at in events.items() if at < q)
        for a in past:
            for b in past:
                if a != b:
                    pairs[a, b] += 1
    near = defaultdict(list)
    for (a, b), both in pairs.items():
        near[a].append((-both / math.sqrt(counts[a] * counts[b]), b))
    return {a: [b for _, b in sorted(rows)[:RELATED_N]] for a, rows in near.items()}


def cases(which):
    """Yield (query, fit, catalogue with signals and schedule, state) for one half."""
    ds = run.load(run._verify_default_data())
    q = run.quarter_index(QUARTER)
    queries, _ = build_queries(ds, q)
    f = fit(ds, q)
    near = related(ds, q, f.course_count)
    cache = {}
    for qq in queries:
        if half(qq.user) != which:
            continue
        catalog = build_catalog(qq, ds, cache)
        for c in catalog:
            c["newly_available"] = ds.courses[c["id"]].start_q == q
            c["signals"] = {"learners": f.course_count[c["id"]],
                            "recent_learners": f.recent_course_count[c["id"]],
                            "planned_week": None, "related": near.get(c["id"], [])}
        yield ds, f, qq, catalog, build_state(qq, ds, "history_only")


def strip(catalog, *names):
    return [{k: v for k, v in c.items() if k not in names} for c in catalog]


def replay(which):
    per = defaultdict(lambda: defaultdict(list))
    users, invalid = [], Counter()
    arms = {
        "product[history_only]": lambda cat, st: original.recommend(strip(cat, "signals", "newly_available"), st, protocol.K),
        "product[schedule]": lambda cat, st: original.recommend(strip(cat, "signals"), st, protocol.K),
        "app[schedule]": lambda cat, st: routing.recommend(strip(cat, "signals"), st, protocol.K),
        "cohort[schedule]": lambda cat, st: cohort.recommend(cat, st, protocol.K),
        "cohort[no schedule]": lambda cat, st: cohort.recommend(strip(cat, "newly_available"), st, protocol.K),
    }
    for ds, f, qq, catalog, state in cases(which):
        users.append(qq.user)
        cset = set(qq.candidates)
        outs = {name: fn(qq, ds, f, protocol.K) for name, fn in BASELINES.items()}
        for name, fn in arms.items():
            outs[name] = list(fn(catalog, state))
            invalid[name] += len(outs[name]) > protocol.K or len(set(outs[name])) != len(outs[name]) \
                or any(c not in cset for c in outs[name])
        for name, out in outs.items():
            s = metrics.score_ranking(out, qq.targets, cset, protocol.K)
            for raw, label in run.METRIC_NAMES.items():
                per[name][label].append(s[raw])
        r = metrics.random_expectation(len(cset), len(qq.targets), protocol.K)
        for raw, label in run.METRIC_NAMES.items():
            per["random"][label].append(r[raw])

    def boot(values):
        return metrics.bootstrap(values, users, protocol.BOOTSTRAP_RESAMPLES, protocol.BOOTSTRAP_SEED)
    out = {"quarter": QUARTER, "half": which, "queries": len(users), "users": len(set(users)),
           "invalid_outputs": dict(invalid),
           "hits": {k: int(sum(v["hit@3"])) for k, v in per.items() if k != "random"},
           "metrics": {k: boot(v) for k, v in per.items()}, "paired": {}}
    mine = "cohort[schedule]"
    for other in per:
        if other != mine:
            diff = {m: [a - b for a, b in zip(per[mine][m], per[other][m])] for m in per[mine]}
            out["paired"][f"{mine} - {other}"] = boot(diff)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("half", choices=("tune", "check"))
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    if a.half == "check" and (not a.out or a.out.exists()):
        p.error("the check half is scored once: give a fresh --out path")
    result = replay(a.half)
    for name, m in sorted(result["metrics"].items(), key=lambda kv: -kv[1]["ndcg@3"]["mean"]):
        nd = m["ndcg@3"]
        print(f"{name:32} nDCG@3 {nd['mean']:.4f} [{nd['lo']:.4f}, {nd['hi']:.4f}]  hit@3 {m['hit@3']['mean']:.4f}")
    if a.out:
        with a.out.open("x") as fh:
            json.dump(result, fh, indent=2)
            fh.write("\n")


if __name__ == "__main__":
    main()
