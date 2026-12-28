"""Build second-stage rows for fitting and selection. Reads rows 0..370,573 only: no test row is loaded.

  python3 code/mooc_gen.py            # writes out/mooc_fit_rows.npz (ignored cache)
"""
import time

from common import *  # noqa: F401,F403
from wide import Wide, Rows, stream, shipped_rank, ALL_COLUMNS

W = 24


def main():
    trees = json.loads((REPO / "content" / "pace.json").read_bytes())["trees"]
    wanted = lambda n: n >= TRAIN or (n >= 12000 and n % 8 == 2)  # noqa: E731
    total = len(range(12002, TRAIN, 8)) + TEST - TRAIN
    x = np.empty((total, W, ALL_COLUMNS), dtype="f")
    raw = np.empty((total, W))
    info = np.empty((total, 6), dtype=np.int64)
    done = [0]
    start = time.time()

    def sink(i, a, r):
        j = done[0]
        info[j:j + len(i)], x[j:j + len(i)], raw[j:j + len(i)] = i, a, r
        done[0] += len(i)
        print(done[0], "of", total, round(time.time() - start), "s", flush=True)

    rows = Rows(trees, W, sink)
    for event in stream(S.read(TEST), wanted):
        rows.add(*event)
    rows.flush()
    assert done[0] == total and info[:, 0].max() < TEST
    val = info[:, 0] >= TRAIN
    saved = np.load(OUT / "mooc_baseline.npz")
    keep = saved["meta"][:, 0] < TEST
    rank = shipped_rank(raw[val], info[val, 5])
    assert np.array_equal(rank, saved["rank"][keep]), "shipped ranks differ from the baseline replay"
    print("shipped validation ranks reproduced:", summary(rank))
    np.savez_compressed(OUT / "mooc_fit_rows.npz", x=x, info=info, raw=raw.astype("f"))
    print("saved", round(time.time() - start), "s")


if __name__ == "__main__":
    main()
