"""Precommitted second look at query phrasing. Offline, aggregate-only."""
from __future__ import annotations

from collections import Counter
from pathlib import Path
import argparse
import json
import re
import unicodedata

import numpy as np

from evals.find import run as first
from learning import find

HERE = Path(__file__).resolve().parent
LOCK = HERE/"lock.json"
OUT = HERE/"results.json"
PROBES = HERE/"queries.json"
TRIAL = "interleaved768"
PRIOR = first.read(first.LOCK)["selected"]
CONTROLS = ["bm25","speech768","notes256","combined768","pooled256","video768","backward768","caption768"]
CACHE = first.CACHE/"discovery.npz"


def files():
    if first.digest(PROBES)!="1a5a9beee01bebe48395b82f7e417cff5072080b4d9caa513941d05c55ed73da":
        raise ValueError("New queries changed")
    if first.fingerprint()!=first.read(first.LOCK)["files"]:
        raise ValueError("Baseline changed")
    return {p.name:first.digest(p) for p in
            (PROBES, HERE/"PROTOCOL.md",Path(__file__),first.LOCK,first.RESULTS/"test.json")}


def canonical(q):
    return re.sub("[^\\w]+","",unicodedata.normalize("NFKC",q).casefold())


def audit(rows):
    assert len(rows)==len({r["id"] for r in rows})==len({canonical(r["query"]) for r in rows})==138
    assert Counter(r["kind"] for r in rows)==dict(en=18,hi=18,hinglish=18,visual=54,unknown=30)
    for r in rows:
        assert bool(r["targets"])==(r["kind"]!="unknown")
        assert set(r["targets"])<=set(first.LABELS) and len(r["query"])<=180
    for visual in (True,False):
        assert Counter(r["targets"][0] for r in rows if r["targets"]
                       and (r["kind"]=="visual")==visual)==Counter(first.LABELS)
    older={canonical(r["query"]) for k in ("dev","test") for r in first.read(first.PROBES/(k+".json"))}
    return [canonical(r["query"]) not in older for r in rows]


def queries(rows,verify):
    if not CACHE.is_file():
        if verify:
            raise ValueError("No cached results")
        e=first.Encoder()
        data={m:np.stack([getattr(e,m)(r["query"].strip()) for r in rows]) for m in ("query","similar")}
        np.savez(CACHE,**data,stamp=first.digest(PROBES))
    with np.load(CACHE,allow_pickle=False) as z:
        if z["stamp"].item()!=first.digest(PROBES):
            raise ValueError("Stale query cache")
        return dict(z)


def decide(totals):
    a,b=(totals[k] for k in (TRIAL,PRIOR))
    return (a["known"]["right3_after_filter"]-b["known"]["right3_after_filter"]>=3 and
            a["known"]["shown_right"]>=b["known"]["shown_right"]-2 and
            a["unknown"]["returned"]<=b["unknown"]["returned"]+2)


def report(details, use):
    subset={k:[x for x,b in zip(rows,use) if b] for k,rows in details.items()}
    dev=first.read(first.RESULTS/"dev.json")["methods"]
    totals={k:first.summarise(v,dev[k]["minimum"]) for k,v in subset.items()}
    intervals={}
    for metric in ("kept1","kept3","hit1","hit3"):
        def view(name):
            return [dict(x,hit1=x[metric]) for x in subset[name]]
        intervals[metric]=first.interval(view(TRIAL),view(PRIOR))
    return dict(methods=totals,switch=decide(totals),intervals=intervals)


def evaluate(verify):
    if not __debug__ or first.read(LOCK)!=files():
        raise ValueError("Check the lock and Python flags")
    if OUT.exists()!=verify:
        raise ValueError("One fresh score only, then use verify")
    raw=first.read(PROBES)
    unseen=audit(raw)
    q=queries(raw,verify)
    features=first.features()
    choices=dict(first.specs())
    dev=first.read(first.RESULTS/"dev.json")["methods"]
    details,assets={},{}
    for k in (*CONTROLS,PRIOR,TRIAL):
        threshold=dev[k]["minimum"]
        if k=="bm25":
            matrix=first.controls([x["query"] for x in raw])[k]
        else:
            spec=choices[k]
            m=find.fuse(features,**spec)
            data=find.pack(first.LABELS,m,spec,threshold,first.REVISION,first.CATS.read_bytes())
            matrices=find.unpack(data,first.REVISION,first.CATS.read_bytes())
            matrix=find.score(matrices,q)
            assets[k]=data
            assert np.array_equal(matrix,find.score(m,q))
        pairs=first.hits(matrix,raw,k=="bm25")
        idx={v:i for i,v in enumerate(first.LABELS)}
        for case,r,s in zip(raw,pairs,matrix):
            shown=[key for key in r["top5"][:3] if float(s[idx[key]])>=threshold]
            r["kept1"]=int(bool(shown and shown[0] in case["targets"]))
            r["kept3"]=int(bool(set(shown)&set(case["targets"])))
        details[k]=pairs
    assert assets[PRIOR]==first.read(first.ASSET)
    measures=report(details,[True]*len(raw))
    subset=report(details,unseen) if not all(unseen) else None
    approved=measures["switch"] and (subset is None or subset["switch"])
    winner=TRIAL if approved else PRIOR
    stats=dict(primary=measures,overlap=len(raw)-sum(unseen),excluding_repeats=subset,
               selected=winner,cache_sha256=first.digest(CACHE),lock_sha256=first.digest(LOCK))
    if verify:
        assert stats==first.read(OUT) and assets[winner]==first.read(HERE/"selected.json")
    else:
        first.write(OUT,stats,True)
        first.write(HERE/"selected.json",assets[winner],True)
    for name,m in measures["methods"].items():
        print(name,m["known"]["shown_right"],m["known"]["right3_after_filter"],m["unknown"]["returned"])
    print(winner,"overlap",stats["overlap"],"paired",measures["intervals"]["kept3"])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["lock","test","verify"])
    p.add_argument("--confirm-holdout",action="store_true")
    args=p.parse_args()
    if args.action=="lock":
        first.write(LOCK,files(),True)
    elif args.action=="test" and not args.confirm_holdout:
        p.error("Requires explicit --confirm-holdout")
    else:
        evaluate(args.action=="verify")
