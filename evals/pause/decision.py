"""Candidate filters. This file belongs to the private experiment."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from learning import recordings

CONTROLS = ("archive","all","recent")
RULES = ("individual","peak","difference","half","standard","adjusted","learned")
FLOOR = .025


@dataclass(frozen=True)
class Ranking:
    hits: list
    recent: list
    features: list[float]


def retrieve(collection, question, lesson, at):
    """Score only whole, already available windows. Do not centre against the full video."""
    view = collection.select(lesson,at)
    if not view.items:
        return Ranking([],[],[])
    scores = view.cosine("gemma",question)[0].astype(float)
    hits = view.rank(scores)
    recent = view.rank(np.array([s.at for s in view.items]))
    peak = float(hits[0].score)
    diff = peak-float(np.mean(scores))
    spread = float(np.std(scores))
    gap = peak-hits[1].score if len(hits)>1 else 0.
    return Ranking(hits,recent,[peak,diff,diff/max(FLOOR,spread),spread,gap])


def quality(ranking,method,model=None):
    peak,diff,z,spread,gap = ranking.features
    if method=="learned":
        if not model:
            raise ValueError("Missing learned settings")
        return float(np.dot(ranking.features,model["weights"])+model["intercept"])
    return {"peak":peak, "difference":diff, "half":(peak+diff)/2,
            "standard":z, "adjusted":peak+FLOOR*z}[method]


def options(ranking,method,model=None):
    """Confidence values in display order. A query-level decision keeps the same three passages."""
    if not ranking.hits:
        return [],[]
    if method in ("archive","individual"):
        return ranking.hits,[h.score for h in ranking.hits]
    if method in ("recent","all"):
        passages = ranking.recent if method=="recent" else ranking.hits
        return passages,[1.]*len(passages)
    return ranking.hits,[quality(ranking,method,model)]*len(ranking.hits)


def settings():
    return {"all":0., "recent":0., "archive":recordings.DEFAULT_MINIMUM}


def fit(train):
    """Scale the features in each training fold. Store just five coefficients and a bias."""
    from sklearn.linear_model import LogisticRegression
    available = [(x,y) for x,y in train if x]
    x = np.asarray([x for x,_ in available],float)
    y = np.asarray([int(y) for _,y in available])
    mean = x.mean(axis=0)
    scale = x.std(axis=0)
    scale[scale<1.e-9] = 1.
    classifier = LogisticRegression(solver="lbfgs",C=.2,max_iter=500)
    classifier.fit((x-mean)/scale,y)
    weights = classifier.coef_[0]/scale
    intercept = classifier.intercept_[0]-mean@weights
    return {"weights":weights.tolist(),"intercept":float(intercept),"rows":len(y)}


def folds(ranked):
    """One recording is never allowed into the fit for its own development predictions."""
    lessons = sorted({lesson for lesson,_,_ in ranked})
    out = {lid:fit([(x,y) for course,x,y in ranked if course!=lid]) for lid in lessons}
    full = fit([(x,y) for _,x,y in ranked])
    return out,full
