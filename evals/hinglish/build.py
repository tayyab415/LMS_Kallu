"""Rebuild the romanized-Hindi retrieval test described in arXiv 2612.23682.

The paper's own query file is not public, so this follows its recipe on public data:
IndicQA Hindi questions and passages (CC BY 4.0), chunked to 900 characters with
150 overlap, mixed with 50,000 sampled MIRACL Hindi passages (Apache 2.0).
Romanized questions come from ai4bharat/IndicQA-romanized, not from us.

Output goes to .local/hinglish/ (not committed). Run: python3 -m evals.hinglish.build
"""
import gzip
import hashlib
import json
import random
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / ".local/hinglish/raw"
OUT = ROOT / ".local/hinglish"
SIZE, OVERLAP, DISTRACTORS, SEED = 900, 150, 50_000, 20261221


def chunks(text):
    step = SIZE - OVERLAP
    out, start = [], 0
    while True:
        out.append((start, text[start:start + SIZE]))
        if start + SIZE >= len(text):
            return out
        start += step


def main():
    data = json.loads((RAW / "indicqa.hi.json").read_text())["data"]
    roman = pd.read_parquet(RAW / "rom_hi.parquet")
    corpus, queries, row = [], [], 0
    for c, article in enumerate(data):
        for p, para in enumerate(article["paragraphs"]):
            parts = chunks(para["context"])
            # Every article in this release has one paragraph. A later paragraph would get its
            # own number, so two passages can never share an id.
            name = f"iq{c}" if p == 0 else f"iq{c}.{p}"
            for k, (start, text) in enumerate(parts):
                corpus.append({"id": f"{name}#{k}", "title": "", "text": text})
            for qa in para["qas"]:
                r = roman.iloc[row]
                row += 1
                ans = qa["answers"][0] if qa["answers"] else {"text": ""}
                if not ans["text"].strip():
                    continue
                # The romanized release keeps question order and answer offsets.
                assert int(r["answers"]["answer_start"][0]) == ans["answer_start"], (row, qa["id"])
                a, b = ans["answer_start"], ans["answer_start"] + len(ans["text"].strip())
                gold = [f"{name}#{k}" for k, (s, t) in enumerate(parts) if s <= a and b <= s + len(t)]
                if not gold:
                    continue
                queries.append({"id": f"q{row - 1}", "context": c, "native": qa["question"].strip(),
                                "roman": str(r["question"]).strip(), "answer": ans["text"].strip(),
                                "gold": gold})
    assert row == len(roman)
    gold_chunks = len(corpus)

    pool = []
    for i in (0, 1):
        with gzip.open(RAW / f"miracl-hi-{i}.jsonl.gz", "rt") as f:
            pool.extend(f)
    for line in random.Random(SEED).sample(pool, DISTRACTORS):
        d = json.loads(line)
        corpus.append({"id": "m" + d["docid"], "title": d["title"], "text": d["text"]})

    # Split by source article so no passage is shared between tuning and reporting.
    order = sorted({q["context"] for q in queries})
    random.Random(SEED).shuffle(order)
    dev = set(order[: len(order) * 4 // 10])
    for q in queries:
        q["split"] = "dev" if q["context"] in dev else "test"

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "corpus.jsonl").write_text("".join(json.dumps(d, ensure_ascii=False) + "\n" for d in corpus))
    (OUT / "queries.jsonl").write_text("".join(json.dumps(q, ensure_ascii=False) + "\n" for q in queries))
    digest = hashlib.sha256((OUT / "corpus.jsonl").read_bytes() + (OUT / "queries.jsonl").read_bytes()).hexdigest()
    info = {"gold_chunks": gold_chunks, "corpus": len(corpus), "queries": len(queries),
            "dev": sum(q["split"] == "dev" for q in queries),
            "test": sum(q["split"] == "test" for q in queries), "sha256": digest}
    (OUT / "build.json").write_text(json.dumps(info, indent=1))
    print(info)


if __name__ == "__main__":
    main()
