"""Test how much the retrieval question adds beyond the pause position."""
from __future__ import annotations

import numpy as np

from . import metrics, queries, timelines


def decoys(rows):
    """Swap in a request of the same kind from another recording. No query text inspection."""
    groups={}
    for i,row in enumerate(rows):
        if row["lesson"] is not None:
            groups.setdefault(row["kind"],{}).setdefault(row["lesson"],[]).append(i)
    other={}
    for bucket in groups.values():
        recordings=sorted(bucket)
        if len(recordings)<2:
            raise ValueError("Need more than one recording for each type of query")
        for i,name in enumerate(recordings):
            mates=bucket[recordings[(i+1)%len(recordings)]]
            for j,position in enumerate(bucket[name]):
                other[position]=mates[j%len(mates)]
    return other


def check(collection,rows,q,split,threshold):
    catalog=timelines.lessons()
    target=queries.targets(split)
    other=decoys(rows)
    results={}
    for delay in (0,120):
        for i,row in enumerate(rows):
            lid=row["lesson"]
            if lid is None:
                continue
            end=target[lid,row["topic"]]["end"]
            cutoff=min(catalog[lid]["duration"],end+delay)
            view=collection.select(lid,cutoff)
            newest=np.array([w.at for w in view.items])
            scores=view.cosine("gemma",q[[i,other[i]]])
            for k,values in (("latest",newest),("actual",scores[0]),("swapped",scores[1])):
                key=f"{k}-{delay}"
                hits=view.rank(values)
                assert all(h.end<=cutoff and h.passage.lesson==lid for h in hits)
                record=metrics.entry(row,hits,target)
                record["cutoff"]=cutoff
                if k=="swapped":
                    record["substitute"]=rows[other[i]]["id"]
                results.setdefault(key,[]).append(record)
    missing=[i for i,r in enumerate(rows) if r["lesson"] is None]
    by_negative={rows[i]["id"]:{"half":[],"end":[]} for i in missing}
    for lid,data in sorted(catalog.items()):
        for stage,portion in (("half",.5),("end",1.)):
            view=collection.select(lid,data["duration"]*portion)
            matrix=view.cosine("gemma",q[missing])
            for i,v in zip(missing,matrix,strict=True):
                if view.rank(v,minimum=threshold):
                    by_negative[rows[i]["id"]][stage].append(lid)
    raw={"known":results,"absent":by_negative,"lectures":len(catalog)}
    return recount(raw,threshold),raw


def recount(data,threshold):
    report={}
    for key,rows in data["known"].items():
        # The nearest-in-time baseline always returns its suggestions.
        report[key]=metrics.summary(rows,0 if key.startswith("latest") else threshold)
    for delay in (0,120):
        actual=data["known"][f"actual-{delay}"]
        report[f"query_vs_recency-{delay}"]=metrics.paired(
            data["known"][f"latest-{delay}"],actual,0,threshold)
        report[f"query_vs_swapped-{delay}"]=metrics.paired(
            data["known"][f"swapped-{delay}"],actual,threshold,threshold)
    for stage in ("half","end"):
        flags=[len(r[stage]) for r in data["absent"].values()]
        report[stage]=dict(requests=len(flags),pairs=len(flags)*data["lectures"],
                           pairs_with_match=sum(flags),any_match=sum(bool(n) for n in flags))
    return report
