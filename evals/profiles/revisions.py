"""Blind follow-up on the reviewed edits, mixed with an equal number of unchanged items."""
from collections import Counter
import json
from random import Random

from .content import HERE, OUT, records, dumps, score, sha256


def packet():
    old, new = records(), records(revision=True)
    rng = Random(12202618)
    data = []
    for kind in ("later", "notes1", "notes2"):
        changes = [uid for uid in old[kind] if old[kind][uid] != new[kind][uid]]
        flagged = score(kind, HERE/(kind+"-votes.json"))["review"]
        assert set(changes) == set(flagged)
        clean = [uid for uid in old[kind] if uid not in flagged]
        for uid in changes + rng.sample(clean, len(changes)):
            item, truth = new[kind][uid]
            row = item | {"id": rng.randbytes(7).hex()}
            data.append((row, truth | {"changed":uid in changes, "kind":kind}))
    rng.shuffle(data)
    path = OUT/"followup-masked.jsonl"
    raw = "".join(dumps(row)+"\n" for row, _ in data)
    if path.exists() and path.read_text() != raw:
        raise ValueError("Item packet changed")
    path.write_text(raw)
    return data, sha256(raw.encode()).hexdigest()


def assess(data, votes):
    if set(votes) != {row["id"] for row,_ in data}:
        raise ValueError("Responses do not match the packet")
    counts = Counter()
    review = {}
    for row, expected in data:
        uid = row["id"]
        answer = votes[uid]
        kind = "later" if "choices" in row else "notes"
        group = kind + ("_edited" if expected["changed"] else "_unchanged")
        assert set(answer) == {"answer","issue"} and type(answer["answer"]) is int
        assert type(answer["issue"]) is str and -1 <= answer["answer"] <= (2 if kind=="later" else 1)
        matched = answer["answer"] == expected["answer"]
        counts[group+"_total"] += 1
        counts[group+"_matched"] += int(matched)
        if answer["issue"] or not matched:
            review[uid] = dict(expected=expected, received=answer)
    return dict(counts=counts, review=review)


if __name__ == "__main__":
    dataset, digest = packet()
    print(len(dataset), "items", digest)
    path = HERE/"followup-votes.json"
    if path.exists():
        print(json.dumps(assess(dataset,json.loads(path.read_text())), indent=2))
