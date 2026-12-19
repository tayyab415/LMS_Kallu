"""Local end-to-end speed, plus a full replay through the reusable text-only archive."""
from __future__ import annotations

from dataclasses import asdict
import json
from time import perf_counter_ns

import numpy as np

from learning import encoding, recordings
from . import methods, prepare, queries, run


def timed(f,*args,**kwargs):
    start=perf_counter_ns()
    value=f(*args,**kwargs)
    return value,(perf_counter_ns()-start)/1e6


def distribution(ms):
    return dict(count=len(ms),median=float(np.median(ms)),p95=float(np.percentile(ms,95)),max=max(ms))


def open_archive(path,phrase):
    archive=recordings.Archive(path)
    return archive,archive.search(phrase)


def exercise():
    if run.LOCK.exists():
        raise ValueError("Run on development before the freeze")
    expected=run.recount("dev")
    work=run._restored("dev")
    selected=expected["selection"]
    if selected["selected"]!="gemma" or selected["thresholds"]["gemma"]!=recordings.DEFAULT_MINIMUM:
        raise ValueError("Update the caption index settings before publishing")
    source=prepare.recordings()
    digest=prepare.signature([asdict(s) for s in source])
    assert digest==expected["index"]["timeline"]
    text=prepare.text_data(source,"gemma",True)[0]
    path=prepare.CACHE/"local-recordings.npz"
    _,write_time=timed(recordings.save,path,source,text,encoding.REVISION)
    rows=queries.read("dev")
    # Cold includes file reads and construction of the tokenizer and inference session.
    (archive,_),cold=timed(open_archive,path,rows[0]["q"])
    hits=0
    durations=[]
    scoped=[]
    compare=work["library"]["gemma"]
    paused={r["id"]:r for r in work["restricted"]["gemma"]["paused"]}

    def verify(found,record):
        threshold=selected["thresholds"]["gemma"]
        kept=[x for x in record["top"] if x[-1]>=threshold]
        if len(kept)!=len(found):
            raise ValueError("Different number of hits")
        for hit,ref in zip(found,kept,strict=True):
            assert [hit.passage.lesson,hit.passage.at,hit.start,hit.end]==ref[:4]
            assert abs(hit.score-ref[-1])<1e-5
    for row,record in zip(rows,compare,strict=True):
        results,ms=timed(archive.search,row["q"])
        verify(results,record)
        durations.append(ms)
        hits+=len(results)
        if row["lesson"]:
            ref=paused[row["id"]]
            results,ms=timed(archive.search,row["q"],lesson=row["lesson"],until=ref["target"][3])
            verify(results,ref)
            scoped.append(ms)

    # The extension never needs a second query model. Load only its document vectors.
    from . import study
    full=study.index(check=True)[0].select()
    alt=selected["alternative"]
    alt_time=[]
    assert alt in methods.ALTERNATIVES
    def alternate(phrase):
        vec=archive.encoder.query(phrase)
        return study.single(full,{"gemma":vec},alt,None,selected["thresholds"][alt])
    for row,ref in zip(rows,work["library"][alt],strict=True):
        hits2,ms=timed(alternate,row["q"])
        assert [[hit.passage.lesson,hit.passage.at] for hit in hits2]==[
            h[:2] for h in ref["top"] if h[-1]>=selected["thresholds"][alt]]
        alt_time.append(ms)
    return dict(index=digest,selection=alt,bytes=path.stat().st_size,write_ms=write_time,
                model=encoding.REVISION,caption_vectors_bytes=int(text.size*2),cold_ms=cold,
                global_ms=distribution(durations),paused_ms=distribution(scoped),
                alternative_ms=distribution(alt_time),visible_slots=hits,
                note="Cold includes the first query and index and model loading, excluding Python imports. "
                     "The challenger includes all secondary vector scores, including unused ones.")


if __name__=="__main__":
    report=exercise()
    run.write(run.RESULTS/"runtime.json",report)
    print(json.dumps(report,indent=2))
