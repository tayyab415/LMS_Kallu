"""Make a query cache separated from document preparation and gold labels."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from time import perf_counter

import numpy as np

from learning import encoding, segments
from . import e5
from .prepare import CACHE, HERE, ROOT, signature, digest, features

SOURCES=("teachers","transfer/sources","workshop/sources","secondpass/sources")
PROBES=HERE/"probes"


def reference():
    for folder in SOURCES:
        for author in ("gp","threeblue"):
            path=ROOT/"evals"/folder/(author+".json")
            for lesson in json.loads(path.read_bytes())["lessons"]:
                for index,ch in enumerate(lesson["chapters"]):
                    yield (lesson["id"],index),ch


def targets(split):
    earlier=split=="dev"
    return {key:section for key,section in reference()
            if key[0].startswith(("gp-","threeblue-"))==earlier}


def phrase_key(text):
    return " ".join(text.casefold().split()).strip("?.!।")


def validate(rows,split):
    eligible=targets(split)
    if len({r["id"] for r in rows})!=len(rows):
        raise ValueError("Duplicate ids")
    if len({phrase_key(r["q"]) for r in rows})!=len(rows):
        raise ValueError("Duplicate queries")
    known=Counter()
    for r in rows:
        if not r["q"].strip() or not r["why"].strip():
            raise ValueError("Empty judgement")
        if r["kind"]=="unknown":
            if any(r[k] is not None for k in ("lesson","topic","at")):
                raise ValueError("Unexpected target")
            continue
        key=r["lesson"],r["topic"]
        if key not in eligible or r["kind"] not in ("hi","en","hinglish","visual"):
            raise ValueError("Unknown target or language")
        section=eligible[key]
        if not section["start"]<=r["at"]<section["end"]:
            raise ValueError("Target time not in labelled section")
        known[(key,r["kind"])]+=1
    for key in eligible:
        if (known[key,"en"]!=1 or known[key,"hi"]+known[key,"hinglish"]!=1 or
                known[key,"visual"]>1):
            raise ValueError("Unbalanced targets")
    if sum(r["kind"]=="unknown" for r in rows)!={"dev":18,"test":24}[split]:
        raise ValueError("Bad negative count")
    return rows


def read(split):
    return validate(json.loads((PROBES/(split+".json")).read_bytes()),split)


def query_data(rows,kind,check):
    """The input is exactly the learner phrase. Cache keys contain no answer metadata."""
    if kind=="gemma":
        factory,revision,width=encoding.Encoder,encoding.REVISION,768
    else:
        factory,revision,width=e5.Encoder,e5.REVISION,384
    inputs={"queries":[row["q"].strip() for row in rows]}
    def encode(texts):
        encoder=factory()
        return (encoder.query(q) for q in texts)
    return features("questions-"+revision,inputs,encode,width,check=check)


def notes(check):
    """An editorial reference only, with section boundaries supplied in advance."""
    passages=[]
    docs=[]
    for (lid,i),ch in sorted(reference()):
        point=(ch["start"]+ch["end"])/2
        text=ch["text"]+" "+ch.get("visual","")
        passages.append(segments.Segment(lid,ch["start"],point,ch["end"],text))
        docs.append([ch["title"],text])
    def compute(inputs):
        encoder=encoding.Encoder()
        return (encoder.document(title,text) for title,text in inputs)
    matrix,duration=features("reference-"+encoding.REVISION,{"all":docs},compute,768,check=check)
    return passages,matrix,duration


if __name__=="__main__":
    print("Development questions only")
    rows=read("dev")
    print(len(rows),dict(Counter(r["kind"] for r in rows)))
    for name in ("gemma","e5"):
        m,s=query_data(rows,name,False)
        print(name,m.shape,round(s,2))
    items,m,s=notes(False)
    print("Editorial notes",m.shape,round(s,2))
