"""Exploratory sensitivity check after seeing the note retrieval scores.

Same 36 English probes, 18 titles withheld from the encoder, identical frames.
Replace the edited evidence with full timed caption lines in their original
language. No corrections, deduplication, translation, grading words or titles.
The six original films retain the exact spoken English text as before.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path

import numpy as np
from .corpus import catalog
from .semantics import Encoder, REVISION, score, unit
from .verify import excerpt, subtitles


def batches(lines, length, limit=240):
    group = []
    for line in lines:
        if group and length(" ".join([*group, line])) > limit:
            yield " ".join(group)
            group = []
        assert length(line) <= limit, "Unexpectedly long individual caption"
        group.append(line)
    if group:
        yield " ".join(group)


def main(folder, out):
    data = catalog()
    index = dict(np.load(folder / "features.npz", allow_pickle=False))
    model = Encoder()
    rows = []
    for course in data[1:]:
        for lesson in course["lessons"]:
            lines = subtitles(course["id"], lesson)
            for i in (0, len(lesson["chapters"])-1):
                label = f"{lesson['id']}.{i}"
                captions = excerpt(lines, lesson["chapters"][i])
                groups = list(batches(captions, lambda x: len(model.tok.encode(x).ids)))
                assert groups
                vec = unit(np.mean([model.similar(text) for text in groups], axis=0))
                index[label][0] = unit(vec[:256])
                rows.append(dict(section=label, lines=len(captions), chunks=len(groups)))
                print(label, len(groups), flush=True)
    selection = json.loads((folder / "selection.json").read_text())
    assert selection["encoder_revision"] == REVISION
    results = dict(source="untranslated captions", encoder=REVISION, sections=rows)
    for part in ("dev", "final"):
        results[part] = score(data, index, part, [0., float(selection["selected"]), 1.])
        print(part, results[part]["metrics"])
    with out.open("x") as f:
        json.dump(results, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    main(args.folder, args.out)
