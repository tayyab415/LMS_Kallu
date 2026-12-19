"""Build unlabelled, reusable recording features. No evaluation question input."""
from __future__ import annotations

import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter
from tempfile import NamedTemporaryFile

import numpy as np

from learning import encoding, segments
from . import e5, timelines

ROOT=encoding.ROOT
CACHE=ROOT/".local/lecture"
HERE=Path(__file__).parent


def digest(data):
    return sha256(data).hexdigest()


def signature(value):
    return digest(json.dumps(value,sort_keys=True,ensure_ascii=False).encode())


def recordings():
    raw=timelines.timelines()
    return [w for lid in sorted(raw) for w in segments.windows(lid,timelines.lessons()[lid]["duration"],raw[lid])]


def features(name, ids, compute, width, *, check=False):
    """Content-address the ordered inputs. Interrupted runs can resume between files."""
    path=CACHE/name
    path.mkdir(parents=True,exist_ok=True)
    result=[]
    for lid,items in ids.items():
        fingerprint=signature([name,lid,items])
        final=path/(fingerprint+".npz")
        if not final.is_file():
            if check:
                raise ValueError(f"Missing {name} features for {lid}")
            start=perf_counter()
            matrix=np.array(list(compute(items)),np.float32)
            duration=perf_counter()-start
            if matrix.shape!=(len(items),width) or not np.isfinite(matrix).all():
                raise ValueError(f"Unexpected {name} matrix for {lid}")
            with NamedTemporaryFile(dir=path,delete=False) as f:
                np.savez(f,matrix=matrix,seconds=duration)
            Path(f.name).replace(final)
            print(name,lid,len(items),round(duration,2),"s",flush=True)
        with np.load(final,allow_pickle=False) as z:
            mat=z["matrix"]
            if mat.shape!=(len(items),width) or not np.isfinite(mat).all():
                raise ValueError("Corrupt local features")
            result.append((mat,float(z["seconds"])))
    return np.concatenate([row for row,_ in result]),sum(elapsed for _,elapsed in result)


def grouped(items):
    by_id={}
    for item in items:
        by_id.setdefault(item.lesson,[]).append(asdict(item))
    return by_id


def text_data(windows, method, check):
    data=grouped(windows)
    if method=="gemma":
        key="gemma-"+encoding.REVISION
        encoder=None if check else encoding.Encoder()
        return features(key,data,lambda rows:(encoder.document("",s["text"]) for s in rows),768,check=check)
    if method=="e5":
        key="e5-"+e5.REVISION
        encoder=None if check else e5.Encoder()
        return features(key,data,lambda rows:(encoder.passage(s["text"]) for s in rows),384,check=check)
    raise ValueError(method)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("method",choices=["gemma","e5"])
    p.add_argument("--check",action="store_true")
    a=p.parse_args()
    windows=recordings()
    print("Windows",len(windows),signature(list(map(asdict,windows))),flush=True)
    matrix,elapsed=text_data(windows,a.method,a.check)
    print(a.method,matrix.shape,digest(matrix.tobytes()),round(elapsed,3))


if __name__=="__main__":
    main()
