"""Development only. Split the ranking features before comparing against new random worlds."""
from collections import Counter, defaultdict
import statistics

from evals.recs import metrics, baselines, splits
from evals.recs.runner import observed_counts
from learning import recommend as base


def features(catalog,state):
    """New signals are based entirely on the lessons, evidence and public course tags."""
    pool={c["id"]:c for c in catalog}
    lesson={l["id"]:cid for cid,c in pool.items() for l in base._lessons(c)}
    taught={k:set(base._course_skills(c)) for k,c in pool.items()}
    subjects={k:set(base._strs(c.get("skills"))) or s for k,s in taught.items() for c in [pool[k]]}
    recent=base._activity(state,lesson)
    interests=set(base._strs(state.get("interests")))
    groups={}
    for lid in recent:
        groups.setdefault(lesson[lid],len(groups))
    touched={k:.5**n for k,n in groups.items()}
    neighbours=defaultdict(set)
    for k,group in subjects.items():
        if base._available(pool[k]):
            for s in group:
                neighbours[s].update(group-{s})
    latest=Counter()
    for k,v in touched.items():
        for s in subjects[k]:
            latest[s]+=v
    norm=sum(touched.values()) or 1
    bridge=Counter()
    for s,v in latest.items():
        for other in neighbours[s]:
            bridge[other]+=v/max(1,len(neighbours[s]))
    evidence=base._evidence(state,base._index(catalog))
    rows={}
    for cid,score,order in base._context(catalog,state):
        targets=subjects[cid]
        relevant=targets|{r for l in base._lessons(pool[cid]) for r in base._strs(l.get("requires"))}
        hits=interests & taught[cid]
        recent_share=sum(latest[s] for s in sorted(relevant))/len(targets)/norm
        relation=sum(bridge[s] for s in sorted(targets))/len(targets)/norm
        goal=len(hits)/max(len(interests),1)
        focus=len(hits)/len(targets)
        loss=len(evidence["gap"] & targets)/len(targets)
        near=sum(len(neighbours[s] & interests)/max(1,len(interests)) for s in targets)/len(targets)
        ready=sum(set(base._strs(l.get("requires"))).issubset(evidence["met"]) and
                  l.get("skill") not in evidence["shown"] for l in pool[cid]["lessons"])/len(pool[cid]["lessons"])
        rows[cid]=dict(base=score,order=order,hits=hits,recent=recent_share,
            relation=relation,focus=focus,goal=goal,loss=loss,near=near,ready=ready)
    return rows


def order(rows, *, breadth=0, scale=1, protect=False, **weights):
    earned=set()
    scores={k:r["base"]*scale + sum(r[x]*w for x,w in weights.items()) for k,r in rows.items()}
    chosen=[]
    for i in range(min(len(scores),3)):
        def score(k):
            bonus=breadth*len(rows[k]["hits"]-earned) if i else 0.
            return round(scores[k]+bonus,8),rows[k]["order"]
        key=max(scores,key=score)
        if protect and i==0 and not rows[key]["hits"]:
            previous=max(scores,key=lambda k:(rows[k]["base"],rows[k]["order"]))
            if rows[previous]["hits"]:
                key=previous
        chosen.append(key)
        earned.update(rows[key]["hits"])
        scores.pop(key)
    return chosen


def settings():
    yield "before",{}
    for feature in ("recent","relation","focus","goal","near","loss","ready","breadth"):
        for value in (1,3,6):
            yield feature+str(value),{feature:value}
    for conf in (dict(recent=3,goal=1,focus=1),
                 dict(recent=4,focus=2,loss=2,ready=1),
                 dict(recent=6,relation=2,focus=2,loss=2,ready=1),
                 dict(recent=4,near=1,ready=1,relation=1),
                 dict(recent=4,focus=1,ready=1,loss=2,breadth=.7)):
        yield "+".join(f"{k}{v}" for k,v in conf.items()),conf


    # The first grid overrode the returning demo learner's new explicit
    # interest. Measure simpler blends and a rule retaining a direct top match.
    for conf in (dict(recent=1.5,focus=1.5,ready=1,breadth=.7),
                 dict(recent=3,focus=3,ready=1,breadth=.7),
                 dict(recent=4,ready=1,breadth=.8,protect=True),
                 dict(recent=6,ready=1,breadth=1,protect=True),
                 dict(recent=4,focus=1,ready=1,loss=2,breadth=.7,protect=True),
                 dict(recent=6,focus=2,ready=1,loss=2,breadth=1,protect=True),
                 dict(recent=5,ready=1,breadth=1,loss=2,protect=True),
                 dict(recent=5,ready=1,focus=1,breadth=1,protect=True)):
        yield "+".join(f"{k}{v}" for k,v in conf.items()),conf


def compare():
    spec,world,learners,cfg=splits.load_split("dev")
    ref=baselines.make_rec_hybrid(observed_counts(learners))
    cases=[(l,features(world.catalog,l["state"])) for l in learners]
    for name,setting in [("hybrid",None),*settings()]:
        actual=[]
        coverage=[]
        strata=defaultdict(list)
        for l,items in cases:
            selected=order(items,**setting) if setting is not None else ref(world.catalog,l["state"])
            score=metrics.ndcg_at_k(selected,l["gains"])
            actual.append(score)
            strata[l["cohort"]].append(score)
            possible=set().union(*(r["hits"] for r in items.values()))
            if possible:
                found=set().union(*(items[k]["hits"] for k in selected if k in items))
                coverage.append(len(found)/len(possible))
        yield dict(name=name,weights=setting,ndcg=statistics.mean(actual),goals=statistics.mean(coverage),
                   cohorts={k:statistics.mean(v) for k,v in strata.items()})


if __name__=="__main__":
    import json
    print(json.dumps(list(compare()),indent=2,sort_keys=True))
