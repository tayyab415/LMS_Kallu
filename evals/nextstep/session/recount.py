"""Recount test.json from the saved per-action ranks. Seconds; needs numpy only.

  python -m evals.nextstep.session.recount
"""
import json

import numpy as np

from .common import HERE, FIRST, SECOND, learner_bootstrap, sha, summary

PUBLISHED = dict(mrr=.630, recall10=.912, source="https://arxiv.org/pdf/2401.01243#page=19")


def report(info, ranks):
    users, first_visit = info[:, 1], info[:, 3] == 0
    base = ranks["first"]
    out = dict(rows=int(len(info)), learners=int(len(set(users.tolist()))),
               note="reused test period: the third model family scored on these rows",
               files={str(FIRST): sha(FIRST), str(SECOND): sha(SECOND)},
               published=PUBLISHED, methods={}, paired_vs_first={}, by_visit={})
    for name, rank in ranks.items():
        interval = learner_bootstrap(users, dict(mrr=1 / rank, recall10=(rank <= 10).astype(float),
                                                 top3=(rank <= 3).astype(float)))
        out["methods"][name] = dict(**summary(rank), interval=interval)
        out["by_visit"][name] = dict(first=summary(rank[first_visit]), repeat=summary(rank[~first_visit]),
                                     cold=summary(rank[info[:, 4] == 0]))
        if name != "first":
            paired = learner_bootstrap(users, dict(
                mrr=1 / rank - 1 / base, recall10=(rank <= 10).astype(float) - (base <= 10),
                top3=(rank <= 3).astype(float) - (base <= 3)))
            paired["top3_extra_hits"] = int(np.sum(rank <= 3) - np.sum(base <= 3))
            out["paired_vs_first"][name] = paired
    session = out["methods"]["session"]["interval"]
    out["whole_interval_above_published"] = bool(
        session["mrr"]["lo"] > PUBLISHED["mrr"] and session["recall10"]["lo"] > PUBLISHED["recall10"])
    return out


def main():
    saved = np.load(HERE / "ranks.npz")
    ranks = {k: saved[k] for k in saved.files if k != "info"}
    for rank in ranks.values():
        assert rank.shape == (41175,) and rank.min() >= 1 and rank.max() <= 97
    out = report(saved["info"], ranks)
    path = HERE / "test.json"
    if path.exists():
        assert json.loads(path.read_text()) == json.loads(json.dumps(out)), "test.json differs from the saved ranks"
        print("test.json matches the saved ranks")
    else:
        path.write_text(json.dumps(out, indent=2) + "\n")
    for name, row in out["methods"].items():
        print(name, round(row["mrr"], 4), row["hit1"], row["hit3"], row["hit10"])


if __name__ == "__main__":
    main()
