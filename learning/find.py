"""On-device lookup of the exact chapter. No logs, saved searches or network fallback."""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import math
from pathlib import Path
from threading import Lock

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "content" / "moments.json"
CATALOGUE = ROOT / "content" / "catalog.json"
SYMMETRIC = frozenset({"summary", "speech", "combined"})


def normalise(rows, dimensions):
    import numpy as np
    data = np.asarray(rows, dtype=np.float32)[..., :dimensions]
    lengths = np.linalg.norm(data, axis=-1, keepdims=True)
    if not (np.all(np.isfinite(lengths)) and np.all(lengths > 1e-6)):
        raise ValueError("Invalid search vector")
    return data / lengths


def fuse(features, weights, dimensions):
    """Pre-sum the document sides of weighted cosine scores per query encoder."""
    if not math.isclose(sum(weights.values()), 1) or min(weights.values()) <= 0:
        raise ValueError("Weights should form a convex combination")
    parts = {}
    for field, weight in sorted(weights.items()):
        task = "similar" if field in SYMMETRIC else "query"
        parts[task] = parts.get(task, 0) + weight * normalise(features[field], dimensions)
    return {key: matrix.astype("<f2") for key, matrix in parts.items()}


def score(matrices, queries):
    import numpy as np
    return sum(np.einsum("id,...d->...i", table.astype(np.float32),
                         normalise(queries[task], table.shape[1]))
               for task, table in matrices.items())


def pack(labels, matrices, spec, threshold, revision, catalogue):
    return {
        "version": 1, "revision": revision, "catalog_sha256": hashlib.sha256(catalogue).hexdigest(),
        "keys": list(labels), "spec": spec, "minimum": threshold,
        "vectors": {task: base64.b64encode(m.astype("<f2").tobytes()).decode("ascii")
                    for task, m in matrices.items()},
    }


def unpack(data, revision, catalogue):
    import numpy as np
    if (data["version"] != 1 or data["revision"] != revision
            or data["catalog_sha256"] != hashlib.sha256(catalogue).hexdigest()):
        raise ValueError("Mismatched catalogue or model revision")
    expected = [f"{lesson['id']}.{i}" for course in json.loads(catalogue)
                for lesson in course["lessons"] for i in range(len(lesson["chapters"]))]
    if data["keys"] != expected or len(expected) != len(set(expected)):
        raise ValueError("Invalid chapter order")
    dimensions = data["spec"]["dimensions"]
    if dimensions not in (256, 768) or not -1.01 <= data["minimum"] <= 1.01:
        raise ValueError("Invalid embedding geometry")
    matrices = {}
    for task, blob in data["vectors"].items():
        if task not in ("query", "similar"):
            raise ValueError("Unknown search task")
        matrix = np.frombuffer(base64.b64decode(blob, validate=True), dtype="<f2")
        if not np.isfinite(matrix).all():
            raise ValueError("Non-finite search vector")
        matrices[task] = matrix.reshape(len(expected), dimensions)
    if not matrices:
        raise ValueError("Empty index")
    return matrices


class Finder:
    """Thread-safe lazy load. Return None when unavailable, [] for no match."""

    def __init__(self, index=INDEX):
        self.index = Path(index)
        self.lock = Lock()
        self.disabled = not self.index.is_file()
        self.encoder = None

    def _load(self):
        from .encoding import Encoder, PATH, REVISION
        if not (PATH / "onnx" / "model_q4.onnx_data").is_file():
            self.disabled = True
            return
        self.data = json.loads(self.index.read_bytes())
        self.matrices = unpack(self.data, REVISION, CATALOGUE.read_bytes())
        self.encoder = Encoder()

    def search(self, phrase):
        if self.disabled:
            return None
        if not isinstance(phrase, str) or len(phrase) > 180 or len(phrase.strip()) < 2:
            return []
        with self.lock:
            if self.disabled:
                return None
            try:
                if self.encoder is None:
                    self._load()
                if self.disabled:
                    return None
                import numpy as np
                queries = {task: getattr(self.encoder, task)(phrase.strip()) for task in self.matrices}
                scores = score(self.matrices, queries)
                hits = []
                for i in np.argsort(-scores, kind="stable")[:3]:
                    if float(scores[i]) < self.data["minimum"]:
                        break
                    lesson, topic = self.data["keys"][i].rsplit(".", 1)
                    hits.append({"lesson": lesson, "topic": int(topic)})
                return hits
            except Exception as exc:
                # Optional libraries can also raise platform-specific native runtime errors.
                # Do not log the user's phrase, a tokenizer exception or model input.
                logging.getLogger(__name__).warning("Local search unavailable (%s)", type(exc).__name__)
                self.disabled = True
                return None
