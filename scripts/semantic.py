"""Build the shipped lesson index with a local, pinned text and vision encoder.

No model, HF account or Python ML runtime is needed to open the learner app.
"""
import argparse
import hashlib
import json
import subprocess

import numpy as np

from learning.encoding import Encoder, FILES, MODEL, PATH, REVISION, ROOT, unit


def index(sample=False):
    model=Encoder()
    catalogue=json.loads((ROOT/"content/catalog.json").read_text())
    rows={}
    for c in catalogue:
        for l in c["lessons"]:
            film=ROOT/"media"/(l["id"]+".mp4")
            speech=model.similar(l["summary"])
            visuals=[model.frame(film,ch["start"]+.72*(ch["end"]-ch["start"])) for ch in l["chapters"]]
            rows[l["id"]]=[speech, unit(np.mean(visuals,axis=0))]
            print(l["id"],"text/image cosine",round(float(speech@rows[l["id"]][1]),4),flush=True)
            if sample and len(rows)==2:
                (a,x),(b,y)=rows.values()
                print("paired",float(a@x+b@y),"swapped",float(a@y+b@x))
                return
    interests={topic:model.similar(topic) for topic in sorted({s for c in catalogue for s in c["skills"]})}
    np.savez(ROOT/".local/lessons.npz",**{k:np.stack(v) for k,v in rows.items()},**interests)


def ship(weight):
    if not 0<=weight<=1:
        raise ValueError("Frame contribution must be between 0 and 1")
    data=np.load(ROOT/".local/lessons.npz")
    def vector(v):
        return np.round(unit(v[:256]).astype(float),6).tolist()
    vectors={}
    for key,v in data.items():
        vectors[key]=vector(v if v.ndim==1 else (1-weight)*v[0]+weight*v[1])
    source=(ROOT/"content/catalog.json").read_bytes()
    out={"encoder":MODEL,"revision":REVISION,"vision_weight":weight,
         "catalog_sha256":hashlib.sha256(source).hexdigest(),"vectors":vectors}
    (ROOT/"content/vectors.json").write_text(json.dumps(out,separators=(",",":"))+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--download",action="store_true")
    p.add_argument("--smoke",action="store_true")
    p.add_argument("--ship",type=float)
    args=p.parse_args()
    if args.download:
        subprocess.run(["hf","download",MODEL,"--revision",REVISION,"--local-dir",str(PATH),*FILES],check=True)
    if args.ship is not None:ship(args.ship)
    else:index(args.smoke)
