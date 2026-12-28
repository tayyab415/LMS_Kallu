"""Check the app's standard-library ranking against the numpy scoring used for the test run.

  python -m evals.nextstep.session.parity      # every 100th validation action, about a minute

Same lists, item for item, or it fails. Reads no test row.
"""
import json

import numpy as np

from learning import nextstep, session
from learning.pace import GroupPace
from .common import FIRST, SECOND, TRAIN, TEST, ITEMS, KEEP, forest, oblivious, read, stream


def main():
    first = json.loads(FIRST.read_bytes())["trees"]
    second = json.loads(SECOND.read_bytes())
    width, trees = second["width"], second["trees"]
    assert nextstep._paced_model() == (GroupPace, first) and nextstep._session_model() == (width, trees)
    assert width == session.WIDTH and second["columns"] == session.ALL_COLUMNS
    lists = moved = 0
    for n, _, _, clock, ranker, h, t in stream(read(TEST), lambda n: n >= TRAIN and not n % 100):
        app = session.rank_visits(ranker, h, t, ITEMS, first, trees, clock, width)
        order, rows = ranker.timed_features(h, t, ITEMS, width)
        base = np.asarray(rows, dtype="f")
        raw = oblivious(first, base)
        extra = np.asarray(ranker.extra(h, t, order, width, clock), dtype="f")
        x = np.concatenate([raw[:, None].astype("f"), base[:, KEEP], extra], axis=1)
        best = np.argsort(-forest(trees, x), kind="stable")
        expected = [order[j] for j in best] + order[width:]
        assert app == expected, n
        assert sorted(app) == sorted(ITEMS)
        lists += 1
        moved += app[:width] != order[:width]
    print(f"Validation lists matched: {lists}; the second look changed {moved} of them")
    return lists, moved


if __name__ == "__main__":
    main()
