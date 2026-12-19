"""Recompute the upper bootstrap endpoint without changing any frozen grader or rating."""
from __future__ import annotations

from . import judge
from .run import HERE, load, save, digest
from evals.workshop.judge import paired


def recalculate(mode, readers):
    result = judge.score(mode, readers)
    path = judge.REVIEWS / ("-".join([mode,*readers]) + ".json")
    if result != load(path):
        raise ValueError(f"Original results changed in {path.name}")
    # Use the same insertion order as the original sampler, before JSON key sorting.
    agreed = {arm:{k:all(r["grade"]=="pass" for r in rows) for k,rows in items.items()}
              for arm,items in result["votes"].items()}
    new = {}
    for arm, old in result["paired"].items():
        value = paired(agreed,arm,"candidate")
        if old | {"interval_hits":value["interval_hits"]} != value:
            raise ValueError("Contrast changed")
        assert old["interval_hits"][0] == value["interval_hits"][0]
        new[arm] = value
    return dict(source=path.name,sha256=digest(path),paired=new,
                qualified=[k for k,r in result["controls"].items() if r["qualified"]],
                passes={k:sum(m.values()) for k,m in agreed.items()})


def main():
    data = dict(note="Use zero-based indices 249 and 9749 of 10000 sorted draws. The archived "
                     "upper endpoint at 974 was the 9.75th percentile. Disregard old interval_hits.",
                panel=recalculate("panel",["r1","r2"]),
                seen=recalculate("seen",["r1","r2"]),
                seen_third=recalculate("seen",["r1","r2","r3"]))
    path = HERE/"recount.json"
    if path.exists():
        if load(path)!=data:
            raise ValueError("Archived recount changed")
    else:
        save(path,data)
    for name in ("panel","seen","seen_third"):
        print(name,data[name]["passes"],"calibrated",data[name]["qualified"])
        for arm,score in data[name]["paired"].items():
            print("candidate vs",arm,score["net"],score["interval_hits"],score["exact_two_sided"])


if __name__=="__main__":
    main()
