"""Score the shipped second ranker on the reused test period, from the files the app loads.

  python -m evals.nextstep.session.score      # about 4 minutes; writes ranks.npz and test.json

Needs numpy and the pinned public log at .local/nextstep/mooc.csv. No model library: the
trees are read from content/pace.json and content/pace-session.json.
"""
import json
import time

import numpy as np

from .common import (HERE, FIRST, SECOND, SHIPPED_WIDTH, TEST, END, Rows, forest, read, rerank, stream)
from .recount import report


def main():
    first = json.loads(FIRST.read_bytes())["trees"]
    second = json.loads(SECOND.read_bytes())
    width, columns = second["width"], second["columns"]
    infos, ranks = [], dict(first=[], first_wide=[], session=[])
    start = time.time()

    def sink(info, x, raw):
        truth = info[:, 5]
        infos.append(info)
        ranks["first"].append(rerank(raw, truth, SHIPPED_WIDTH))
        ranks["first_wide"].append(rerank(raw, truth, width))
        score = forest(second["trees"], np.ascontiguousarray(x[:, :, :columns]).reshape(-1, columns))
        ranks["session"].append(rerank(score.reshape(-1, width), truth, width))
        print(sum(map(len, infos)), round(time.time() - start), "s", flush=True)

    rows = Rows(first, width, sink)
    for event in stream(read(END), lambda n: n >= TEST):
        rows.add(*event)
    rows.flush()
    info = np.concatenate(infos)
    ranks = {k: np.concatenate(v) for k, v in ranks.items()}
    assert len(info) == END - TEST
    np.savez_compressed(HERE / "ranks.npz", info=info, **ranks)
    out = report(info, ranks)
    (HERE / "test.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out["methods"], indent=2))


if __name__ == "__main__":
    main()
