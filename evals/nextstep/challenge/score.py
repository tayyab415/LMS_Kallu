"""Freeze on validation and evaluate the locked model on the public test once."""

import argparse
import json
from pathlib import Path

import numpy as np
from catboost import CatBoostClassifier

from learning.pace import RANKERS
from ..stream import ITEMS, TEST, END, read
from ..score import digest
from ..train import summary
from .fit import WORK, HERE, WIDTH, stream

LOCK = HERE / "lock.json"
OUTPUT = Path("content/pace.json")


def compact(name, steps):
    model = json.loads((WORK / (name + ".json")).read_text())
    trees = model["oblivious_trees"][:steps]
    assert len(trees) == steps
    return [
        [[[s["float_feature_index"], s["border"]] for s in tree["splits"]], tree["leaf_values"]]
        for tree in trees
    ]


def freeze():
    if LOCK.exists():
        raise FileExistsError(LOCK)
    results = {name: json.loads((WORK / (name + "-validation.json")).read_text()) for name in RANKERS}
    _, name, steps = max(
        (r["mrr"], name, int(step))
        for name, models in results.items()
        for step, r in models.items()
        if r["top10"] > 0.912
    )
    OUTPUT.write_text(json.dumps(dict(name=name, trees=compact(name, steps)), separators=(",", ":")))
    files = [HERE / f for f in ("PROTOCOL.md", "fit.py", "score.py", "recount.py")]
    files += [
        OUTPUT,
        Path("learning/pace.py"),
        HERE / "parity.py",
        Path("learning/sequence.py"),
        HERE.parent / "stream.py",
        HERE.parent / "recount.py",
        HERE.parent / "train.py",
        HERE.parent / "score.py",
    ]
    hashes = {str(p.resolve().relative_to(Path.cwd())): digest(p) for p in files}
    lock = dict(validation=results, name=name, steps=steps, files=hashes)
    LOCK.write_text(json.dumps(lock, indent=2) + "\n")
    print(name, steps, results[name][str(steps)])


def load():
    lock = json.loads(LOCK.read_text())
    for p, checksum in lock["files"].items():
        if digest(Path(p)) != checksum:
            raise ValueError(p)
    name, steps = lock["name"], lock["steps"]
    trees = json.loads(OUTPUT.read_text())["trees"]
    if compact(name, steps) != trees:
        raise ValueError("Mismatched training export")
    clf = CatBoostClassifier()
    clf.load_model(str(WORK / (name + ".json")), format="json")
    return clf, trees, RANKERS[name]


def rank_batch(clf, trees, x, orders):
    raw = clf.predict(x, prediction_type="RawFormulaVal", ntree_end=len(trees), thread_count=2)
    cols = np.ascontiguousarray(x.T)
    portable = np.zeros(len(x))
    for splits, leaves in trees:
        leaf = np.zeros(len(x), dtype=np.int32)
        for bit, (idx, border) in enumerate(splits):
            leaf |= (cols[idx] > np.float32(border)).astype(np.int32) << bit
        portable += np.asarray(leaves)[leaf]
    np.testing.assert_allclose(raw, portable, rtol=0, atol=1e-10)
    idx = np.argsort(-portable.reshape(-1, WIDTH), kind="stable")
    ranked = np.asarray(orders, dtype="uint8")
    ranked[:, :WIDTH] = np.take_along_axis(ranked, idx, axis=1)
    return ranked


def test():
    model, trees, factory = load()
    with (WORK / "started").open("x") as f:
        f.write(digest(LOCK))
    snapshots, records, pending, orders, batches = {}, [], [], [], []

    def flush():
        if pending:
            x = np.asarray(pending, dtype="f").reshape(-1, len(pending[0][0]))
            batches.append(rank_batch(model, trees, x, orders))
            pending.clear()
            orders.clear()

    def enqueue(ranker, h, t):
        order, rows = ranker.timed_features(h, t, ITEMS)
        idx = len(batches) * 4096 + len(pending)
        pending.append(rows)
        orders.append(order)
        if len(pending) == 4096:
            flush()
        return idx

    def save(user, ranker, h, t):
        snapshots[user] = enqueue(ranker, h, t)

    for n, u, item, ranker, h, t in stream(read(END), TEST, save=save, factory=factory):
        records.append(
            (u, item, int(item in h), len(h), enqueue(ranker, h, t), snapshots.get(u, snapshots[None]))
        )
    flush()
    rows = np.asarray(records)
    assert len(rows) == END - TEST
    ranked = np.concatenate(batches)
    predictions = dict(pace=ranked[rows[:, 4]], immediate=ranked[rows[:, 5]])
    np.savez_compressed(WORK / "predictions.npz", records=rows[:, :4], **predictions)
    scores = {k: summary(np.argmax(v == rows[:, 1:2], axis=1) + 1) for k, v in predictions.items()}
    (HERE / "scores.json").write_text(json.dumps(scores, indent=2) + "\n")
    print(scores)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["freeze", "test"])
    freeze() if parser.parse_args().command == "freeze" else test()
