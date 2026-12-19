"""Semantic retrieval for unedited caption timelines. No model calls at import time.

A query can see one recording up to a pause, a whole recording, or a complete
collection. Filtering precedes scoring, context expansion and deduplication.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite

import numpy as np

from .segments import Segment, scope, distinct, STRIDE


def unit(matrix, *, allow_empty=False):
    rows=np.asarray(matrix,dtype=np.float32)
    if rows.ndim!=2 or not rows.shape[1] or not np.isfinite(rows).all():
        raise ValueError("Bad embedding matrix")
    lengths=np.linalg.norm(rows,axis=1,keepdims=True)
    if not np.isfinite(lengths).all() or (not allow_empty and np.any(lengths<1e-6)):
        raise ValueError("Bad embedding norm")
    return np.divide(rows,lengths,out=np.zeros_like(rows),where=lengths>=1e-6)


@dataclass(frozen=True,slots=True)
class Match:
    passage: Segment
    score: float
    start: float
    end: float


def neighbours(items):
    """Adjacent windows in the same video, if they are at most one stride away."""
    previous=np.arange(len(items))
    following=previous.copy()
    for i in range(1,len(items)):
        a,b=items[i-1],items[i]
        if a.lesson==b.lesson and 0<=b.at-a.at<=STRIDE:
            previous[i]=i-1
            following[i-1]=i
    return previous,following


def context(scores,previous,following):
    """Half the centre score and half the available neighbours' average."""
    centre=np.arange(len(previous))
    both=(previous!=centre)&(following!=centre)
    other=np.where(previous==centre,following,previous)
    surrounding=np.where(both,(scores[...,previous]+scores[...,following])*.5,scores[...,other])
    return (scores+surrounding)*.5


def standardise(scores,mask=None):
    """Compare different encoders without treating missing images as negative matches."""
    if mask is None:
        values=scores
    elif not mask.any():
        return np.zeros_like(scores)
    else:
        values=scores[...,mask]
    # Boolean selection can yield different accumulation orders for one query versus
    # a batch. Keep each row contiguous so threshold decisions agree at the boundary.
    values=np.ascontiguousarray(values,dtype=np.float64)
    z=(scores-values.mean(axis=-1,keepdims=True))/np.maximum(values.std(axis=-1,keepdims=True),.01)
    if mask is not None:
        z[...,~mask]=0
    return z


class Collection:
    def __init__(self,items,matrices):
        self.items=tuple(items)
        if not self.items or not matrices or any(not isinstance(s,Segment) for s in self.items):
            raise ValueError("An index needs timed passages")
        if any((a.lesson,a.at)>(b.lesson,b.at) for a,b in zip(self.items,self.items[1:])):
            raise ValueError("Passages must be grouped by recording and time")
        self.tables={}
        for name,mat in matrices.items():
            if len(mat)!=len(items):
                raise ValueError("Passage and vector counts differ")
            # Score the same precision that we store on disk.
            self.tables[name]=unit(np.asarray(mat,dtype="<f2"),allow_empty=name=="frame")

    def select(self,lesson=None,until=None):
        return View(self,lesson,until)


class View:
    def __init__(self,collection,lesson=None,until=None):
        self.collection=collection
        self.ids=scope(collection.items,lesson,until)
        self.items=[collection.items[i] for i in self.ids]
        self.previous,self.following=neighbours(self.items)
        self.full=len(self.ids)==len(collection.items)
        self.has_frame=None
        if "frame" in collection.tables:
            self.has_frame=np.any(self.table("frame"),axis=1)

    def table(self,name):
        table=self.collection.tables[name]
        return table if self.full else table[self.ids]

    def cosine(self,name,queries,dimensions=None):
        table=self.table(name)
        q=np.atleast_2d(queries)
        if q.shape[1]!=table.shape[1]:
            raise ValueError("Query and document dimensions differ")
        if dimensions is not None:
            if type(dimensions) is not int or not 0<dimensions<=q.shape[1]:
                raise ValueError("Bad number of dimensions")
            table=unit(table[:,:dimensions],allow_empty=name=="frame")
            q=q[:,:dimensions]
        return np.einsum("qd,nd->qn",unit(q),table)

    def rank(self,scores,*,minimum=-float("inf"),k=3,expand=False):
        # Preserve thresholds just above a float32 value, including reject-all policies.
        scores=np.asarray(scores,dtype=np.float64)
        if scores.shape!=(len(self.items),) or not np.isfinite(scores).all():
            raise ValueError("Bad search scores")
        if not (isfinite(minimum) or minimum==-float("inf")):
            raise ValueError("Bad search threshold")
        indices=np.argsort(-scores,kind="stable")
        result=[]
        for i in distinct(self.items,indices[scores[indices]>=minimum],k):
            passage=self.items[i]
            left,right=passage.start,passage.end
            if expand:
                for j in self.previous[i],self.following[i]:
                    left=min(left,self.items[j].start)
                    right=max(right,self.items[j].end)
            result.append(Match(passage,float(scores[i]),left,right))
        return result

    def blend(self,scores,weights,*,expand=False):
        if not self.items:
            raise ValueError("Empty view")
        if (not weights or any(not isfinite(w) or w<=0 for w in weights.values())
                or abs(sum(weights.values())-1)>1e-6):
            raise ValueError("Invalid mixture")
        result=None
        for name,weight in weights.items():
            value=scores[name]
            if value.shape[-1]!=len(self.items):
                raise ValueError("Scores do not match the selected passages")
            if len(weights)>1:
                value=standardise(value,self.has_frame if name=="frame" else None)
            result=value*weight if result is None else result+value*weight
        if "frame" in weights and len(weights)>1:
            # With no image, use the full text weight for that passage.
            result[...,~self.has_frame]/=1-weights["frame"]
        return context(result,self.previous,self.following) if expand else result
