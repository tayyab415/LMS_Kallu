"""One comparison at a time. The raw baselines run before anything sees the generated vectors."""
from __future__ import annotations

from collections import defaultdict
from math import isfinite, nextafter
from statistics import median
from time import perf_counter_ns

import numpy as np

from evals.lecture import queries
from learning import encoding, moments, passages, segments
from . import features, generate, metrics, probes, source
from .smoke import CACHE, sha


def view(hits):
    return [[h.interval.lesson,h.interval.start,h.interval.at,h.interval.end,h.score] for h in hits]


def usable(ranked, minimum):
    return [h for h in ranked if h.score >= minimum]


def validate_settings(split, settings):
    if split=="dev" and settings is None:
        return
    if (split!="test" or not isinstance(settings,dict) or
            settings.get("selected") not in metrics.NOTES or
            not isinstance(settings.get("thresholds"),dict) or
            settings["thresholds"].keys()!=set(metrics.CONTROLS+metrics.NOTES)):
        raise ValueError("Expected all seven development thresholds and a selected method")
    for value in settings["thresholds"].values():
        if type(value) not in (float,int) or not isfinite(value) or not -1<=value<=nextafter(1.,2.):
            raise ValueError("Invalid frozen cutoff")


def compare(rows, embeddings, index, name, minimum=None):
    method = "captions" if name=="dense" else name
    raw = [index.order(x,method) for x in embeddings]
    if minimum is None:
        minimum = metrics.tune(rows,raw)
    results, decisions = [], {}
    for row,x,hits in zip(rows,embeddings,raw,strict=True):
        kept = index.rank(x,method,minimum)
        if kept!=usable(hits,minimum):
            raise ValueError("Threshold disagreement")
        decisions[row["id"]] = view(hits)
        results.append(metrics.outcome(row,hits,kept))
    return dict(minimum=minimum,**metrics.report(results)), results, decisions


def pause_checks(rows, embeddings, index, records, method, minimum):
    # A deliberately advantaged recency control and a later pause with real distractors.
    grouped = defaultdict(list)
    trials = {}
    excluded = 0
    tested = set()
    ends = defaultdict(set)
    for interval in index.intervals:
        ends[interval.lesson].add(interval.end)
    for r,x in zip(rows,embeddings,strict=True):
        lid = r["lesson"]
        if lid is None:
            continue
        target_windows = [w for w in index.intervals if w.lesson==lid and w.start<=r["at"]<w.end]
        at = min(w.end for w in target_windows)
        for boundary in sorted(ends[lid]):
            earlier = nextafter(boundary,-1.)
            early = index.order(x,method,lesson=lid,until=earlier,k=len(index.intervals))
            if any(h.interval.end>earlier or h.interval.lesson!=lid for h in early):
                raise ValueError("Future content entered the search")
            tested.add((lid,boundary))
            excluded += 1
        trials[r["id"]] = {}
        for label,t in (("first",at),("later",min(at+120,records[lid].duration))):
            hits = index.order(x,method,lesson=lid,until=t)
            if any(h.interval.end>t or h.interval.lesson!=lid for h in hits):
                raise ValueError("Source crossed the pause")
            recency = sorted(segments.scope(index.intervals,lid,t),
                             key=lambda i:-index.intervals[i].at)
            recent = [passages.Found(index.intervals[i],1.) for i in
                      segments.distinct(index.intervals,recency)]
            grouped[label].append(metrics.outcome(r,hits,usable(hits,minimum)))
            grouped[label+"_recent"].append(metrics.outcome(r,recent,recent))
            trials[r["id"]][label] = dict(pause=t,results=view(hits),recent=view(recent))
    summary = {label:metrics.totals(values) for label,values in grouped.items()}
    summary["boundaries"] = len(tested)
    summary["query_boundary_checks"] = excluded
    return summary,trials


def strict_evidence(rows, top, grid, minimum):
    """Secondary diagnostic. Was the precise reference itself available in the returned window?"""
    table = {e.interval:e for e in grid.values()}
    counts = defaultdict(int)
    for r in rows:
        if r["lesson"] is None:
            continue
        kind = r["kind"]
        def includes(e):
            return (e.interval.lesson==r["lesson"] and
                    r["evidence"] in (e.cues if kind=="concept" else e.slots))
        counts[kind+"_known"] += 1
        counts[kind+"_available"] += int(any(includes(e) for e in table.values()))
        retrieved = [table[moments.Interval(*fields[:4])] for fields in top[r["id"]]
                     if fields[-1] >= minimum]
        counts[kind+"_retrieved"] += int(any(map(includes,retrieved)))
    return dict(counts)


def benchmark(index_path, rows, expected, minimum):
    """The timed search includes encoding and scoring a real query on the saved snapshot."""
    start = perf_counter_ns()
    archive = passages.Library(index_path)
    first = archive.search(rows[0]["q"])
    cold = (perf_counter_ns()-start)/1e6
    latencies = []
    for r in rows:
        start = perf_counter_ns()
        got = archive.search(r["q"])
        latencies.append((perf_counter_ns()-start)/1e6)
        wanted = [row for row in expected[r["id"]] if row[-1]>=minimum]
        if view(got)!=wanted:
            raise ValueError("Runtime and evaluator disagree for "+r["id"])
    if view(first)!=[row for row in expected[rows[0]["id"]] if row[-1]>=minimum]:
        raise ValueError("Cold mismatch")
    return dict(queries=len(rows),cold_ms=round(cold,3),median_ms=round(median(latencies),3),
                p95_ms=round(float(np.quantile(latencies,.95)),3),bytes=index_path.stat().st_size,
                index_hash=sha(index_path.read_bytes()))


def experiment(split, *, settings=None, replay=False):
    validate_settings(split,settings)
    records = source.recordings()
    grid = source.cells(records)
    cases = probes.load(split,records)
    embeddings,_ = queries.query_data(cases,"gemma",replay)
    docs = features.Documents(records,grid)
    dense, table = docs.dense()
    words = docs.captions()
    pictures = docs.frames()
    items = [e.interval for e in grid.values()]
    raw = {"captions":words, "left":pictures[:,0], "right":pictures[:,1]}
    dense_index = passages.Index([moments.Interval(w.lesson,w.start,w.at,w.end) for w in dense],
                                 {"captions":table})
    control = passages.Index(items,raw)
    reports, rows, decisions = {},{},{}
    def run(method,index):
        minimum = None if settings is None else settings["thresholds"][method]
        reports[method], rows[method], decisions[method] = compare(cases,embeddings,index,method,minimum)
    for name in metrics.CONTROLS:
        run(name,dense_index if name=="dense" else control)
    notes = generate.verified(records,grid)
    fields = {"captions":words,**docs.notes(notes)}
    augmented = passages.Index(items,fields)
    for name in metrics.NOTES:
        run(name,augmented)
    if split=="dev":
        settings = dict(selected=metrics.choose(reports),
                        thresholds={m:v["minimum"] for m,v in reports.items()})
    best = settings["selected"]
    threshold = settings["thresholds"][best]
    pairs = {name:metrics.paired(rows[best],rows[name]) for name in metrics.CONTROLS}
    paused = {}
    audit = {}
    for name, index in (("captions",control),(best,augmented)):
        paused[name],audit[name] = pause_checks(cases,embeddings,index,records,name,settings["thresholds"][name])
    report = dict(split=split,settings=settings,methods=reports,versus=pairs,paused=paused,
                  evidence=strict_evidence(cases,decisions[best],grid,threshold),checks=probes.hygiene(cases,records),
                  document_hashes=docs.hashes,query_hash=sha(embeddings.tobytes()),
                  dense=len(dense),grid=len(items))
    runtime = None
    if not replay:
        path = CACHE/(split+"-passages.npz")
        passages.save(path,items,fields,encoding.REVISION,best,threshold)
        runtime = benchmark(path,cases,decisions[best],threshold)
    return report, dict(library=decisions,paused=audit,
                        midpoints={r["id"]:r["at"] for r in cases}),runtime
