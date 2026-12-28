"""Compare retrievers on the rebuilt typed-Hindi test.

python3 -m evals.hinglish.run dev            tune here, as often as needed
python3 -m evals.hinglish.run test           the 635 reporting questions; run once per frozen config
Every encoder with vectors under .local/hinglish/vec/ is scored. Results hold aggregates only.
"""
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np

from learning import hinglish
from . import score as S

HERE = Path(__file__).resolve().parent
CONFIG = json.loads((HERE / "config.json").read_text())


def encoders():
    return sorted(p.name[: -len(".corpus.npy")] for p in S.VEC.glob("*.corpus.npy"))


# Typed sets: label suffix, question field, rewritten field. The first is the headline set.
TYPED = [("typed question", "human", "human_rewrite"),
         ("typed question, mixed with English", "mixed", "mixed_rewrite"),
         ("typed question, lookalike spellings", "roman", "rewrite")]


def main(split):
    docs, queries, ids = S.load()
    keep = [i for i, q in enumerate(queries) if q["split"] == split]
    qs = [queries[i] for i in keep]
    index = hinglish.KeyIndex([S.text(d) for d in docs], pair=CONFIG["pair"])
    words = S.BM25([hinglish.words(S.text(d)) for d in docs])
    w = CONFIG["weight"]
    key_native = [index.scores(q["native"]) for q in qs]
    runs = {
        "keyword, Devanagari question": [words.rank(hinglish.words(q["native"])) for q in qs],
        "sound keys, Devanagari question": [S.top(k) for k in key_native],
    }
    keyed = {}
    for label, field, _ in TYPED:
        keyed[field] = [index.scores(q[field]) for q in qs]
        runs[f"keyword, {label}"] = [words.rank(hinglish.words(q[field])) for q in qs]
        runs[f"sound keys, {label}"] = [S.top(k) for k in keyed[field]]
    for name in encoders():
        corpus = np.load(S.VEC / f"{name}.corpus.npy", mmap_mode="r").astype(np.float32)
        sim = lambda f: np.load(S.VEC / f"{name}.q.{f}.npy")[keep].astype(np.float32) @ corpus.T
        native = sim("native")
        runs[f"{name}, Devanagari question"] = [S.top(s) for s in native]
        runs[f"{name} + Orbit layer, Devanagari question"] = [
            S.top(hinglish.blend([a], k, w)) for a, k in zip(native, key_native)]
        del native
        for label, field, rewritten in TYPED:
            if not (S.VEC / f"{name}.q.{field}.npy").exists():
                continue
            typed, fixed = sim(field), sim(rewritten)
            runs[f"{name}, {label}"] = [S.top(s) for s in typed]
            runs[f"{name}, {label}, rewritten"] = [S.top(s) for s in fixed]
            runs[f"{name} + Orbit layer, {label}"] = [
                S.top(hinglish.blend([a, b], k, w)) for a, b, k in zip(typed, fixed, keyed[field])]
            del typed, fixed
        del corpus
    table = {name: S.summary(run, qs, ids, split) for name, run in runs.items()}
    for name, row in sorted(table.items(), key=lambda kv: -kv[1]["ndcg10"]):
        print(f'{row["ndcg10"]:.4f}  {row["recall100"]:.4f}  {row["top3"]:.4f}  {name}')
    digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]
    root = HERE.parents[1]
    out = {"split": split, "questions": len(qs), "passages": len(docs), "config": CONFIG,
           "files": {"learning/hinglish.py": digest(root / "learning/hinglish.py"),
                     "learning/english.txt": digest(root / "learning/english.txt"),
                     "queries": digest(root / ".local/hinglish/queries.jsonl"),
                     "corpus": digest(root / ".local/hinglish/corpus.jsonl")},
           "evaluated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "methods": table, "paired": {}}
    for label, _, _ in TYPED:
        ours = CONFIG["ours"].replace("typed question", label)
        same = [n for n in runs if n != ours and (n.endswith(label) or n.endswith(label + ", rewritten"))]
        for name in same if ours in runs else []:
            d, ci = S.paired(runs[ours], runs[name], qs, ids, split)
            out["paired"][name] = {"against": ours, "ours_minus": d, "interval95": ci}
    native = CONFIG.get("ours_native")
    for name, run in runs.items():
        if native in runs and name != native and name.endswith("Devanagari question"):
            d, ci = S.paired(runs[native], run, qs, ids, split)
            out["paired"][name] = {"against": native, "ours_minus": d, "interval95": ci}
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / f"{split}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    return out


if __name__ == "__main__":
    split = sys.argv[1]
    if split == "test" and "--confirm" not in sys.argv:
        raise SystemExit("The reporting split is scored once per frozen config. Add --confirm.")
    main(split)
