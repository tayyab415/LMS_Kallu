"""Provide a private, temporally systematic sample to an independent reader."""
from collections import Counter
from pathlib import Path

from . import generate, source
from .smoke import CACHE, HERE, read, put, sha

PACKET = CACHE/"audit"
SCORES = HERE/"review.json"


def samples(records, indexed):
    for lid in records:
        group = [k for k,v in indexed.items() if v.interval.lesson==lid]
        for i in (1,2,3):
            yield group[len(group)*i//4]


def audit():
    records = source.recordings()
    indexed = source.cells(records)
    notes = generate.verified(records,indexed)
    tasks = []
    mapping = {}
    for key in samples(records,indexed):
        e = indexed[key]
        short = sha(("inspect-"+key).encode())[:10]
        mapping[short] = key
        files = []
        for i,j in enumerate(e.slots):
            image = short+f"-{i}.png"
            files.append(image)
            path = PACKET/image
            data = records[e.interval.lesson].png(j)
            if path.exists():
                if data != path.read_bytes():
                    raise ValueError("Audit picture changed")
            else:
                path.write_bytes(data)
        tasks.append(dict(id=short,fragment=e.excerpt,pictures=files,**notes[key]))
    return sorted(tasks, key=lambda r:r["id"]), mapping


def verify(tasks):
    values = read(SCORES)
    assert values.keys() == {t["id"] for t in tasks}
    stats = {}
    for name in generate.EMPTY:
        tally = Counter()
        for t in tasks:
            row = values[t["id"]]
            assert row.keys()=={"idea","scene","why"} and row["why"].strip()
            assert row[name] in ("supported","uncertain","wrong","blank")
            assert (row[name]=="blank")== (not t[name])
            tally[row[name]] += 1
        stats[name] = dict(tally)
    return stats


if __name__ == "__main__":
    PACKET.mkdir(parents=True,exist_ok=True)
    tasks, mapping = audit()
    path = PACKET/"inputs.json"
    if path.exists():
        assert read(path)==tasks
    else:
        put(path,tasks)
    print(len(tasks), "intervals",sum(len(t["pictures"]) for t in tasks),"images",sha(path.read_bytes()))
    if SCORES.exists():
        print(verify(tasks))
