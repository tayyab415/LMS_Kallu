"""Compare retrieval of a teaching point with notes and public timeline frames."""
from __future__ import annotations
import argparse
import json
import hashlib
from pathlib import Path

import numpy as np
from scripts.semantic import Encoder, REVISION, unit
from .corpus import ROOT,catalog

FRAMES=ROOT/".local/teachers/frames"


def features(data):
    model=Encoder()
    vectors={}
    for course in data:
        name=course["id"]
        tiles=[] if name=="mock" else json.loads((FRAMES/f"{name}.json").read_text())
        for lesson in course["lessons"]:
            for i in (0,len(lesson["chapters"])-1):
                chapter=lesson["chapters"][i]
                label=f"{lesson['id']}.{i}"
                if name=="mock":
                    pos=chapter["start"]+.65*(chapter["end"]-chapter["start"])
                    vis=model.frame(ROOT/"media"/(lesson["id"]+".mp4"),pos)
                else:
                    matches=[r for r in tiles if r["video"]==lesson["video_id"] and r["chapter"]==i]
                    assert len(matches)==3
                    vis=model.frame(FRAMES/matches[1]["tile"],None,crop_title=False)
                text=model.similar(chapter["text"])
                query=model.similar(chapter["concept"])
                vectors[label]=np.stack([unit(v[:256]) for v in (text,vis,query)])
                print("encoded",label,flush=True)
    return vectors


def score(data,features,split,weights):
    # Search all 36 indexed sections and keep the best score per lesson.
    # Neither probes nor grading notes participate in the candidate index.
    rows=[]
    for course in data:
        for n,l in enumerate(course["lessons"],1):
            if (n%2==1)!=(split=="dev"):continue
            for i in (0,len(l["chapters"])-1):
                label=f"{l['id']}.{i}"
                q=features[label][2]
                row=dict(group=course["id"],target=l["id"],section=i,ranks={})
                for w in weights:
                    scores={}
                    for key,(text,image,_) in features.items():
                        lid=key.rsplit(".",1)[0]
                        sim=float(q@unit((1-w)*text+w*image))
                        scores[lid]=max(scores.get(lid,-2),sim)
                    assert len(scores)==18
                    order=sorted(scores,key=scores.get,reverse=True)
                    row["ranks"][str(w)]={"rank":order.index(l["id"])+1,"first":order[0]}
                rows.append(row)
    metrics={}
    for group in ["all"]+[c["id"] for c in data]:
        part=[r for r in rows if group=="all" or r["group"]==group]
        metrics[group]={}
        for w in map(str,weights):
            ranks=[r["ranks"][w]["rank"] for r in part]
            metrics[group][w]={"n":len(part),"top1":ranks.count(1),"top3":sum(r<=3 for r in ranks),
                               "mrr":sum(1/r for r in ranks)/len(part)}
    return {"split":split,"metrics":metrics,"rows":rows}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    args=parser.parse_args()
    folder=args.folder
    folder.mkdir(parents=True,exist_ok=False)
    data=catalog()
    feats=features(data)
    np.savez(folder/"features.npz",**feats)
    out=score(data,feats,"dev",[0.,.15,.30,.5,1.])
    dev=out["metrics"]["all"]
    # Same tie rule as the original lesson retrieval check.
    selected=max(dev,key=lambda k:(dev[k]["top1"],dev[k]["mrr"],-float(k)))
    protocol={"selected":selected,"encoder_revision":REVISION,
              "feature_sha256":hashlib.sha256((folder/"features.npz").read_bytes()).hexdigest()}
    (folder/"selection.json").write_text(json.dumps(protocol,indent=2)+"\n")
    (folder/"dev.json").write_text(json.dumps(out,indent=2)+"\n")
    final=score(data,feats,"final",list(dict.fromkeys([0.,float(selected),1.])))
    (folder/"final.json").write_text(json.dumps(final,indent=2)+"\n")
    print("Dev",dev,"chosen",selected)
    print("Final",final["metrics"])


if __name__=="__main__":main()
