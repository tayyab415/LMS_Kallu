"""A search preview can only come from one of the chapter's original source lines."""
from __future__ import annotations

import base64
import hashlib
import json
import re
from pathlib import Path

from . import find

INDEX = Path(__file__).resolve().parents[1] / "content" / "excerpts.json"
WIDTH = 256


def lines(catalogue):
    """Preserve punctuation and spelling. The visual description is never a spoken quote."""
    return {
        f'{lesson["id"]}.{i}': [
            *[("text", text) for text in re.split(r"(?<=[.!?])\s+", ch["text"].strip()) if text],
            *([("visual", ch["visual"].strip())] if ch.get("visual", "").strip() else []),
        ]
        for course in json.loads(catalogue) for lesson in course["lessons"]
        for i, ch in enumerate(lesson["chapters"])
    }


def digest(catalogue, source, vectors):
    h = hashlib.sha256(catalogue)
    h.update(json.dumps(source, ensure_ascii=False).encode())
    h.update(vectors)
    return h.hexdigest()


def pack(catalogue, revision, encoder):
    import numpy as np
    source = lines(catalogue)
    vectors = [encoder.document("", line) for group in source.values() for _, line in group]
    table = find.normalise(np.stack(vectors), WIDTH).astype("<f2")
    raw = table.tobytes()
    return dict(version=1, revision=revision, sha256=digest(catalogue, source, raw),
                vectors=base64.b64encode(raw).decode("ascii"))


class Excerpts:
    def __init__(self, obj, catalogue, revision):
        import numpy as np
        self.source = lines(catalogue)
        raw = base64.b64decode(obj["vectors"], validate=True)
        if (obj["version"] != 1 or obj["revision"] != revision
                or obj["sha256"] != digest(catalogue, self.source, raw)):
            raise ValueError("Rebuild excerpts for this catalogue and encoder")
        table = np.frombuffer(raw, dtype="<f2").reshape(-1, WIDTH)
        if not np.all(np.isfinite(table)) or len(table) != sum(map(len,self.source.values())):
            raise ValueError("Invalid excerpt index")
        self.documents = {}
        start = 0
        for key, group in self.source.items():
            self.documents[key] = table[start:start+len(group)]
            start += len(group)

    def choose(self, key, vector):
        values = find.score({"query":self.documents[key]}, {"query":vector})
        return int(values.argmax())

    def evidence(self, key, vector):
        field, text = self.source[key][self.choose(key, vector)]
        return {"source":field, "text":text}
