"""Independent audit of the saved lists, grouped by learner."""

from collections import defaultdict
import csv
from hashlib import sha256
import itertools
import json
from pathlib import Path
import numpy as np

from ..recount import count, compare

HERE = Path(__file__).parent
WORK = Path(".local/pace2")
CACHE = Path(".local/nextstep")


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def audit():
    assert (WORK / "started").read_text() == sha(HERE / "lock.json")
    histories, records = defaultdict(list), []
    with (CACHE / "mooc.csv").open() as f:
        reader = csv.reader(f)
        next(reader)
        for _, rows in itertools.groupby(reader, key=lambda row: row[2]):
            actions = [(int(r[0]), int(r[1])) for r in rows]
            for user, item in actions:
                h = histories[user]
                records.append((user, item, int(item in h), len(h)))
            for user, item in actions:
                histories[user].append(item)
    new = np.load(WORK / "predictions.npz")
    old = np.load(CACHE / "predictions.npz")
    assert (
        sha(CACHE / "predictions.npz")
        == json.loads((HERE.parent / "recount.json").read_text())["predictions_sha256"]
    )
    assert len(records) == 411749
    for data in (new, old):
        np.testing.assert_array_equal(data["records"], records[-41175:])
    users, truth, seen, length = new["records"].T
    scores = json.loads((HERE / "scores.json").read_text())
    ranks = {}
    for key, rows in [
        ("pace", new["pace"]),
        ("immediate", new["immediate"]),
        ("sequence", old["sequence"]),
        ("previous_immediate", old["immediate"]),
        ("transition", old["transition"]),
    ]:
        assert rows.shape == (41175, 97) and np.all(np.sort(rows, axis=1) == np.arange(97))
        ranks[key] = np.array([row.tolist().index(int(item)) + 1 for row, item in zip(rows, truth)])
        if key in scores:
            counts = count(ranks[key])
            assert abs(counts["mrr"] - scores[key]["mrr"]) < 1e-12
            for k in (1, 3, 10):
                assert counts[f"hit{k}"] / len(users) == scores[key][f"top{k}"]
    info = dict(
        learners=len(set(users)),
        predictions_sha256=sha(WORK / "predictions.npz"),
        scores={key: count(r) for key, r in ranks.items()},
        groups={},
        paired={},
    )
    info["learner_intervals"] = {
        key: {
            "mrr": compare(1 / ranks[key], users)["interval"],
            "top10": compare((ranks[key] <= 10).astype(float), users)["interval"],
        }
        for key in ("pace", "immediate")
    }
    for label, mask in [("first", seen == 0), ("repeat", seen == 1), ("cold", length == 0)]:
        info["groups"][label] = {key: count(r[mask]) for key, r in ranks.items()}
    for key, ref in [("pace", "sequence"), ("immediate", "previous_immediate"), ("pace", "transition")]:
        actual, base = ranks[key], ranks[ref]
        info["paired"][ref] = dict(
            mrr=compare(1 / actual - 1 / base, users),
            **{f"top{k}": compare((actual <= k).astype(float) - (base <= k), users) for k in (1, 3, 10)},
        )
    (HERE / "recount.json").write_text(json.dumps(info, indent=2) + "\n")
    print(info["scores"], info["paired"]["sequence"])


if __name__ == "__main__":
    audit()
