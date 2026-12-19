"""Private assessment of two app rankers and one population baseline. No learner traffic."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import mean

from evals.recs import baselines, metrics, population, rules, runner, splits, world
from evals.transfer.run import ROOT, digest, dumps, load, save, utc
from learning import recommend as original, suggestions

HERE=Path(__file__).resolve().parent
LOCK=HERE/"rank-freeze.json"
FINAL=HERE/"ranking.json"
CONDITIONS=("before","candidate","hybrid","no_interests","no_activity","swap_interests")
MEASURES=("ndcg","hit","next_hit","distinct_subjects","interest_recall")


def fingerprint():
    files=[Path(m.__file__) for m in (baselines,metrics,population,rules,runner,splits,world,original,suggestions)]
    files+=[Path(__file__),HERE/"PROTOCOL.md",HERE/"RANKING.md",HERE/"tune.py",HERE/"tuning.json"]
    return {str(p.relative_to(ROOT)):digest(p) for p in files}


def config(n):
    i=n%3
    return (world.WorldConfig(seed=18122060+n,n_domains=(6,8,10)[i],n_courses=(22,30,38)[i],
                              cross_domain_p=(.10,.18,.26)[i]),
            population.PopulationConfig(seed=19122060+n,n_per_cohort=24,noise_scale=1.15 if n%2 else 1.))


def overlap(learners,known):
    """IDs are random labels, not predictors. Empty cold starts will overlap by construction."""
    out=Counter()
    current=tuple(set() for _ in range(3))
    for item in learners:
        fields=(item["id"],dumps(item["state"]),dumps(item["state"]) if item["state"] else None)
        for i,(name,value) in enumerate(zip(("ids","states","nonempty_states"),fields)):
            if value is not None:
                out[name]+=int(value in known[i])
                current[i].add(value)
    for new,old in zip(current,known):
        old.update(new)
    return out


def check_picks(w,state,ranked,ev):
    hard,_=rules.check_rec(ranked,w.course_index,state.get("enrolled",[]),3)
    for key in ranked:
        if key not in w.course_index:
            continue
        c=w.course_index[key]
        if c.get("available", True) is False:
            hard.append(("unavailable",key))
        if all(ev.verified(l["skill"]) for l in c["lessons"]):
            hard.append(("known",key))
        if not any(l["id"] in rules.reachable(c,ev) and not ev.verified(l["skill"])
                   and l.get("available",True) for l in c["lessons"]):
            hard.append(("unreachable",key))
    return [fail[0] for fail in hard]


def summary(records):
    values={key:[row[key] for row in records if row[key] is not None] for key in MEASURES}
    return {key:mean(xs) if xs else None for key,xs in values.items()} | {
        "n":len(records), "interest_cases":len(values["interest_recall"]),
        "changed_sets":sum(r["set_changed"] for r in records),
        "changed_order_or_set":sum(r["changed"] for r in records)}


def one(w,learners):
    catalogue=w.catalog
    all_lessons=[x for c in catalogue for x in c["lessons"]]
    hybrid=baselines.make_rec_hybrid(runner.observed_counts(learners))
    states=[r["state"] for r in learners]
    initial=w.fingerprint(),population.population_fingerprint(learners)
    failures=Counter()
    risks=Counter()
    plans=0
    comparisons=[]
    cohort=defaultdict(list)
    by_system=defaultdict(list)
    ids=sorted(w.course_index)
    for i,student in enumerate(learners):
        state=states[i]
        ev=rules.Evidence(all_lessons,state)
        likes=set(state.get("interests",[]))
        # Set the common denominator before changes to the preferences.
        permitted=original.recommend(catalogue,state,len(catalogue))
        options=likes & {s for k in permitted for s in w.course_index[k]["skills"]}
        other=states[(i+len(states)//2+1)%len(states)].get("interests",[])
        old=permitted[:3]
        actual=suggestions.recommend(catalogue,state)
        altered=dict(no_interests=dict(state,interests=[]),no_activity=dict(state,activity=[]),
                     swap_interests=dict(state,interests=other))
        ranked=dict(before=old,candidate=actual,hybrid=hybrid(catalogue,state))
        for name,variant in altered.items():
            ranked[name]=suggestions.recommend(catalogue,variant)
        if actual!=suggestions.recommend(catalogue,state):
            failures["nondeterminism"]+=1
        if not set(actual)<=set(permitted):
            failures["eligibility"]+=1
        if actual:
            hidden=suggestions.recommend(catalogue,dict(state,hidden=actual[:1]))
            if actual[0] in hidden or not set(hidden)<=set(permitted):
                failures["hidden"]+=1
        for role in student["contexts"]:
            c=w.course_index[role["course"]]
            route=suggestions.plan(c,state,role["budget"],catalog=catalogue)
            problems,_,_=rules.check_plan(c,state,role["budget"],route,all_lessons)
            failures.update(p[0] for p in problems)
            spam=rules.seek_perturb(c,state)
            if route!=suggestions.plan(c,spam,role["budget"],catalog=catalogue):
                failures["plan_seek"]+=1
            if actual!=suggestions.recommend(catalogue,spam):
                failures["rank_seek"]+=1
            plans+=1
        record={}
        for name,order in ranked.items():
            problems=check_picks(w,state,order,ev)
            if name=="hybrid":
                risks.update(problems)
            else:
                failures.update(f"{name}.{code}" for code in problems)
            found={s for cid in order for s in w.course_index[cid]["skills"]}
            m=metrics.rank_metrics(order,student["future"],student["gains"])
            m.update(choices=order,
                     distinct_subjects=len({w.course_meta[k]["domain"] for k in order}),
                     interest_recall=len(options & found)/len(options) if options else None,
                     changed=order!=actual,set_changed=set(order)!=set(actual))
            by_system[name].append(m)
            cohort[(student["cohort"],name)].append(m)
            record[name]=m
        comparisons.append(record)
    if initial!=(w.fingerprint(),population.population_fingerprint(learners)):
        failures["input_mutation"]+=1
    return dict(world=initial[0],population=initial[1],plans=plans,failures=dict(failures),
                hybrid_flags=dict(risks),
                by_system={k:summary(ms)|metrics.coverage([r["choices"] for r in ms],ids)
                           for k,ms in by_system.items()},
                by_cohort={c:{n:summary(cohort[c,n]) for n in CONDITIONS[:3]} for c in population.COHORTS},
                prediction_hash=sha256(dumps(comparisons).encode()).hexdigest())


def paired(rows):
    """Resample whole catalogues, not 2,592 nominally independent people."""
    rng=Random(181226)
    n=len(rows)
    idx=[rng.choices(range(n),k=n) for _ in range(10000)]
    result={}
    for comparator in CONDITIONS:
        if comparator=="candidate":
            continue
        result[comparator]={}
        for key in (*MEASURES,"coverage"):
            diffs=[r["by_system"]["candidate"][key]-r["by_system"][comparator][key] for r in rows]
            samples=sorted(sum(diffs[i] for i in draw)/n for draw in idx)
            result[comparator][key]=dict(delta=mean(diffs),interval=[samples[249],samples[9749]],
                                          wins=sum(d>0 for d in diffs))
    return result


def compute():
    _,dev,seen,_=splits.load_split("dev")
    known=tuple(set() for _ in range(3))
    overlap(seen,known)
    labels=set(dev.course_index)
    intersections=Counter()
    rows=[]
    for n in range(12):
        wc,pc=config(n)
        w=world.build_world(wc)
        people=population.build_population(w,pc)
        intersections.update(overlap(people,known))
        intersections["course_ids"]+=len(labels & w.course_index.keys())
        labels.update(w.course_index)
        report=one(w,people)
        rows.append(report)
        print(n+1,"of 12, checks",report["failures"],flush=True)
    by_system={}
    for name in CONDITIONS:
        items=[r["by_system"][name] for r in rows]
        by_system[name]={k:mean(r[k] for r in items) for k in (*MEASURES,"coverage","concentration")}
        by_system[name].update({k:sum(r[k] for r in items) for k in
                                ("n","interest_cases","changed_order_or_set","changed_sets")})
        by_system[name]["pooled_interest_recall"]=sum(r["interest_recall"]*r["interest_cases"]
            for r in items)/sum(r["interest_cases"] for r in items)
    cohorts={c:{n:mean(r["by_cohort"][c][n]["ndcg"] for r in rows) for n in CONDITIONS[:3]}
             for c in population.COHORTS}
    return dict(overlap=dict(intersections),metrics=by_system,cohorts=cohorts,paired=paired(rows),
                plans=sum(r["plans"] for r in rows),failures=sum(sum(r["failures"].values()) for r in rows),
                worlds=rows)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=("dev","freeze","assess","verify"))
    p.add_argument("--confirm-holdout",action="store_true")
    opts=p.parse_args()
    if not __debug__:
        p.error("Requires assertions")
    if opts.mode=="dev":
        _,w,people,_=splits.load_split("dev")
        r=one(w,people)
        print(r["by_system"]["candidate"],r["failures"])
        assert not r["failures"]
    elif opts.mode=="freeze":
        save(LOCK,{"files":fingerprint(),"time":utc()})
    else:
        if load(LOCK)["files"]!=fingerprint():
            raise ValueError("Ranker or experiment changed")
        if opts.mode=="assess":
            if not opts.confirm_holdout or FINAL.exists():
                raise ValueError("Requires --confirm-holdout and an unused run")
            save(HERE/"rank-start.json",dict(utc=utc(),freeze=digest(LOCK)))
            out=compute()
            save(FINAL,out)
        else:
            assert load(HERE/"rank-start.json")["freeze"]==digest(LOCK)
            out=load(FINAL)
            assert out==compute()
        print("Hard errors",out["failures"],"paired nDCG",out["paired"]["before"]["ndcg"])


if __name__=="__main__":
    main()
