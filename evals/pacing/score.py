"""Portable, evaluation-only scorers. No record IDs or learner data in the files."""
from functools import lru_cache
import json
from pathlib import Path

import numpy as np

from .features import ALL, BASE, Snapshot

HERE = Path(__file__).resolve().parent


class Predictor:
    def __init__(self, params):
        self.personal = params["personal"]
        self.family = params["family"]
        if params["columns"] != list(ALL if self.personal else BASE):
            raise ValueError("Column contract changed")
        self.bias = float(params["bias"])
        if self.family == "logistic":
            self.coef = np.asarray(params["coef"])
        elif self.family == "tree":
            trees = params["trees"]
            # Clamp leaves to themselves. This lets all trees run together.
            table = np.zeros((len(trees),max(map(len,trees)),5))
            for i, tree in enumerate(trees):
                table[i,:len(tree)] = tree
            self.feature, self.left, self.right = (table[:,:,i].astype(np.int32) for i in (0,2,3))
            self.threshold, self.prediction = table[:,:,1], table[:,:,4]
            self.depth = int(params["depth"])
        else:
            raise ValueError("Unexpected family")

    def __call__(self, x):
        if self.family == "logistic":
            return self.bias + np.einsum("ij,j->i",x,self.coef)
        if len(x)>2048:
            return np.concatenate([self(x[i:i+2048]) for i in range(0,len(x),2048)])
        row = np.arange(len(x))[None,:]
        t = np.arange(len(self.feature))[:,None]
        node = np.zeros((len(t),len(x)),dtype=np.int32)
        for _ in range(self.depth):
            f = self.feature[t,node]
            left = x[row,f] <= self.threshold[t,node]
            node = np.where(left,self.left[t,node],self.right[t,node])
        return self.bias + self.prediction[t,node].sum(0)

    def recommend(self, catalog, state, k=3):
        snap = Snapshot(catalog,state["context"]["week"])
        pick = snap.eligible(state)
        if not len(pick):
            return []
        scores = self(snap.matrix(state,pick,self.personal))
        return rank([snap.keys[i] for i in pick], scores, k)


def rank(keys,scores,k=3):
    return [i for i,s in sorted(zip(keys,scores), key=lambda p:(-p[1],p[0]))[:max(0,k)]]


@lru_cache(maxsize=2)
def trained(name):
    if name not in ("cohort","personal"):
        raise ValueError(name)
    return Predictor(json.loads((HERE/"models"/(name+".json")).read_text()))
