"""Append-only, hash-chained receipts for the knowledge benchmark.

Each line of receipts.jsonl is one JSON object. `entry_hash` is the
SHA-256 of the canonical JSON of the entry without `entry_hash`, and each
entry names the previous entry's hash in `prev`. Editing or deleting an
earlier line breaks the chain, which `verify_chain` reports.
"""
import datetime as _dt
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RECEIPTS = HERE / "receipts.jsonl"

PROTOCOL_FILES = ["evals/knowledge/PROTOCOL.md", "evals/knowledge/config.json"]
CODE_FILES = PROTOCOL_FILES + [
    "evals/knowledge/data.py", "evals/knowledge/features.py", "evals/knowledge/models.py",
    "evals/knowledge/metrics.py", "evals/knowledge/receipts.py", "evals/knowledge/run.py",
    "tests/test_knowledge.py",
]
SELECTION = "evals/knowledge/results/dev/selected.json"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def hash_files(paths, root=ROOT):
    return {p: sha256_file(Path(root) / p) if (Path(root) / p).exists() else "missing" for p in paths}


def read_chain(path=None):
    path = Path(path or RECEIPTS)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def entry_hash(entry):
    body = {k: v for k, v in entry.items() if k != "entry_hash"}
    return hashlib.sha256(canonical(body).encode()).hexdigest()


def verify_chain(path=None):
    """Return a list of problems; empty means the chain is intact."""
    problems, prev = [], None
    for i, e in enumerate(read_chain(path)):
        if e.get("prev") != prev:
            problems.append(f"line {i + 1}: prev does not match line {i}")
        if entry_hash(e) != e.get("entry_hash"):
            problems.append(f"line {i + 1}: entry_hash mismatch")
        prev = e.get("entry_hash")
    return problems


def append(event, payload, path=None, now=None):
    chain = read_chain(path)
    problems = verify_chain(path)
    if problems:
        raise RuntimeError("receipt chain broken: " + "; ".join(problems))
    entry = {"event": event,
             "utc": now or _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
             "prev": chain[-1]["entry_hash"] if chain else None, **payload}
    entry["entry_hash"] = entry_hash(entry)
    with open(path or RECEIPTS, "a") as f:
        f.write(canonical(entry) + "\n")
    return entry


def last(event, path=None):
    for e in reversed(read_chain(path)):
        if e["event"] == event:
            return e
    return None


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "protocol":
        if last("protocol"):
            sys.exit("protocol already recorded")
        print(append("protocol", {"files": hash_files(PROTOCOL_FILES)})["entry_hash"])
    else:
        print(verify_chain() or "chain ok")
