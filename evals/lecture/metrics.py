"""Timestamp scoring independent of the search implementation. Keep top results for recounts."""
from __future__ import annotations

from collections import Counter
from math import inf
import numpy as np


def entry(case,hits,targets):
    truth=None
    if case["kind"]!="unknown":
        section=targets[case["lesson"],case["topic"]]
        truth=(case["lesson"],case["at"],section["start"],section["end"])
    return {"id":case["id"],"kind":case["kind"],"target":truth,
            "top":[[h.passage.lesson,h.passage.at,h.start,h.end,h.score] for h in hits]}


def measures(row,threshold):
    target=row["target"]
    shown=[h for h in row["top"] if h[-1]>=threshold][:3]
    if target is None:
        return {"suggested":int(bool(shown))}
    lid,second,start,end=target
    same=[t for name,t,*_ in shown if name==lid]
    errors=[abs(t-second) if name==lid else inf for name,t,*_ in shown]
    correct=next((i+1 for i,e in enumerate(errors) if e<=30),None)
    return {"first":int(correct==1),"hit":int(correct is not None),
            "covers":int(any(name==lid and a<=second<b for name,_,a,b,_ in shown)),
            "within15":int(any(e<=15 for e in errors)),
            "section":int(any(start<=t<end for t in same)),
            "video":int(bool(same)),"shown":int(bool(shown)),
            "rr":(1/correct if correct else 0.)}


def total(rows,threshold):
    known=unknown=0
    t=Counter()
    for row in rows:
        if row["target"] is None:
            unknown+=1
        else:
            known+=1
        t.update(measures(row,threshold))
    return dict(known=known,unknown=unknown,
                **{field:t[field] for field in ("first","hit","within15","covers","section","video","shown","suggested")},
                mrr3=t["rr"]/max(1,known),incorrect_first=t["shown"]-t["first"])


def summary(rows,threshold):
    groups={author:[r for r in rows if r["target"] and r["target"][0].startswith(prefix)]
            for author,prefix in (("Purohit","gp"),("3Blue1Brown","t"))}
    return dict(raw=total(rows,-inf),visible=total(rows,threshold),threshold=threshold,
                by_kind={kind:total([r for r in rows if r["kind"]==kind],threshold)
                         for kind in ("en","hi","hinglish","visual")},
                by_teacher={author:total(group,threshold) for author,group in groups.items()},
                raw_by_teacher={author:total(group,-inf) for author,group in groups.items()})


def tune(rows):
    """The highest score on an acceptable target or on a negative is a change point."""
    known=sum(r["target"] is not None for r in rows)
    unknown=len(rows)-known
    if not known or not unknown:
        raise ValueError("Threshold needs known and missing topics")
    changes=Counter()
    for row in rows:
        if not row["top"]:
            continue
        if row["target"] is None:
            changes[(row["top"][0][-1],"false")]+=1
        else:
            lid,at,*_=row["target"]
            for found,t,_,_,score in row["top"][:3]:
                if lid==found and abs(t-at)<=30:
                    changes[(score,"correct")]+=1
                    break
    points=sorted({v for v,k in changes},reverse=True)
    ceiling=max((h[-1] for r in rows for h in r["top"]),default=0.)
    best=(0,0,0)
    chosen=float(np.nextafter(ceiling,inf))
    hit=wrong=0
    for value in points:
        hit+=changes[value,"correct"]
        wrong+=changes[value,"false"]
        criterion=(hit*unknown-wrong*known,hit,-wrong)
        if criterion>best:
            chosen=value
            best=criterion
    return chosen


def balanced(visible):
    return (visible["hit"]/visible["known"]+1-visible["suggested"]/visible["unknown"])/2


def paired(control,other,base,threshold):
    if len(control)!=len(other):
        raise ValueError("Results missing")
    groups={}
    wins=losses=0
    for first,second in zip(control,other):
        if first["id"]!=second["id"] or first["target"]!=second["target"]:
            raise ValueError("Unpaired rows")
        if first["target"] is None:
            continue
        delta=measures(second,threshold)["hit"]-measures(first,base)["hit"]
        wins+=delta>0
        losses+=delta<0
        groups.setdefault(first["target"][0],[]).append(delta)
    a=np.asarray([(sum(g),len(g)) for g in groups.values()],dtype=np.float64)
    ix=np.random.default_rng(181226).integers(0,len(a),size=(10000,len(a)))
    draws=a[ix].sum(axis=1)
    interval=np.quantile(draws[:,0]/draws[:,1],[.025,.975])
    return dict(recordings=len(a),known=int(a[:,1].sum()),wins=wins,losses=losses,
                delta=float(a[:,0].sum()/a[:,1].sum()),interval=interval.tolist())
