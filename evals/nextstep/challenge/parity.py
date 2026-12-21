"""Compare the deployed Python scorer with native inference on validation."""

import numpy as np
from .score import load, rank_batch
from .fit import WIDTH, stream
from ..stream import TRAIN, TEST, ITEMS, read
from learning.nextstep import _paced_model


def main():
    clf, trees, factory = load()
    assert _paced_model() == (factory, trees)
    native, python, orders = [], [], []
    for n, u, _, ranker, h, t in stream(read(TEST), TRAIN, factory=factory):
        if n % 100:
            continue
        order, x = ranker.timed_features(h, t, ITEMS)
        assert len(x) == WIDTH
        native.extend(x)
        orders.append(order)
        python.append(ranker.rank_visits(h, t, ITEMS, trees))
    np.testing.assert_array_equal(rank_batch(clf, trees, np.array(native, dtype="f"), orders), python)
    print("Validation rankings matched:", len(python))


if __name__ == "__main__":
    main()
