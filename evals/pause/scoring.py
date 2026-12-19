"""Compute the same counts from candidate confidence scores or archived decisions."""
from __future__ import annotations

from collections import defaultdict
from math import inf, nextafter
import numpy as np

from . import data, decision


def relevant(trial, hit):
    target = trial["target"]
    return bool(target and hit.passage.lesson==trial["lesson"] and hit.start<=target[0] and hit.end>=target[1])


def score(rows):
    positive = [r for r in rows if r["case"]=="after"]
    early = [r for r in rows if r["case"]=="before"]
    absent = [r for r in rows if r["case"]=="absent"]
    n,e,m = len(positive),len(early),len(absent)
    if not n or not e or not m:
        raise ValueError("Three nonempty trial groups are required")
    hit = sum(r["hit"] for r in positive)
    future = sum(r["shown"] for r in early)
    other = sum(r["shown"] for r in absent)
    return dict(known=n,hit=hit,first=sum(r["first"] for r in positive),
                shown=sum(r["shown"] for r in positive),before=e,early_suggestions=future,
                absent=m,absent_suggestions=other,utility=(2*hit/n+2-future/e-other/m)/4)


def preference(counts):
    return (round(counts["utility"],12),-counts["early_suggestions"],-counts["absent_suggestions"],
            counts["hit"])


def describe(trials):
    def grouped(field):
        values = defaultdict(list)
        for t in trials:
            values[t["lesson"][:2] if field=="instructor" else t[field]].append(t)
        return {k:score(v) for k,v in values.items()}
    return dict(overall=score(trials),**{key:grouped(key) for key in ("lesson","instructor","language")})


def scan(events):
    """Include all ties together. No arbitrary epsilon or floating-point downcast."""
    changes = defaultdict(lambda:[0,0,0])
    n = [0,0,0]
    high = []
    for item in events:
        t = ("after","before","absent").index(item["case"])
        n[t] += 1
        scores = item["scores"]
        high.extend(scores)
        choices = [s for s,h in zip(scores,item["relevant"],strict=True) if t or h]
        if choices:
            changes[max(choices)][t] += 1
    if min(n)==0:
        raise ValueError("Missing controls")
    events = [0,0,0]
    best = (.5,0,0,0)
    threshold = nextafter(max(high,default=1.),inf)
    for cutoff in sorted(set(high),reverse=True):
        events = [a+b for a,b in zip(events,changes[cutoff])]
        hits,early,absent = events
        val = round((2*hits/n[0]+2-early/n[1]-absent/n[2])/4,12)
        candidate = (val,-early,-absent,hits)
        if candidate>best:
            threshold,best = cutoff,candidate
    return threshold


def decide(events,threshold):
    result = []
    for item in events:
        flags = [flag for s,flag in zip(item["scores"],item["relevant"],strict=True) if s>=threshold]
        result.append(dict(id=item["id"],case=item["case"],language=item["language"],lesson=item["lesson"],
                           hit=any(flags),first=bool(flags and flags[0]),shown=bool(flags)))
    return result


def choose(methods):
    highest = max(preference(methods[k]["overall"])[0] for k in decision.RULES)
    return next(k for k in decision.RULES if preference(methods[k]["overall"])[0]+.020000000001>=highest)


def paired(candidate, baseline):
    changes = defaultdict(lambda:[0,0,0,0])
    for a,b in zip(candidate,baseline,strict=True):
        if not all(a[key]==b[key] for key in ("id","case","lesson","language")):
            raise ValueError("Unmatched rows")
        vals = changes[a["lesson"]]
        if a["case"]=="after":
            vals[0]+=int(a["hit"])-int(b["hit"])
            vals[1]+=int(a["first"])-int(b["first"])
        else:
            vals[2 if a["case"]=="before" else 3]+=int(a["shown"])-int(b["shown"])
    diff = np.array([changes[lid] for lid in sorted(changes)],float)
    diff /= np.array([12,12,12,6],float)
    diff = np.column_stack((diff,.5*diff[:,0]-.25*(diff[:,2]+diff[:,3])))
    rng = np.random.default_rng(data.SEED)
    draws = rng.integers(0,len(changes),size=(10_000,len(changes)))
    values = diff[draws].mean(axis=1)
    result = {}
    for j,metric in enumerate(("hit","first","early","absent","utility")):
        result[metric] = dict(delta=float(diff[:,j].mean()),
                              ci95=np.quantile(values[:,j],[.025,.975]).tolist())
    return result


def gates(methods, selected, latency):
    cand, old = methods[selected],methods["archive"]
    a,b = cand["overall"],old["overall"]
    if a["known"]!=96 or a["before"]!=96 or a["absent"]!=48:
        raise ValueError("Expected the entire test")
    return dict(gain=round(a["utility"]-b["utility"],12)>=.05, extra_hits=a["hit"]-b["hit"]>=8,
                early=a["early_suggestions"]<=min(24,b["early_suggestions"]+5),
                absent=a["absent_suggestions"]<=min(12,b["absent_suggestions"]+2),
                safety=all(v["hit"]>=old[name][k]["hit"]-2 for name in ("language","instructor")
                           for k,v in cand[name].items()),
                simple=round(a["utility"]-methods["individual"]["overall"]["utility"],12)>=0,
                warm=latency<500)
