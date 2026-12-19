"""Recompute isolated, unlabelled document vectors. Never reads a question."""
from __future__ import annotations

import argparse
from functools import cached_property
import numpy as np

from learning import encoding
from evals.lecture import prepare, vision
from . import source
from .smoke import sha


class Documents:
    def __init__(self, records, indexed, *, check=True, metal=False):
        self.records, self.indexed = records, indexed
        self.check, self.metal = check, metal
        self.timing = {}
        self.hashes = {}

    @cached_property
    def encoder(self):
        if self.check:
            raise ValueError("Cannot encode during a cache-only replay")
        encoder = encoding.Encoder()
        if self.metal:
            from evals.lecture.metal import Tower
            encoder.vision = Tower(21,12)
        return encoder

    def _remember(self, name, matrix, seconds):
        # Quantise once before any scoring, including the baseline.
        table = np.asarray(matrix, dtype="<f2")
        self.hashes[name] = sha(table.tobytes())
        self.timing[name] = round(seconds, 4)
        return table

    def dense(self):
        rows = source.dense(self.records)
        table, seconds = prepare.text_data(rows, "gemma", self.check)
        return rows, self._remember("dense", table, seconds)

    def _words(self, name, values):
        def compute(rows):
            return (self.encoder.document("", text) if text else np.zeros(768) for _, text in rows)
        grouped = {lid:[] for lid in self.records}
        for k,e in self.indexed.items():
            grouped[e.interval.lesson].append((k, values[k]))
        table, seconds = prepare.features("moment-"+name+"-"+encoding.REVISION,
                                           grouped, compute, 768, check=self.check)
        return self._remember(name, table, seconds)

    def captions(self):
        return self._words("captions", {k:e.text for k,e in self.indexed.items()})

    def notes(self, validated):
        if validated.keys() != self.indexed.keys():
            raise ValueError("Expected a note or an explicit blank per interval")
        return {name:self._words(name, {k:v[name] for k,v in validated.items()})
                for name in ("idea","scene")}

    def frames(self):
        by_id = {lid:{} for lid in self.records}
        for e in self.indexed.values():
            v = self.records[e.interval.lesson]
            for i in e.slots:
                by_id[v.id][i] = (v.id, i, v.pixels[i])
        rows = {lid:list(v.values()) for lid,v in by_id.items() if v}
        def compute(items):
            for lid,i,_ in items:
                yield vision.embed(self.encoder, self.records[lid].image(i))
        values = np.zeros((len(self.indexed),2,768),dtype=np.float32)
        seconds = 0.
        if rows:
            table, seconds = prepare.features("moment-pictures-28-"+encoding.REVISION,
                                              rows, compute, 768, check=self.check)
            order = [(lid,i) for lid,records in rows.items() for _,i,_ in records]
            vectors = dict(zip(order, table, strict=True))
            for j,e in enumerate(self.indexed.values()):
                for axis,i in enumerate(e.slots):
                    values[j,axis] = vectors[e.interval.lesson,i]
        return self._remember("frames", values, seconds)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--metal",action="store_true")
    cli.add_argument("--check",action="store_true")
    cli.add_argument("kind",choices=["raw","notes","frames","captions","dense"])
    args = cli.parse_args()
    records = source.recordings()
    indexed = source.cells(records)
    jobs = Documents(records,indexed,metal=args.metal,check=args.check)
    if args.kind == "notes":
        from .generate import verified
        jobs.notes(verified(records,indexed))
    else:
        methods = ("dense","captions","frames") if args.kind=="raw" else [args.kind]
        for name in methods:
            getattr(jobs,name)()
    print(jobs.hashes,jobs.timing)
