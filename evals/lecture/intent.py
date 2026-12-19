"""A question may describe the screen. Test routing on predictions that did not train on its recording."""
from __future__ import annotations

from collections import Counter
from time import perf_counter_ns

import numpy as np

from learning import retrieval
from . import methods, metrics

CAPTION="gemma"
PICTURE="frame-maximum"


def fit(x,rows):
    from sklearn.linear_model import LogisticRegression

    labels=sorted({r["lesson"] for r in rows if r["lesson"]})
    def learn(exclude):
        ids=[i for i,r in enumerate(rows) if r["lesson"] and r["lesson"]!=exclude]
        y=[rows[i]["kind"]=="visual" for i in ids]
        estimator=LogisticRegression(C=.1,class_weight="balanced",solver="lbfgs",max_iter=500)
        estimator.fit(x[ids]*20,y)
        return {"coefficients":(20*estimator.coef_[0]).tolist(),
                "bias":float(estimator.intercept_[0]),"count":len(ids)}
    return dict(full=learn(None),held={k:learn(k) for k in labels})


def route(vector,model):
    return float(vector@np.asarray(model["coefficients"])+model["bias"])>=0.


def metrics_for(library,decisions,thresholds):
    base=library[CAPTION]
    images=library[PICTURE]
    selected=[]
    typed=[]
    classify=Counter()
    actual=Counter()
    for a,b in zip(base,images,strict=True):
        if a["id"]!=b["id"] or a["target"]!=b["target"]:
            raise ValueError("Mismatched caption and picture requests")
        kind=a["kind"]
        visual=decisions[a["id"]]
        classify[kind]+=int(visual)
        actual[kind]+=1
        for destination,picture in ((selected,visual),(typed,kind=="visual")):
            choice=b if picture else a
            threshold=thresholds[PICTURE if picture else CAPTION]
            destination.append(dict(choice,top=[h for h in choice["top"] if h[-1]>=threshold]))
    if len(decisions)!=len(base):
        raise ValueError("Unmatched decisions")
    # All entries have already been filtered using their own channel's threshold.
    def summary(entries):
        row=metrics.summary(entries,-1)
        return {k:row[k] for k in ("visible","by_teacher","by_kind")}
    known=sum(r["target"] is not None for r in base)
    agree=sum(value["kind"]!="unknown" and (value["kind"]=="visual")==decisions[value["id"]]
              for value in base)
    return dict(known=known,agree=agree,counts=dict(actual),pictures_selected=dict(classify),
                routed=summary(selected),given_intent=summary(typed),
                versus_captions=metrics.paired(base,selected,thresholds[CAPTION],-1))


def evaluate(q,rows,split,library,thresholds,model=None):
    if (split=="dev")!=(model is None):
        raise ValueError("Development trains the classifier once")
    x=retrieval.unit(q).astype(np.float64)
    if model is None:
        model=fit(x,rows)
    decisions={}
    timings=[]
    labels=sorted(model["held"])
    for row,vector in zip(rows,x,strict=True):
        policy=(model["held"][methods.fold_key(row,labels)] if split=="dev" else model["full"])
        start=perf_counter_ns()
        decisions[row["id"]]=route(vector,policy)
        timings.append((perf_counter_ns()-start)/1e6)
    return dict(model=model,decisions=decisions,
                report=metrics_for(library,decisions,thresholds)),timings


def passes(results,base):
    outcome=results["routed"]
    return (outcome["visible"]["hit"]>=base["visible"]["hit"]+3 and
            outcome["visible"]["suggested"]<=base["visible"]["suggested"]+2 and
            all(outcome["by_kind"][lang]["hit"]>=base["by_kind"][lang]["hit"]-2
                for lang in ("en","hi","hinglish")))
