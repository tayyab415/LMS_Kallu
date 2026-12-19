"""Scoped retrieval over real cached captions. No generative API, prompt or query log."""
from __future__ import annotations

from math import isfinite, nextafter
from statistics import median
from time import perf_counter_ns
import numpy as np

from learning import encoding, recordings, retrieval
from evals.lecture import prepare, queries
from . import data, decision, scoring

INDEX = data.CACHE/"captions.npz"


def prepare_index():
    videos = data.records()
    items = data.corpus(videos)
    matrix, seconds = prepare.text_data(items,"gemma",False)
    recordings.save(INDEX,items,matrix,encoding.REVISION)
    return dict(bytes=INDEX.stat().st_size,windows=len(items),seconds=round(seconds,3),
                recordings=data.roster(videos),index=data.digest(INDEX))


def archive(videos):
    items,table = recordings.load(INDEX,encoding.REVISION)
    if items!=data.corpus(videos):
        raise ValueError("Index is not for these recordings")
    return retrieval.Collection(items,{"gemma":table})


def settings_valid(split, settings):
    if split=="dev" and settings is None:
        return
    if not (split=="test" and isinstance(settings,dict) and
            settings.get("selected") in decision.RULES and
            isinstance(settings.get("minimum"),dict) and
            settings["minimum"].keys()==set(decision.CONTROLS+decision.RULES) and
            all(type(t) in (float,int) and isfinite(t) for t in settings["minimum"].values()) and
            all(settings["minimum"][k]==v for k,v in decision.settings().items()) and
            isinstance(settings.get("learner"),dict) and
            len(settings["learner"].get("weights",()))==5 and
            all(isfinite(x) for x in [*settings["learner"]["weights"],settings["learner"]["intercept"]])):
        raise ValueError("Freeze the settings on development before opening the reserve")


def row_for(trial, ranking, method, model):
    hits, scores = decision.options(ranking,method,model)
    if any(h.passage.lesson!=trial["lesson"] or h.end>trial["at"] for h in hits):
        raise ValueError("A future or out-of-scope result crossed the pause")
    return dict(**trial,scores=scores,results=[[h.start,h.passage.at,h.end] for h in hits],
                relevant=[scoring.relevant(trial,h) for h in hits])


def evaluate(events, minimum, selected=None):
    outcomes = {k:scoring.decide(v,minimum[k]) for k,v in events.items()}
    reports = {k:scoring.describe(rows) for k,rows in outcomes.items()}
    selected = selected or scoring.choose(reports)
    paired = {key:scoring.paired(outcomes[selected],outcomes[key])
              for key in ("archive","individual","all","recent")}
    return dict(selected=selected,methods=reports,comparisons=paired)


def verify_archive(raw, vectors, events):
    """The baseline must agree with the public archive method, including its threshold."""
    lookup = {row["q"].strip():vector for row, vector in zip(raw,vectors,strict=True)}
    class Cached:
        def query(self, query):
            return lookup[query]
    engine = recordings.Archive(INDEX,encoder=Cached(),revision=encoding.REVISION)
    for event in events:
        matches = engine.search(raw[event["request"]]["q"],lesson=event["lesson"],until=event["at"])
        actual = [[h.start,h.passage.at,h.end] for h in matches]
        expected = [hit for hit,score in zip(event["results"],event["scores"],strict=True)
                    if score>=engine.minimum]
        if actual!=expected:
            raise ValueError("Archive baseline diverged from the public method")
    return len(events)


def benchmark(raw, trials, settings, events):
    from learning.encoding import Encoder
    start = perf_counter_ns()
    encoder = Encoder()
    engine = recordings.Archive(INDEX,encoder=encoder,revision=encoding.REVISION)
    method = settings["selected"]
    model = settings["learner"]
    threshold = settings["minimum"][method]
    def search(t):
        vec = encoder.query(raw[t["request"]]["q"].strip())
        r = decision.retrieve(engine.collection,vec,t["lesson"],t["at"])
        hits, scores = decision.options(r,method,model)
        return [[h.start,h.passage.at,h.end] for h,s in zip(hits,scores,strict=True) if s>=threshold]
    cold = search(trials[0])
    cold_ms = (perf_counter_ns()-start)/1e6
    measurements = []
    for j,(t,event) in enumerate(zip(trials,events[method],strict=True)):
        start = perf_counter_ns()
        got = search(t)
        measurements.append((perf_counter_ns()-start)/1e6)
        if got!=[h for h,s in zip(event["results"],event["scores"],strict=True) if s>=threshold]:
            raise ValueError("Runtime mismatch")
        if not j and cold!=got:
            raise ValueError("Cold search mismatch")
    return dict(count=len(measurements),median_ms=round(median(measurements),3),
                cold_ms=round(cold_ms,3),p95_ms=round(float(np.quantile(measurements,.95)),3))


def boundaries(index, questions, raw):
    checked = 0
    for lid in sorted({r["lesson"] for r in raw}):
        vector = questions[next(i for i,r in enumerate(raw) if r["lesson"]==lid)]
        ends = {s.end for s in index.items if s.lesson==lid}
        for end in ends:
            for bound in (nextafter(end,-1.),end):
                visible = index.select(lid,bound)
                assert all(s.lesson==lid and s.end<=bound for s in visible.items)
                assert len(visible.items)==sum(s.lesson==lid and s.end<=bound for s in index.items)
                result = decision.retrieve(index,vector,lid,bound)
                assert all(h.passage.lesson==lid and h.end<=bound for h in result.hits+result.recent)
                checked+=1
    return checked


def run(split,settings=None,*,replay=False):
    settings_valid(split,settings)
    videos = data.records()
    index = archive(videos)
    raw = data.read_set(split,videos)
    queries_matrix,_ = queries.query_data(raw,"gemma",replay)
    trials = list(data.trials(raw,videos))
    ranked = []
    for t in trials:
        vec = queries_matrix[t["request"]]
        r = decision.retrieve(index,vec,t["lesson"],t["at"])
        if t["target"] and not any(s.start<=t["target"][0] and s.end>=t["target"][1]
                                  for s in index.select(t["lesson"],t["at"]).items):
            raise ValueError("Label is not reachable through the eligible raw input")
        ranked.append(r)
    if split=="dev":
        train = [(t["lesson"],r.features,any(scoring.relevant(t,h) for h in r.hits))
                 for t,r in zip(trials,ranked,strict=True)]
        folds, full = decision.folds(train)
        thresholds = decision.settings()
    else:
        folds, full = {},settings["learner"]
        thresholds = settings["minimum"]
    events = {}
    for method in decision.CONTROLS+decision.RULES:
        events[method] = [row_for(t,r,method,folds.get(t["lesson"],full))
                          for t,r in zip(trials,ranked,strict=True)]
        if split=="dev" and method in decision.RULES:
            thresholds[method] = scoring.scan(events[method])
    result = evaluate(events,thresholds,None if settings is None else settings["selected"])
    if split=="dev":
        settings=dict(learner=full,selected=result["selected"],minimum=thresholds)
    result.update(split=split,settings=settings,folds=folds,requests=data.diagnostics(raw,videos),
                  verified_archive=verify_archive(raw,queries_matrix,events["archive"]),
                  embeddings=prepare.digest(queries_matrix.tobytes()),boundaries=boundaries(index,queries_matrix,raw))
    # The learned rule uses out-of-recording predictions in development. The final runtime
    # always uses the single refit model. Time the selected rule on reserved cases only.
    timing = benchmark(raw,trials,settings,events) if split=="test" and not replay else None
    return result,events,timing


if __name__=="__main__":
    result = prepare_index()
    data.save(data.HERE/"documents.json",result)
    print({k:v for k,v in result.items() if k!="recordings"})
