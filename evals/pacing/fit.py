"""Fit on older, disjoint presentations. This command can only load development data."""
from __future__ import annotations
import os
for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[k] = "1"

from collections import defaultdict
import gc
import json
from time import perf_counter

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from evals.nextcourse import data, methods, metrics
from .features import ALL, BASE, Snapshot
from .score import HERE, Predictor, rank

SEED = 181226


def groups(dev, split):
    if dev["split"]!="dev" or split not in ("fit","inner","refit"):
        raise ValueError("Development only")
    for p in dev["pres"].values():
        term = p["presentation"]
        limit = {"fit":{"2013B":224,"2013J":70}, "inner":{"2014B":224},
                 "refit":{"2013B":224,"2013J":224,"2014B":196}}[split].get(term,0)
        if limit:
            runs = [p["module"]+"-"+term]
            yield from data.iter_groups(dev, runs=runs, cutoffs=[c for c in data.CUTOFFS if c<=limit])


def sample(snap,case,rng):
    # Keep positives and the top 24 by recent traffic. Weight the uniform
    # sample of other negatives to represent the full remaining population.
    eligible = snap.eligible(case.state)
    assert {snap.keys[i] for i in eligible} == case.candidates
    pos = {snap.index[k] for k in case.targets}
    hot = sorted(eligible,key=lambda i:(-snap.recent[i],snap.keys[i]))[:24]
    keep = sorted(set(hot)|pos)
    tail = np.setdiff1d(eligible, keep)
    n = min(len(tail), 24)
    rows = np.r_[keep, rng.choice(tail,size=n,replace=False)].astype(int)
    labels = np.isin(rows, list(pos))
    weights = np.r_[np.ones(len(keep)), np.full(n,len(tail)/max(n,1))]/len(eligible)
    assert labels.sum()==len(pos) and abs(weights.sum()-1)<1e-8
    return snap.matrix(case.state,rows), labels, weights


def frame(dev, split):
    start = perf_counter()
    rng = np.random.default_rng(SEED)
    batches = []
    full = 0
    count = 0
    used = {}
    for group in groups(dev, split):
        snap = Snapshot(group.catalog,group.week)
        used[group.run] = group.cutoff
        for case in group.cases:
            batches.append(sample(snap,case,rng))
            full += len(case.candidates)
            count += 1
    x,y,w = [np.concatenate(a) for a in zip(*batches)]
    print(split,count,full,"eligible,",len(x),"sampled",round(perf_counter()-start,2),flush=True)
    return x,y,w/w.mean(),dict(cases=count,eligible=full,kept=len(x),positive=int(y.sum()),last_cutoffs=used)


def train(x, y, w, personal, method):
    start = perf_counter()
    columns = ALL if personal else BASE
    a = x[:,:len(columns)]
    info = {"family":method, "personal":personal, "columns":list(columns)}
    if method=="tree":
        estimator = HistGradientBoostingClassifier(
            max_iter=70, learning_rate=.1, max_depth=5, max_leaf_nodes=15,
            min_samples_leaf=120, l2_regularization=1., early_stopping=False, random_state=SEED)
        estimator.fit(a,y,sample_weight=w)
        info.update(bias=float(estimator._baseline_prediction[0,0]), trees=[], depth=5)
        for (pred,) in estimator._predictors:
            nodes = []
            for j,node in enumerate(pred.nodes):
                if node["is_leaf"]:
                    nodes.append([0,0,j,j,float(node["value"])])
                else:
                    nodes.append([int(node["feature_idx"]),float(node["num_threshold"]),
                                  int(node["left"]),int(node["right"]),0])
            info["trees"].append(nodes)
        raw = estimator.decision_function(a[:2048])
    else:
        scaler = StandardScaler().fit(a,sample_weight=w)
        z = scaler.transform(a)
        estimator = LogisticRegression(C=.05,max_iter=400,tol=1e-7,random_state=SEED)
        estimator.fit(z,y,sample_weight=w)
        coef = estimator.coef_[0]/scaler.scale_
        info.update(bias=float(estimator.intercept_[0]-scaler.mean_@coef),coef=coef.tolist())
        raw = estimator.decision_function(z[:2048])
    portable = Predictor(json.loads(json.dumps(info)))
    err = float(np.max(np.abs(portable(a[:2048])-raw)))
    if err>1e-4:
        raise ValueError(f"Export mismatch {err}")
    print("fit",method,"personal" if personal else "cohort",round(perf_counter()-start,2),
          "s, export max difference",err,flush=True)
    return info


def assess(dev,predictors):
    base, swapped = {}, {}
    for (method,personal), parameters in predictors.items():
        name = method+"_"+("personal" if personal else "cohort")
        base[name]=Predictor(parameters)
        if personal:
            swapped[method+"_swapped"]=base[name]
    scores = defaultdict(list)
    students = []
    samples = 0
    targets = set()
    coverage = defaultdict(set)
    for group in groups(dev, "inner"):
        snap=Snapshot(group.catalog,group.week)
        x,alt,keys=[],[],[]
        for j,case in enumerate(group.cases):
            pick=snap.eligible(case.state)
            x.append(snap.matrix(case.state,pick))
            other=group.cases[(j+1)%len(group.cases)].state
            alt.append(snap.matrix(other,pick))
            ids=[snap.keys[p] for p in pick]
            assert set(ids)==case.candidates
            keys.append(ids)
        joined=np.concatenate(x)
        wrong=np.concatenate(alt)
        indices=np.cumsum([len(z) for z in x])[:-1]
        forecasts={name:np.split(model(joined[:,:len(ALL if model.personal else BASE)]),indices)
                   for name,model in base.items()}
        forecasts.update({name:np.split(model(wrong),indices) for name,model in swapped.items()})
        for j,case in enumerate(group.cases):
            students.append(case.student)
            targets.update((group.run,key) for key in case.candidates)
            recommendations={name:rank(keys[j],predictions[j]) for name,predictions in forecasts.items()}
            recommendations["recent_trend"]=methods.recent_trend(group,case)
            if j==0:
                for name,predictor in base.items():
                    assert predictor.recommend(group.catalog,case.state)==recommendations[name]
                    samples += 1
            for name,order in recommendations.items():
                score=metrics.score_ranking(order,case.targets,case.candidates)
                assert not score["invalid"]
                scores[name].append(score["ndcg@3"])
                coverage[name].update((group.run,key) for key in order)
    b=metrics.Bootstrap(students)
    paired={}
    for family in ("logistic","tree"):
        for other in ("recent_trend",family+"_cohort",family+"_swapped"):
            paired[family+"_personal - "+other]=b.paired(scores[family+"_personal"],scores[other])
    paired["tree_personal - logistic_personal"]=b.paired(scores["tree_personal"],scores["logistic_personal"])
    result={k:dict(**b.summary(s),coverage=len(coverage[k])/len(targets)) for k,s in scores.items()}
    return dict(cases=len(students),learners=len(set(students)), verified_calls=samples,
                paired=paired,ndcg3=result)


def run():
    if (HERE/"lock.json").exists():
        raise RuntimeError("Pacing models locked")
    dev=data.load_split("dev")
    x,y,w,training=frame(dev,"fit")
    candidates={(m,p):train(x,y,w,p,m) for m in ("logistic","tree") for p in (False,True)}
    del x,y,w
    gc.collect()
    validation=assess(dev,candidates)
    method="tree" if validation["paired"]["tree_personal - logistic_personal"]["mean"]>.002 else "logistic"
    print("validation",validation["ndcg3"],"selected",method,flush=True)
    x,y,w,refit=frame(dev,"refit")
    folder=HERE/"models"
    folder.mkdir(exist_ok=True)
    for name in ("cohort","personal"):
        params=train(x,y,w,name=="personal",method)
        (folder/(name+".json")).write_text(json.dumps(params,separators=(",",":"),allow_nan=False)+"\n")
    info=dict(training=training,refit=refit,inner=validation,selected=method)
    (HERE/"development.json").write_text(json.dumps(info,indent=2,sort_keys=True)+"\n")


if __name__=="__main__":
    with threadpool_limits(1):
        run()
