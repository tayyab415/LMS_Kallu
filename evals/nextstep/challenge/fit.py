"""Chronological examples and model selection for past-only predictions."""

import itertools
import json
from collections import defaultdict
from pathlib import Path
import numpy as np

from learning.pace import Pace, GroupPace
from ..stream import TRAIN, TEST, ITEMS, read

WORK = Path(".local/pace2")
HERE = Path(__file__).parent
WIDTH = 16


def stream(events, start, stride=1, save=None, factory=Pace):
    ranker = factory()
    h, t = defaultdict(list), defaultdict(list)
    for seconds, group in itertools.groupby(events, key=lambda e: e[3]):
        batch = list(group)
        if save and batch[0][0] == start:
            save(None, ranker, [], [])
            for user in h:
                save(user, ranker, h[user], t[user])
        for n, u, target, _ in batch:
            if n >= start and (n >= TRAIN or n % stride == 0):
                yield n, u, target, ranker, h[u], t[u]
        for _, u, item, _ in batch:
            ranker.update(h[u], t[u], item, seconds)
            h[u].append(item)
            t[u].append(seconds)
        if save and batch[0][0] >= start:
            for u in dict.fromkeys(row[1] for row in batch):
                save(u, ranker, h[u], t[u])


def prepare(stride=4, factory=Pace, name="pace"):
    start = 12000
    length = len(range(start, TRAIN, stride)) + TEST - TRAIN
    y = np.empty(length, dtype="uint8")
    for j, (n, u, item, model, h, t) in enumerate(stream(read(TEST), start, stride, factory=factory)):
        order, rows = model.timed_features(h, t, ITEMS)
        if j == 0:
            x = np.lib.format.open_memmap(
                WORK / (name + ".npy"), "w+", dtype="f", shape=(length, WIDTH, len(rows[0]))
            )
        x[j] = rows
        y[j] = order.index(item)
        if j % 20000 == 0:
            print("Generated", j, "of", length, flush=True)
    assert j + 1 == length
    x.flush()
    np.save(WORK / (name + "-truth.npy"), y)


def train(name="pace", depth=7, iterations=380, seed=17, **options):
    from catboost import CatBoostClassifier
    from ..train import summary

    x = np.load(WORK / (name + ".npy"), mmap_mode="r")
    y = np.load(WORK / (name + "-truth.npy"))
    cut = len(y) - (TEST - TRAIN)
    label = (y[:cut, None] == np.arange(WIDTH)).ravel()
    model = CatBoostClassifier(
        iterations=iterations,
        depth=depth,
        learning_rate=0.12,
        random_seed=seed,
        thread_count=3,
        verbose=80,
        allow_writing_files=False,
        **options,
    )
    model.fit(x[:cut].reshape(-1, x.shape[-1]), label)
    model.save_model(str(WORK / (name + ".json")), format="json")
    scores = {}
    truth = y[cut:]
    for step in sorted({120, 220, 380, iterations}):
        pred = model.predict(
            x[cut:].reshape(-1, x.shape[-1]),
            prediction_type="RawFormulaVal",
            ntree_end=step,
            thread_count=2,
        ).reshape(-1, WIDTH)
        ranks = np.argsort(np.argsort(-pred, kind="stable"), kind="stable")
        new = truth.copy()
        keep = new < WIDTH
        new[keep] = ranks[keep, truth[keep]]
        scores[step] = summary(new + 1)
        print(step, scores[step], flush=True)
    (WORK / (name + "-validation.json")).write_text(json.dumps(scores, indent=2) + "\n")


if __name__ == "__main__":
    import sys

    if "--groups" in sys.argv:
        prepare(factory=GroupPace, name="groups")
        train("groups", iterations=580, seed=65, rsm=0.45, border_count=96)
    else:
        prepare()
        train()
