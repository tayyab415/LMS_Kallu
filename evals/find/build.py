"""Prepare local test features for fixed 8-11 s sections without looking at any learner queries."""
from __future__ import annotations
import argparse
import json
from hashlib import sha256
from pathlib import Path
from time import perf_counter
import numpy as np

from learning.encoding import Encoder, FILES, PATH, REVISION, ROOT, unit

CACHE=ROOT/".local/find"
CATS=ROOT/"content/catalog.json"
TIMES=(.17,.5,.83)


def docs():
    for course in json.loads(CATS.read_text()):
        for lesson in course["lessons"]:
            for i,ch in enumerate(lesson["chapters"]):
                yield f"{lesson['id']}.{i}",lesson,ch


def build(out=CACHE,limit=0):
    out.mkdir(parents=True,exist_ok=True)
    signature=sha256(Path(__file__).read_bytes() + (ROOT/"learning/encoding.py").read_bytes() +
                     CATS.read_bytes() + REVISION.encode()).hexdigest()
    manifest=out/"manifest.json"
    sources={p:sha256((PATH/p).read_bytes()).hexdigest() for p in FILES}
    films={p.name:sha256(p.read_bytes()).hexdigest() for p in (ROOT/"media").glob("*.mp4")}
    meta={"digest":signature,"encoder":REVISION,"weights":sources,"media":films}
    if manifest.exists() and json.loads(manifest.read_text())!=meta:
        raise RuntimeError("Feature build inputs changed. Select a new cache.")
    if not manifest.exists():
        manifest.write_text(json.dumps(meta,indent=2,sort_keys=True)+"\n")
    encoder=Encoder()
    summaries={}
    for i,(label,lesson,ch) in enumerate(docs()):
        if limit and i>=limit:
            break
        path=out/(label+".npz")
        if path.is_file():
            continue
        start=perf_counter()
        film=ROOT/"media"/(lesson["id"]+".mp4")
        times=[ch["start"]+k*(ch["end"]-ch["start"]) for k in TIMES]
        frames=[encoder.frame_tokens(film,t) for t in times]
        images=[encoder.encode(features=f) for f in frames]
        if lesson["id"] not in summaries:
            summaries[lesson["id"]]=encoder.similar(lesson["summary"])
        title=lesson["title"]+" / "+ch["title"]
        text=ch["text"]+" "+ch["visual"]
        dense=dict(summary=summaries[lesson["id"]],speech=encoder.similar(ch["text"]),
                   spoken=encoder.document(title,ch["text"]),notes=encoder.document(title,text),
                   caption=encoder.document(ch["title"],ch["visual"]),
                   combined=encoder.similar(text),mid=images[1],pooled=unit(np.mean(images,axis=0)),
                   video=encoder.sequence(frames),backward=encoder.sequence(frames[::-1]),
                   interleaved=encoder.sequence(frames,"title: "+title+" | text: "+text))
        assert all(x.shape==(768,) and np.isfinite(x).all() for x in dense.values())
        tmp=path.with_suffix(".tmp.npz")
        np.savez(tmp,**dense)
        tmp.replace(path)
        print(label, "elapsed", round(perf_counter()-start,2),"s, forward/reverse cosine",
              round(float(dense["video"]@dense["backward"]),6),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,default=CACHE)
    p.add_argument("--limit",type=int,default=0)
    args=p.parse_args()
    build(args.out,args.limit)
