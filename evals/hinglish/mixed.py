"""Add a third typed form: Hindi mixed with English words, as in chat messages.

The paper's own questions are of this kind (38-44% of their words are English) but its file is
not public. Ours were written by a language model (Claude Sonnet, Dec 2026) from the Devanagari
questions under a fixed brief, without seeing a passage, an answer or any search result. No
native speaker has checked them; the paper's were checked by one. Treat this set as a
robustness check, not as the paper's test.

The written questions live in .local/hinglish/mixed.jsonl ({"id", "mixed"} per line).
Writes `mixed` into .local/hinglish/queries.jsonl and reports what share
of words are English dictionary words of 3 letters or more, the paper's own measure.
Run: python3 -m evals.hinglish.mixed
"""
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / ".local/hinglish"
DEVANAGARI = re.compile("[%s-%s]" % (chr(0x900), chr(0x97f)))


def word_list():
    """The system dictionary the saved figures used, or the smaller list this repo carries."""
    for path in (Path("/usr/share/dict/words"), ROOT / "learning/english.txt"):
        if path.exists():
            return path
    raise SystemExit("No English word list found.")


def english_share(texts, known):
    tokens = [w for t in texts for w in re.findall("[a-z]+", t.lower())]
    return sum(len(w) >= 3 and w in known for w in tokens) / len(tokens)


def main():
    written = {}
    for line in (OUT / "mixed.jsonl").read_text().splitlines():
        r = json.loads(line)
        written[r["id"]] = r["mixed"].strip()
    path = OUT / "queries.jsonl"
    queries = [json.loads(l) for l in path.read_text().splitlines()]
    missing = [q["id"] for q in queries if q["id"] not in written]
    bad = [i for i, t in written.items() if DEVANAGARI.search(t) or not t]
    assert not missing and not bad and len(written) == len(queries), (len(missing), len(bad), len(written))
    for q in queries:
        q["mixed"] = written[q["id"]]
    # Read everything that can fail before the question file is rewritten.
    words = word_list()
    known = {w.strip().lower() for w in words.read_text().splitlines()}
    info = json.loads((OUT / "build.json").read_text())
    info["english_word_share"] = {f: round(english_share([q[f] for q in queries], known), 3)
                                  for f in ("mixed", "human", "roman")}
    info["english_word_list"] = str(words.relative_to(ROOT)) if words.is_relative_to(ROOT) else str(words)
    path.write_text("".join(json.dumps(q, ensure_ascii=False) + "\n" for q in queries))
    (OUT / "build.json").write_text(json.dumps(info, indent=1))
    print(info["english_word_share"])
    for q in [q for q in queries if q["split"] == "dev"][:8]:
        print(q["native"], "|", q["mixed"])


if __name__ == "__main__":
    main()
