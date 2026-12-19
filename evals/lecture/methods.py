"""Controls and development-only fitting for retrieval. No keyword scores feed semantic methods."""
from __future__ import annotations

from collections import Counter
import math
import hashlib
from types import SimpleNamespace
import re

import numpy as np

from learning import retrieval
from . import metrics


def tokens(s):
    # Keep Devanagari vowel and consonant signs attached to the word.
    return re.findall(r"[^\W_]+(?:[\u0900-\u0963]+[^\W_]*)*|[0-9]+",s.casefold())


def lexical(view,rows):
    docs=[Counter(tokens(s.text)) for s in view.items]
    length=np.array([sum(d.values()) for d in docs],float)
    frequency=Counter(k for d in docs for k in d)
    factor=1.2*(.25+.75*length/max(1,length.mean()))
    index={}
    results=[]
    for row in rows:
        scores=np.zeros(len(docs))
        for term in sorted(set(tokens(row["q"]))):
            if term not in frequency:
                continue
            if term not in index:
                count=np.array([d[term] for d in docs],float)
                idf=math.log(1+(len(docs)-frequency[term]+.5)/(frequency[term]+.5))
                index[term]=idf*count*2.2/(count+factor)
            scores+=index[term]
        results.append(scores)
    return np.stack(results)


def configs():
    for name,weights in [
        ("gemma",{"gemma":1.}),("short",{"short":1.}),("e5",{"e5":1.}),
        ("two",{"gemma":.5,"e5":.5}),("frame",{"frame":1.}),
        ("quarter",{"gemma":.75,"frame":.25}),("half",{"gemma":.5,"frame":.5}),
        ("triple",{"gemma":.375,"e5":.375,"frame":.25}),
        ("visual",{"gemma":.25,"e5":.25,"frame":.5}),
    ]:
        yield name,weights,False
        if name not in ("short","frame"):
            yield name+"-context",weights,True


def cosines(view,q):
    return dict(gemma=view.cosine("gemma",q["gemma"]),short=view.cosine("gemma",q["gemma"],256),
                e5=view.cosine("e5",q["e5"]),frame=view.cosine("frame",q["gemma"]))


def features(view,scores):
    """Each signal is computed only inside the selected view. No identities or labels."""
    channels=[]
    for name in ("gemma","e5","frame"):
        raw=scores[name]
        z=retrieval.standardise(raw,view.has_frame if name=="frame" else None)
        local=retrieval.context(z,view.previous,view.following)
        if name=="frame" and not view.has_frame.all():
            # Do not make an absent frame an implicit zero cosine.
            raw=raw.copy()
            raw[...,~view.has_frame]=raw[...,view.has_frame].mean(axis=-1,keepdims=True) if view.has_frame.any() else .0
        channels.extend([raw,z,local])
    channels.append(np.minimum(channels[1],channels[4]))
    return np.stack(channels,axis=-1)


def fold_key(row,labels):
    """Missing requests have no video ID. Keep their groups stable under row reordering."""
    if row["lesson"] is not None:
        return row["lesson"]
    key=hashlib.sha256(row["id"].encode()).hexdigest()
    return labels[int(key,16)%len(labels)]


def fit_pairs(view,scores,rows,labels,exclude=None):
    """Training candidates, statistics, context and labels all exclude reserved recordings."""
    keep=[i for i,r in enumerate(rows) if fold_key(r,labels)!=exclude]
    allowed=set(labels)-{exclude}
    ids=np.array([i for i,w in enumerate(view.items) if w.lesson in allowed],dtype=np.int64)
    items=[view.items[i] for i in ids]
    prev,nxt=retrieval.neighbours(items)
    subset=SimpleNamespace(has_frame=view.has_frame[ids],previous=prev,following=nxt)
    blocks={k:v[np.ix_(keep,ids)] for k,v in scores.items()}
    values=features(subset,blocks)
    x=[]
    y=[]
    for i,idx in enumerate(keep):
        r=rows[idx]
        eligible=np.zeros(len(items),dtype=bool)
        for axis in (1,4,7):
            eligible[np.argsort(-values[i,:,axis],kind="stable")[:24]]=True
        gold=np.array([s.lesson==r["lesson"] and abs(r["at"]-s.at)<=30 for s in items])
        eligible |= gold
        x.append(values[i,eligible])
        y.append(gold[eligible])
    return np.vstack(x).astype(np.float64),np.concatenate(y)


def train(view,scores,rows):
    """Honest development predictions. Each fold predicts against the entire library."""
    from sklearn.linear_model import LogisticRegression

    labels=sorted({r["lesson"] for r in rows if r["lesson"]})
    if len(labels)<2:
        raise ValueError("Need at least two recordings for honest development comparison")
    folds=np.array([fold_key(row,labels) for row in rows])
    def fit(exclude=None):
        x,y=fit_pairs(view,scores,rows,labels,exclude)
        std=np.maximum(x.std(axis=0),.01)
        centre=x.mean(axis=0)
        model=LogisticRegression(C=.1,max_iter=500,solver="lbfgs").fit((x-centre)/std,y)
        coeff=model.coef_[0]/std
        return dict(weights=coeff.tolist(),intercept=float(model.intercept_[0]-centre@coeff))
    inputs=features(view,scores)
    held=np.zeros(inputs.shape[:2],np.float64)
    models={lid:fit(lid) for lid in labels}
    for lid,model in models.items():
        held[folds==lid]=learned(model,inputs[folds==lid])
    return dict(full=fit(),held=models),held


def fitted(model,row,split):
    if split=="dev":
        return model["held"][fold_key(row,sorted(model["held"]))]
    return model["full"]


def learned(model,vectors):
    return np.einsum("...d,d->...",vectors,np.asarray(model["weights"]))+model["intercept"]


def compare(view,rows,scores,targets,*,expand=False,minimum=-np.inf):
    return [metrics.entry(row,view.rank(s,expand=expand,minimum=minimum),targets)
            for row,s in zip(rows,scores,strict=True)]


ALTERNATIVES=("titled","title-half","board-quarter","board-maximum","frame-quarter","frame-maximum")


def extra(view,q):
    caption=view.cosine("gemma",q)
    titled=view.cosine("titled",q)
    board=view.cosine("board",q)
    frame=np.where(view.has_frame,view.cosine("frame",q),caption)
    return {"titled":titled,"title-half":(caption+titled)*.5,
            "board-quarter":.75*caption+.25*board,"board-maximum":np.maximum(caption,board),
            "frame-quarter":.75*caption+.25*frame,"frame-maximum":np.maximum(caption,frame)}


def choose(results,*,extension=False):
    costs={k:(int("e5" in weights)+int(bool(set(weights)-{"e5"})),len(weights),expanded)
           for k,weights,expanded in configs() if k!="frame"}
    costs["logistic"]=(2,3,True)
    if extension:
        costs={k:(2 if k.startswith("frame") else 1,1 if k=="titled" else 2,False) for k in ALTERNATIVES}
    best=max(metrics.balanced(results[k]["visible"]) for k in costs)
    allowed=[k for k in costs if metrics.balanced(results[k]["visible"])>=best-.02-1e-12]
    return min(allowed,key=lambda k:(-results[k]["visible"]["hit"],costs[k],
                                     results[k]["visible"]["suggested"],k))
