"""Local development experiment on exposed recordings, with no teaching or data export."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from time import perf_counter_ns

import numpy as np

from evals.pause import data, run as prior, study
from evals.pause.data import digest, read, save
from learning import encoding
from . import assess, pairs

HERE = Path(__file__).resolve().parent
DEV = HERE/"dev.json"
LOCK = HERE/"screen.json"
REGRESSION = HERE/"regression.json"


def source_hashes():
    files = [HERE/"PROTOCOL.md", HERE/"pairs.py", HERE/"assess.py", Path(__file__).resolve(),
             prior.SEAL, prior.summary_path("dev"), prior.trace_path("dev")]
    return {str(p.relative_to(data.ROOT)):digest(p) for p in sorted(files)}


def measure(split):
    assert prior.frozen()["encoder"]==prior.check_weights()
    videos = data.records()
    rows = data.read_set(split,videos)
    trials = list(data.trials(rows,videos))
    begin=perf_counter_ns()
    index, encoder, model = study.archive(videos), encoding.Encoder(), pairs.Pairs()
    def search(t):
        q = rows[t["request"]]["q"].strip()
        started = perf_counter_ns()
        hits = pairs.shortlist(index,encoder.query(q),t["lesson"],t["at"])
        pair_start = perf_counter_ns()
        output = pairs.compare(model,q,hits)
        end = perf_counter_ns()
        sample = dict(pair_ms=round((end-pair_start)/1e6,4),total_ms=round((end-started)/1e6,4))
        return output,sample
    cold,_ = search(trials[0])
    cold_ms = round((perf_counter_ns()-begin)/1e6,2)
    predictions, times = [], []
    for i,t in enumerate(trials):
        output, timing = search(t)
        if i==0 and output!=cold:
            raise ValueError("Non-repeatable initial prediction")
        predictions.append({"id":t["id"],"case":t["case"],**output})
        times.append(timing)
        if (i+1)%30==0:
            print(i+1,"of",len(trials),"requests",flush=True)
    return dict(predictions=predictions,times=times,cold_ms=cold_ms)


def results(split, sample, settings):
    assert split in ("test","dev") and (split=="dev")== (settings is None)
    if split=="test":
        assess.validate(settings)
    old, events = prior.recount(split)
    n = 120 if split=="dev" else 240
    assert len(sample["predictions"])==len(sample["times"])==len(events["archive"])==n
    for item, original in zip(sample["predictions"],events["archive"],strict=True):
        assert (item["id"],item["case"])==(original["id"],original["case"])
        assert set(item)=={"id","case","cosine","logit","periods","truncated"}
        assert all(abs(a[1]-b[1])>=30 for i,a in enumerate(item["periods"]) for b in item["periods"][:i])
    for t in sample["times"]:
        assert 0<=t["pair_ms"]<=t["total_ms"] and np.isfinite(t["total_ms"])
    timing = {}
    for k in ("pair_ms","total_ms"):
        p = np.quantile([x[k] for x in sample["times"]],[.5,.95])
        timing[k] = dict(median=round(float(p[0]),3),p95=round(float(p[1]),3))
    report = assess.evaluate(sample["predictions"],events,old["settings"]["minimum"],settings)
    for control in ("archive","all","peak"):
        assert report["methods"][control]==old["methods"][control]
    checks = assess.screen(report,timing) if split=="dev" else assess.regression(report)
    return dict(report=report,timing=timing,checks=checks,prior=digest(prior.summary_path(split)))


def verify(path, settings):
    split = "dev" if path==DEV else "test"
    receipt = read(path)
    assert receipt["sources"]==source_hashes() and receipt["model"]==pairs.REVISION
    assert receipt["results"]==results(split,receipt["sample"],settings)
    return receipt["results"]


def record(path, settings):
    if path.exists():
        raise ValueError("An existing development measurement cannot be replaced")
    if path!=DEV:
        assess.validate(settings)
    split = "dev" if path==DEV else "test"
    sources = source_hashes()
    sample = measure(split)
    if sources!=source_hashes():
        raise ValueError("The study changed during measurement")
    answer = results(split,sample,settings)
    save(path,dict(sources=sources,sample=sample,results=answer,model=pairs.REVISION,
                   versions={p:version(p) for p in ("tokenizers","onnxruntime","numpy")},
                   at=datetime.now(timezone.utc).isoformat()))
    return verify(path,settings)


def summary(receipt):
    for name, report in receipt["report"]["methods"].items():
        r = report["overall"]
        print(name,r["hit"],r["first"],r["early_suggestions"],r["absent_suggestions"],round(r["utility"],4))
    print(receipt["timing"],receipt["checks"])


def main(action):
    if not __debug__:
        raise ValueError("Use assertions")
    if action=="dev":
        record(DEV,None)
    first = verify(DEV,None)
    summary(first)
    decision = dict(dev=digest(DEV),settings=first["report"]["settings"],proceed=all(first["checks"].values()))
    if action=="dev":
        save(LOCK,decision)
    if read(LOCK)!=decision:
        raise ValueError("Development evidence changed")
    if action=="regression" or REGRESSION.exists():
        if not decision["proceed"]:
            raise ValueError("The development screen failed")
        locked = decision["settings"]
        assess.validate(locked)
        if action=="regression":
            record(REGRESSION,locked)
        summary(verify(REGRESSION,locked))


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("dev","regression","verify"))
    main(p.parse_args().action)
