"""Compare GPU image projections to the original CPU at the identical resolution."""
from __future__ import annotations

import argparse
import json
import resource
from time import perf_counter
import sys

import numpy as np

from learning import encoding
from . import metal, previews, vision, prepare, timelines


def verify():
    results={}
    encoder=encoding.Encoder()
    for grid in ((21,12),(45,24)):
        size=grid[0]*grid[1]//9
        lid="gpt-07"
        items=[s for s in prepare.recordings() if s.lesson==lid]
        times=previews.interval(lid)
        end=timelines.lessons()[lid]["duration"]
        slots={(s,min(s+times,end)):im for s,im in previews.frames(lid)}
        selected=[vision.select(s,slots) for s in items]
        unique=list(dict.fromkeys(selected))
        info=[(slot,prepare.digest(slots[slot].tobytes()),slots[slot].size) for slot in unique]
        if size==120:
            def cpu(records):
                for s,_,_ in records:
                    yield vision.embed(encoder,slots[s],grid=grid)
            full,seconds=prepare.features("preview-v1-"+encoding.REVISION,{lid:info},cpu,768)
            ix=np.arange(0,len(full),5)
            cases=[slots[unique[j]] for j in ix]
            reference=full[ix]
            per_frame=seconds/len(full)
        else:
            cases=[]
            # Three unused-for-tuning preview frames per recording, no questions.
            for other in ("gp-01","threeblue-01","gpt-07","threeblue-04"):
                for i,(_,im) in enumerate(previews.frames(other)):
                    if i in (3,15,45):
                        cases.append(im)
            start=perf_counter()
            reference=np.stack([vision.embed(encoder,im,grid=grid) for im in cases])
            per_frame=(perf_counter()-start)/len(cases)
        encoder.vision=None
        started=perf_counter()
        encoder.vision=metal.Tower(*grid)
        setup=perf_counter()-started
        times=[]
        out=[]
        for im in cases:
            begin=perf_counter()
            out.append(vision.embed(encoder,im,grid=grid))
            times.append(perf_counter()-begin)
        result=np.stack(out)
        error=np.abs(reference-result)
        cosine=np.sum(reference*result,axis=1)
        results[size]=dict(frames=len(cases),max_absolute=float(error.max()),
            minimum_cosine=float(cosine.min()),cpu_average_s=per_frame,setup_s=setup,
            gpu_average_s=float(np.mean(times)),gpu_warm_median_s=float(np.median(times[1:])))
        print(size,results[size],flush=True)
        if error.max()>.00005 or cosine.min()<.99999:
            raise ValueError("Investigate GPU disagreement before indexing")
        encoder.vision=None
    results["process_peak_mib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(1024**2 if sys.platform=="darwin" else 1024)
    return results


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--record",action="store_true")
    record=p.parse_args().record
    stats=verify()
    print("Peak resident MiB",stats["process_peak_mib"])
    if record:
        with (prepare.HERE/"parity.json").open("x") as out:
            json.dump(stats,out,indent=2)
            out.write("\n")
