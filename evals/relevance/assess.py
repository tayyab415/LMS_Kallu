"""Complete-cue hits, matched negative controls and recording-disjoint threshold selection."""
from math import isfinite, nextafter

from evals.pause import scoring

CANDIDATES = ("cosine","pair")


def row(case, scores, kind):
    times = scores["periods"]
    xs = scores["cosine"] if kind=="cosine" else scores["logit"]
    if not (kind in ("cosine","pair","reverse") and len(xs)==len(times)<=6 and all(map(isfinite,xs))):
        raise ValueError("Invalid scoring input")
    if any(not 0<=a<=b<c<=case["at"] for a,b,c in times):
        raise ValueError("Evidence beyond the pause")
    if kind=="reverse":
        xs = xs[::-1]
    order = sorted(range(len(xs)),key=lambda i:-xs[i])[:3]
    hits = [times[i] for i in order]
    cue = case["target"]
    return dict(**case, results=hits,scores=[max(xs)]*len(hits),
                relevant=[bool(cue and a<=cue[0] and c>=cue[1]) for a,_,c in hits])


def choose(events, archive):
    """Fit a question-level cutoff. Exclude teachers' labels outside this fitting fold."""
    obs = [e["scores"][0] for e in events if e["scores"]]
    if not obs or len(archive)!=len(events):
        raise ValueError("Empty or unmatched training data")
    for e, a in zip(events,archive,strict=True):
        if any(e[k]!=a[k] for k in ("id","case","lesson")):
            raise ValueError("Mismatched training cases")
    floor = max(0,scoring.score(archive)["hit"]-1)
    limit = scoring.score(scoring.decide(events,min(obs)))["hit"]
    thresholds = set(obs) | {nextafter(max(obs),float("inf"))}
    def merit(t):
        s = scoring.score(scoring.decide(events,t))
        return (s["hit"]>=min(floor,limit), round(s["utility"],12),
                -s["early_suggestions"],-s["absent_suggestions"],t)
    return dict(minimum=max(thresholds,key=merit),floor=floor,attainable=limit,shortfall=max(0,floor-limit))


def out_of_fold(events, archive):
    """Keep original event order, including each earlier and later pair."""
    folds = {}
    for lesson in sorted({e["lesson"] for e in events}):
        def other(items):
            return [x for x in items if x["lesson"]!=lesson]
        folds[lesson] = choose(other(events),other(archive))
    return folds


def labels(events, settings):
    return [scoring.decide([row],settings[row["lesson"]]["minimum"])[0] for row in events]


def evaluate(results, baseline, minimums, locked=None):
    trials = ("request","id","lesson","language","case","at","target")
    examples = [{k:r[k] for k in trials} for r in baseline["archive"]]
    scores = {}
    for k in (*CANDIDATES,"reverse"):
        scores[k] = [row(e,sc,k) for e,sc in zip(examples,results,strict=True)]
    for r,sc in zip(baseline["archive"],results,strict=True):
        assert r["results"]==sc["periods"][:3]
        assert len(sc["periods"])==len(sc["logit"])==len(sc["cosine"])
        assert len(sc["periods"])>=sc["truncated"]>=0
        assert all(abs(a-b)<1e-6 for a,b in zip(r["scores"],sc["cosine"][:3],strict=True))
        assert all(x>=y for x,y in zip(sc["cosine"],sc["cosine"][1:]))
    judged = {k:scoring.decide(baseline[k],minimums[k]) for k in ("archive","all","peak")}
    judged["pair_all"] = scoring.decide(scores["pair"],-float("inf"))
    folds = {}
    if locked is None:
        folds = {k:out_of_fold(scores[k],judged["archive"]) for k in CANDIDATES}
        for k in (*CANDIDATES,"reverse"):
            judged[k] = labels(scores[k],folds[k if k in CANDIDATES else "pair"])
        final = {k:choose(scores[k],judged["archive"]) for k in CANDIDATES}
    else:
        validate(locked)
        final = locked
        for k in (*CANDIDATES,"reverse"):
            judged[k] = scoring.decide(scores[k],final[k if k in CANDIDATES else "pair"]["minimum"])
    assert all(x["shown"]==y["shown"] for x,y in zip(judged["reverse"],judged["pair"],strict=True))
    return dict(methods={k:scoring.describe(v) for k,v in judged.items()},
                matched={k:scoring.paired(judged["pair"],judged[k]) for k in ("archive","cosine","peak")},
                folds=folds, settings=final, truncated=sum(r["truncated"] for r in results),
                pairs=sum(len(r["periods"]) for r in results))


def screen(report, timing):
    overall = {k:v["overall"] for k,v in report["methods"].items()}
    a,b = overall["pair"],overall["archive"]
    return dict(coverage=a["hit"]>=24,gain=a["utility"]-b["utility"]>=.05,
                cosine=a["utility"]>overall["cosine"]["utility"],
                reverse=a["hit"]>overall["reverse"]["hit"],
                early=a["early_suggestions"]<b["early_suggestions"],
                absent=a["absent_suggestions"]<b["absent_suggestions"],
                latency=timing["pair_ms"]["median"]<400 and timing["total_ms"]["median"]<500)


def validate(locked):
    if (not isinstance(locked,dict) or set(locked)!=set(CANDIDATES) or
            any(not isinstance(v,dict) or type(v.get("minimum")) not in (float,int)
                or not isfinite(v["minimum"]) for v in locked.values())):
        raise ValueError("Use both fixed cutoffs")


def regression(report):
    methods = report["methods"]
    a,b = methods["pair"]["overall"],methods["archive"]["overall"]
    return dict(coverage=a["hit"]>=b["hit"],gain=a["utility"]-b["utility"]>=.05,
                early=a["early_suggestions"]<=a["before"]/4,
                absent=a["absent_suggestions"]<=a["absent"]/4,
                groups=all(v["hit"]>=methods["archive"][field][name]["hit"]-2
                           for field in ("instructor","language") for name,v in methods["pair"][field].items()))
