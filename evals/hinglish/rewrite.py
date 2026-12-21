"""Rewrite every typed question into the Devanagari words the passages use.

This is the product's own step (learning.hinglish.Lexicon), run here once so the rewritten
questions can be encoded ahead of scoring. The word list comes from the passages only.
Writes `rewrite`, `human_rewrite` and `mixed_rewrite` into .local/hinglish/queries.jsonl.
Run after build, typed and mixed: python3 -m evals.hinglish.rewrite
"""
import json
from pathlib import Path

from learning import hinglish
from . import score as S

OUT = Path(__file__).resolve().parents[2] / ".local/hinglish"
CONFIG = json.loads((Path(__file__).resolve().parent / "config.json").read_text())
FIELDS = {"roman": "rewrite", "human": "human_rewrite", "mixed": "mixed_rewrite"}


def main():
    path = OUT / "queries.jsonl"
    queries = [json.loads(l) for l in path.read_text().splitlines()]
    docs = [json.loads(l) for l in (OUT / "corpus.jsonl").read_text().splitlines()]
    lex = hinglish.Lexicon.from_texts(S.text(d) for d in docs)
    for q in queries:
        for typed, rewritten in FIELDS.items():
            q[rewritten] = lex.native(q[typed], CONFIG["lexicon_weight"])
    path.write_text("".join(json.dumps(q, ensure_ascii=False) + "\n" for q in queries))
    for q in [q for q in queries if q["split"] == "dev"][:5]:
        for typed, rewritten in FIELDS.items():
            print(q[typed], "->", q[rewritten])


if __name__ == "__main__":
    main()
