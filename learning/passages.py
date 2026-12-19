"""Local time-bounded search. The snapshot contains vectors and source times only."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

import numpy as np

from . import retrieval, segments
from .moments import Interval

CHANNELS = {"captions":("captions",), "frames":("captions","left","right"),
            "idea":("captions","idea"), "scene":("captions","scene"),
            "maximum":("captions","idea","scene"), "blend":("captions","idea","scene")}
FORMAT = 1


def _data(fields):
    return json.dumps(fields, ensure_ascii=False, sort_keys=True, allow_nan=False,
                      separators=(",",":")).encode()


def _hash(fields, vectors):
    h = sha256(_data(fields))
    for name in sorted(vectors):
        h.update(name.encode())
        h.update(vectors[name].tobytes())
    return h.hexdigest()


@dataclass(frozen=True, slots=True)
class Found:
    interval: Interval
    score: float


class Index:
    """Treat blank fields as absent. Every channel uses the same time boundaries."""
    def __init__(self, intervals, vectors):
        self.intervals = tuple(intervals)
        # Long, simultaneous captions can have identical spans. Score each and
        # suppress duplicates only after ranking, so the strongest match survives.
        if not self.intervals or any(not isinstance(i,Interval) for i in self.intervals):
            raise ValueError("Expected source intervals")
        names = set().union(*CHANNELS.values())
        if "captions" not in vectors or not vectors.keys() <= names:
            raise ValueError("Unexpected index channels")
        self.tables = {}
        self.valid = {}
        self.width = None
        for name, matrix in vectors.items():
            table = retrieval.unit(matrix, allow_empty=True)
            if self.width is None:
                self.width = table.shape[1]
            if table.shape != (len(self.intervals), self.width):
                raise ValueError("Inconsistent passage count or dimensions")
            self.tables[name] = table
            self.valid[name] = np.any(table != 0, axis=1)

    def order(self, embedding, method, *, lesson=None, until=None, k=3):
        if method not in CHANNELS or not set(CHANNELS[method]) <= self.tables.keys():
            raise ValueError("This index lacks the requested fields")
        selected = segments.scope(self.intervals, lesson, until)
        if not selected:
            return []
        query = retrieval.unit([embedding])[0]
        if query.shape != (self.width,):
            raise ValueError("Wrong embedding width")
        # Compute only eligible rows. Keep the reduction order stable across scopes.
        def cosine(name):
            rows = self.tables[name]
            valid = self.valid[name]
            if len(selected) != len(self.intervals):
                rows = rows[selected]
                valid = valid[selected]
            dot = np.einsum("ij,j->i", rows, query, optimize=False)
            return np.where(valid, np.clip(dot, -1., 1.), -np.inf).astype(np.float64)

        raw, *extras = [cosine(name) for name in CHANNELS[method]]
        scores = raw
        if extras:
            notes = np.maximum.reduce(extras)
            scores = np.maximum(raw, notes)
            if method == "blend":
                both = np.isfinite(raw) & np.isfinite(notes)
                scores[both] = .5 * raw[both] + .5 * notes[both]
        order = np.argsort(-scores, kind="stable")
        order = order[np.isfinite(scores[order])]
        indices = segments.distinct([self.intervals[i] for i in selected], order, k)
        return [Found(self.intervals[selected[j]], float(scores[j])) for j in indices]

    def rank(self, embedding, method, minimum, **scope):
        if type(minimum) not in (int,float) or not isfinite(minimum):
            raise ValueError("Bad threshold")
        return [hit for hit in self.order(embedding, method, **scope) if hit.score >= minimum]


def save(path, intervals, vectors, revision, method, minimum):
    """Publish one verified snapshot without source text, generated descriptions or query history."""
    if method not in CHANNELS or type(minimum) not in (float,int) or not isfinite(minimum):
        raise ValueError("Invalid index settings")
    tables = {name: np.asarray(vectors[name], dtype="<f2") for name in CHANNELS[method]}
    index = Index(intervals, tables)
    meta = dict(format=FORMAT, revision=revision, method=method, minimum=minimum, width=index.width,
                intervals=[asdict(item) for item in index.intervals])
    meta["sha256"] = _hash(meta,tables)
    path = Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    with NamedTemporaryFile(dir=path.parent,delete=False) as f:
        staged = Path(f.name)
        try:
            np.savez_compressed(f, metadata=np.frombuffer(_data(meta),dtype=np.uint8), **tables)
            f.close()
            staged.replace(path)
        finally:
            staged.unlink(missing_ok=True)


def load(path, revision):
    with np.load(path, allow_pickle=False) as f:
        meta = json.loads(f["metadata"].tobytes())
        method = meta["method"]
        if (meta["format"] != FORMAT or meta["revision"] != revision or method not in CHANNELS
                or set(f.files) != {"metadata", *CHANNELS[method]}):
            raise ValueError("Incompatible index, rebuild using the installed encoder")
        tables = {name:f[name] for name in CHANNELS[method]}
    if (any(a.dtype != np.dtype("<f2") for a in tables.values()) or
            meta.pop("sha256") != _hash(meta,tables)):
        raise ValueError("Damaged index")
    intervals = [Interval(**s) for s in meta["intervals"]]
    index = Index(intervals,tables)
    if index.width != meta["width"]:
        raise ValueError("Rebuild the damaged index")
    return index, method, meta["minimum"]


class Library:
    def __init__(self,path,*,encoder=None,revision=None):
        if encoder is None or revision is None:
            from .encoding import Encoder, REVISION
            if encoder is None:
                encoder = Encoder()
            if revision is None:
                revision = REVISION
        self.index, self.method, self.minimum = load(path, revision)
        self.encoder = encoder
        self.lock = Lock()

    def search(self, text, *, lesson=None, until=None):
        if not isinstance(text,str) or not 2 <= len(text.strip()) <= 500:
            raise ValueError("Expected a short description")
        if not segments.scope(self.index.intervals, lesson, until):
            return []
        with self.lock:
            query = self.encoder.query(text.strip())
        return self.index.rank(query, self.method, self.minimum, lesson=lesson, until=until)
