"""Independent matching judgements. A pair of voters must select the very same line."""
import argparse
from collections import Counter
import json

import numpy as np

from . import packet

METHODS=("first","last","visual","selected")
OUT=packet.HERE / "report.json"


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Duplicate review key")
    return dict(pairs)


def read_votes(rows, reader):
    path=packet.HERE / (reader+".json")
    responses=json.loads(path.read_bytes(),object_pairs_hook=unique)
    labels=packet.mask(rows, reader)[1]
    if responses.keys()!=labels.keys():
        raise ValueError("Missing or extra judgement")
    control=Counter()
    out=[None]*len(rows)
    for tag, result in responses.items():
        order=labels[tag]["order"]
        ix=labels[tag]["ix"]
        if (type(result) is not list or any(type(n) is not int or n not in range(len(order)) for n in result)
                or len(result)!=len(set(result))):
            raise ValueError("Expected distinct, zero-based excerpt IDs for "+tag)
        picked=out[ix]={order[j] for j in result}
        if "expected" in rows[ix]:
            gold=set(rows[ix]["expected"])
            control["total"]+=1
            control["matched"]+=int(picked==gold)
            control["absent_matched"]+=int(not gold and not picked)
    assert control["total"]==12 and all(v is not None for v in out)
    ok=control["matched"]>=10 and control["absent_matched"]>=5
    return [o for o,r in zip(out,rows,strict=True) if "expected" not in r],dict(control,qualified=ok,sha256=packet.digest(path))


def summarize(cases):
    def hits(name,field):
        return sum(row["choices"][name] in row[field] for row in cases)
    return dict(n=len(cases),set_agreement=sum(r["a"]==r["b"] for r in cases),
                no_consensus_line=sum(not r["joint"] for r in cases),
                **{field:{method:hits(method,field) for method in METHODS} for field in ("a","b","joint")})


def evaluate(replay):
    seal,rows=packet.verify(replay)
    a,ca=read_votes(rows,"a")
    b,cb=read_votes(rows,"b")
    cases=[dict(row,a=x,b=y,joint=x&y) for row,x,y in zip(seal["predictions"],a,b,strict=True)]
    groups={group:summarize([r for r in cases if group in r["flags"]])
            for group in ("primary","returned","earlier","unlabelled")}
    primary=[r for r in cases if "primary" in r["flags"]]
    by_kind={kind:summarize([r for r in primary if r["kind"]==kind]) for kind in ("en","hi","hinglish","visual")}
    assert len(primary)==108
    joint=groups["primary"]["joint"]
    reference=max(METHODS[:-1],key=joint.get)
    deltas=Counter()
    for row in primary:
        key=row["key"].split(".")[0]
        n=row["choices"]
        deltas[key]+=int(n["selected"] in row["joint"])-int(n[reference] in row["joint"])
    assert len(deltas)==18 and sum(deltas.values())==joint["selected"]-joint[reference]
    values=np.array([deltas[k] for k in sorted(deltas)])
    draws=np.random.default_rng(181226).choice(values,size=(10_000,len(values))).sum(axis=1)
    gates=dict(controls=ca["qualified"] and cb["qualified"],gain=sum(deltas.values())>=8,
               total=joint["selected"]>=60,
               categories=all(m["joint"]["selected"]>=m["joint"][reference]-2 for m in by_kind.values()))
    return dict(groups=groups,by_kind=by_kind,baseline=reference,controls={"a":ca,"b":cb},gates=gates,
                paired_delta=sum(deltas.values()),interval=np.quantile(draws,[.025,.975]).tolist(),
                ledger=packet.digest(packet.SEAL))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--record",action="store_true")
    p.add_argument("--replay",action="store_true")
    args=p.parse_args()
    if not __debug__:
        p.error("Assertions required")
    results=evaluate(args.replay)
    if args.record:
        with OUT.open("x") as f:
            json.dump(results,f,sort_keys=True,indent=2)
            f.write("\n")
    assert packet.read(OUT)==results
    print(results["groups"]["primary"],results["baseline"],results["interval"],results["gates"])
