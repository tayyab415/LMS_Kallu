"""Development choice, one locked test, and an offline aggregate verifier for chapter search."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
import subprocess
from time import perf_counter

import numpy as np

from learning import find
from learning.encoding import Encoder, REVISION, ROOT, PATH
from evals.find.build import CACHE, CATS, docs

HERE = Path(__file__).resolve().parent
PROBES = HERE / "probes"
LOCK = HERE / "freeze.json"
RESULTS = HERE / "results"
META = CACHE / "manifest.json"
ASSET = RESULTS / "moments.json"
LABELS, LESSONS, CHAPTERS = zip(*docs())
STARTS = {k: ch["start"] for k, ch in zip(LABELS, CHAPTERS)}
TEXT = {"speech", "summary", "combined", "notes", "spoken", "caption"}
VISUAL = {"mid", "pooled", "video", "backward", "interleaved"}
KINDS = ("en", "hi", "hinglish", "visual")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path, obj, exclusive=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x" if exclusive else "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, allow_nan=False, sort_keys=True)
        f.write("\n")


def specs():
    # All weights are independent of the query, its language, and the target.
    for n in (256, 768):
        for field in sorted(TEXT | VISUAL):
            yield field + str(n), {"dimensions": n, "weights": {field: 1.0}}
        for main in ("notes", "spoken", "combined"):
            for addition in ("caption", "pooled", "video", "backward", "interleaved", "combined", "notes"):
                if main == addition:
                    continue
                for bonus in (.25, .5):
                    if bonus == .5 and main == "combined" and addition == "notes":
                        continue
                    key = f"{main}+{addition}{int(bonus*100)}-{n}"
                    yield key, {"dimensions": n, "weights": {main: 1-bonus, addition: bonus}}


def tokens(phrase):
    return re.findall(r"\w+", phrase.casefold())


def controls(queries):
    corpus = [Counter(tokens(" ".join([l["title"], c["title"], c["text"], c["visual"]])))
              for l, c in zip(LESSONS, CHAPTERS)]
    n = len(corpus)
    df = Counter(t for doc in corpus for t in doc)
    mean = sum(c.total() for c in corpus) / n
    title = np.zeros((len(queries), n))
    bm = np.zeros_like(title)
    for i, q in enumerate(queries):
        term = q.strip().casefold()
        for j, (lesson, chapter, doc) in enumerate(zip(LESSONS, CHAPTERS, corpus)):
            title[i, j] = int(any(term in k.casefold() for k in (lesson["title"], chapter["title"])))
            a = 1.2*(.25+.75*doc.total()/mean)
            bm[i, j] = sum(math.log1p((n-df[t]+.5)/(df[t]+.5)) * 2.2*doc[t]/(doc[t]+a)
                           for t in set(tokens(q)) if doc[t])
    return {"literal": title, "bm25": bm}


def features():
    names = TEXT | VISUAL
    stacks = {key: [] for key in sorted(names)}
    for label in LABELS:
        with np.load(CACHE / (label + ".npz"), allow_pickle=False) as row:
            for key in stacks:
                stacks[key].append(row[key])
    return {k: np.stack(v) for k, v in stacks.items()}


def encode(split, rows):
    cache = CACHE / f"queries-{split}.npz"
    stamp = digest(PROBES / (split + ".json")) + digest(ROOT / "learning/encoding.py") + digest(META)
    if not cache.exists():
        start = perf_counter()
        encoder = Encoder()
        cold = perf_counter() - start
        data = {"stamp": stamp, "load_s": cold}
        for task in ("query", "similar"):
            values, times = [], []
            for row in rows:
                then = perf_counter()
                values.append(getattr(encoder, task)(row["query"].strip()))
                times.append((perf_counter() - then) * 1000)
            data[task] = np.stack(values)
            data[task + "_ms"] = times
        tmp = cache.with_suffix(".tmp.npz")
        np.savez(tmp, **data)
        tmp.replace(cache)
    with np.load(cache, allow_pickle=False) as d:
        if str(d["stamp"]) != stamp:
            raise ValueError("Query cache needs a different namespace")
        return dict(d)


def hits(matrix, rows, lexical=False):
    rank = np.argsort(-matrix, axis=1, kind="stable")[:, :5]
    totals = []
    for row, indices, values in zip(rows, rank, matrix):
        targets = row["targets"]
        retrieved = [LABELS[i] for i in indices if not lexical or values[i] > 0]
        first = retrieved[0] if retrieved else ""
        lesson = first.split(".")[0]
        position = next((i+1 for i, label in enumerate(retrieved) if label in targets), 0)
        totals.append(dict(top=float(values[indices[0]]), hit1=int(position == 1),
            hit3=int(1 <= position <= 3), strict=int(bool(targets) and first == targets[0]),
            lesson=int(lesson in [k.split(".")[0] for k in targets]),
            mrr5=1/position if position else 0,
            offset=abs(STARTS[first] - STARTS[targets[0]]) if targets and first else None,
            same=bool(first and targets and lesson == targets[0].split(".")[0]),
            kind=row["kind"] if targets else "unknown",
            cluster=targets[0].split(".")[0] if targets else "", top5=retrieved))
    return totals


def fit_threshold(rows):
    yes = [x["top"] for x in rows if x["cluster"]]
    no = [x["top"] for x in rows if not x["cluster"]]
    candidates = sorted(set(yes+no))
    cuts = [candidates[0], *[(x+y)/2 for x,y in zip(candidates, candidates[1:])],
            math.nextafter(candidates[-1], math.inf)]
    # Use integer numerators, then prefer keeping more known queries.
    def utility(cut):
        return len(no)*sum(x >= cut for x in yes) + len(yes)*sum(x < cut for x in no), -cut
    return max(cuts, key=utility)


def wilson(numerator, n):
    if not n:
        return None
    z = 1.96
    p = numerator / n
    c = (p + z*z / (2*n)) / (1 + z*z/n)
    w = z * math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / (1+z*z/n)
    return [max(c-w, 0), min(c+w, 1)]


def by_group(group, cutoff):
    n = len(group)
    if not n:
        return {"n": 0}
    measured = {k: sum(r[k] for r in group) for k in ("hit1", "hit3", "strict", "lesson")}
    shown = [r for r in group if r["top"] >= cutoff and r["top5"]]
    kept = sum(r["hit1"] for r in shown)
    retained3 = sum(r["kept3"] for r in shown)
    any_time = [r["offset"] for r in group if r["offset"] is not None]
    same_time = [r["offset"] for r in group if r["same"]]
    return dict(n=n, **measured, mrr5=sum(r["mrr5"] for r in group)/n,
                wilson={k:wilson(x,n) for k,x in measured.items()},
                shown=len(shown), declined=n-len(shown), shown_right=kept,
                shown_wrong=len(shown)-kept, right3_after_filter=retained3,
                wrong_rate=(len(shown)-kept)/len(shown) if shown else None,
                median_start_error_s=statistics.median(any_time) if any_time else None,
                median_start_same_lesson_s=statistics.median(same_time) if same_time else None)


def summarise(pairs, cutoff):
    known = [r for r in pairs if r["cluster"]]
    unknown = [r for r in pairs if not r["cluster"]]
    rejected = sum(r["top"] < cutoff or not r["top5"] for r in unknown)
    return {"known": by_group(known,cutoff),
            **{k:by_group([r for r in known if r["kind"]==k],cutoff) for k in KINDS},
            "unknown":{"n":len(unknown),"declined":rejected,"returned":len(unknown)-rejected,
                       "wilson":wilson(rejected, len(unknown))}, "minimum":cutoff}


def choose(totals, choices):
    def key(name):
        info = totals[name]["known"]
        s = choices[name]
        return (info["hit1"],info["hit3"],round(info["mrr5"],10),
                -s["dimensions"]*len({k in find.SYMMETRIC for k in s["weights"]}),
                -len(s["weights"]))
    # The backwards control and the lecture-only baseline are ineligible.
    allowed = [k for k,s in choices.items() if not {"backward","summary"} & s["weights"].keys()]
    best = max(allowed, key=key)
    text = max((k for k in allowed if choices[k]["weights"].keys() <= TEXT), key=key)
    if (key(best)[0]-key(text)[0]<=1
            and totals[best]["visual"]["hit1"] <= totals[text]["visual"]["hit1"]):
        return text
    return best


def interval(a,b):
    groups = {}
    for x,y in zip(a,b,strict=True):
        if x["cluster"]:
            groups.setdefault(x["cluster"], []).append(x["hit1"]-y["hit1"])
    sizes = np.array([len(v) for v in groups.values()])
    changes = np.array([sum(v) for v in groups.values()])
    sample = np.random.default_rng(181226).integers(len(sizes),size=(10000,len(sizes)))
    draws = changes[sample].sum(1)/sizes[sample].sum(1)
    return dict(lessons=len(sizes), difference=changes.sum().item()/sizes.sum().item(),
                ci95=np.quantile(draws,[.025,.975]).tolist(),
                wins=sum(i>0 for v in groups.values() for i in v),
                losses=sum(i<0 for v in groups.values() for i in v))


def fingerprint():
    files = [Path(__file__), HERE/"build.py", HERE/"PROTOCOL.md", PROBES/"PROTOCOL.md",
             ROOT/"learning/encoding.py", ROOT/"learning/find.py", META, CATS, PROBES/"MANIFEST.json",
             *[CACHE/(l+".npz") for l in LABELS], ASSET, RESULTS/"dev.json"]
    for p, h in read(PROBES/"MANIFEST.json").items():
        if digest(PROBES/p)!=h:
            raise ValueError("Changed probe file")
    meta = read(META)
    for base, section in ((ROOT/"media","media"),(PATH,"weights")):
        for p, h in meta[section].items():
            if digest(base/p)!=h:
                raise ValueError(f"Changed asset {p}")
    return {str(p.relative_to(ROOT)):digest(p) for p in files}


def compare(split, verify=False):
    sealed = split=="test"
    path = RESULTS / (split+".json")
    if not sealed and LOCK.exists() and not verify:
        raise ValueError("Development choice is frozen")
    if sealed and not verify and (not LOCK.exists() or path.exists()):
        raise ValueError("Test requires a freeze and a new result")
    if (sealed or verify) and read(LOCK)["files"] != fingerprint():
        raise ValueError("Freeze has changed")
    if read(PROBES/"MANIFEST.json")[split+".json"]!=digest(PROBES/(split+".json")):
        raise ValueError("Changed probes")
    data=read(PROBES/(split+".json"))
    if {(r["kind"] if r["targets"] else "unknown") for r in data} != set(KINDS)|{"unknown"}:
        raise ValueError("Missing language")
    vectors=features()
    if verify and not (CACHE / f"queries-{split}.npz").exists():
        raise ValueError("Offline replay needs cached embeddings")
    queries=encode(split,data)
    systems,details={},{}
    specs_by_name=dict(specs())
    lexical=controls([r["query"] for r in data])
    dev=read(RESULTS/"dev.json") if sealed else None
    asset=read(ASSET) if sealed or verify else None
    if asset:
        unpacked=find.unpack(asset,REVISION,CATS.read_bytes())
    for name in [*lexical,*specs_by_name]:
        if name in lexical:
            sims=lexical[name]
        else:
            spec=specs_by_name[name]
            matrices=find.fuse(vectors,**spec)
            sims=find.score(matrices,queries)
            if asset and spec == asset["spec"] and not np.array_equal(sims,find.score(unpacked,queries)):
                raise ValueError("Shipped index score mismatch")
        result=hits(sims,data,name in lexical)
        cutoff=dev["methods"][name]["minimum"] if sealed else (1e-9 if name in lexical else fit_threshold(result))
        idx={k:i for i,k in enumerate(LABELS)}
        for case,row,scores in zip(data,result,sims):
            row["kept3"]=int(any(k in case["targets"] and float(scores[idx[k]]) >= cutoff
                                 for k in row["top5"][:3]))
        systems[name]=summarise(result,cutoff)
        details[name]=result
    winner=dev["selected"] if sealed else choose(systems,specs_by_name)
    spec=specs_by_name[winner]
    threshold=systems[winner]["minimum"]
    selected=find.pack(LABELS,find.fuse(vectors,**spec),spec,threshold,REVISION,CATS.read_bytes())
    if asset and asset != selected:
        raise ValueError("Changed deployed index")
    comparisons={name:interval(details[winner],cases) for name,cases in details.items()
                 if name in ("literal","bm25","notes768","spoken768","video768","pooled768","combined768",
                             "caption768","interleaved768","speech768","summary768","backward768")}
    cosine=np.sum(vectors["video"]*vectors["backward"],axis=1)
    overall=systems[winner]["known"]
    gate=overall["hit3"]>=.75*overall["n"] and overall["hit1"]>max(systems[k]["known"]["hit1"] for k in lexical)
    stats=dict(split=split,selected=winner,spec=spec,passed=gate,minimum=threshold,methods=systems,
               selected_vs=comparisons,revision=REVISION,encoding_ms={k:np.quantile(queries[k+"_ms"],[.5,.95]).tolist()
               for k in ("query","similar")},cold_s=float(queries["load_s"]),
               video_forward_reverse_cosines=np.quantile(cosine,[0,.5,1]).tolist(),
               forward_vs_reverse=interval(details["video768"],details["backward768"]),
               queries_sha256=digest(CACHE/f"queries-{split}.npz"))
    if verify:
        if stats != read(path):
            raise ValueError("Results do not reproduce")
    else:
        if not sealed:
            write(ASSET,selected)
            write(CACHE/"dev-mistakes.json",[dict(probe=c,ranking=h) for c,h in zip(data,details[winner])
                                              if c["targets"] and not h["hit1"]])
            write(CACHE/"dev-scores.json",details)
        write(path,stats,exclusive=sealed)
    print("Matched existing aggregates." if verify else path.name,winner,overall["n"],overall["hit1"],
          overall["hit3"],"after filtering",overall["shown_right"],overall["right3_after_filter"],
          "unknowns returned",systems[winner]["unknown"]["returned"],"gate",gate)


def freeze():
    if not (RESULTS/"dev.json").exists() or LOCK.exists():
        raise ValueError("Missing development run or already frozen")
    dev=read(RESULTS/"dev.json")
    asset=read(ASSET)
    assert asset["spec"]==dev["spec"] and asset["minimum"]==dev["minimum"]
    write(LOCK,dict(files=fingerprint(),selected=dev["selected"],
          base_commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()),exclusive=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("dev","freeze","test","verify"))
    p.add_argument("--confirm-holdout",action="store_true")
    args=p.parse_args()
    if args.action=="freeze":
        freeze()
    elif args.action=="verify":
        for s in ("dev","test"):
            compare(s,True)
    elif args.action=="test" and not args.confirm_holdout:
        p.error("Test requires --confirm-holdout")
    else:
        compare(args.action)
