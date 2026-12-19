"""Development, sealed comparison and offline recount. No generation or network access."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import gzip
import json

from learning import moments, passages
from . import metrics, probes
from .smoke import HERE, ROOT, RECEIPTS, put, read, sha

RESULTS = HERE / "results"
SEAL = HERE / "selection.json"
START = HERE / "test-start.json"


def code():
    paths = [*HERE.glob("*.py"),HERE/"PROTOCOL.md",HERE/"AUDIT.md",
             *RECEIPTS.glob("*.json*")]
    for name in ("gp","tb"):
        paths.extend((HERE/name/"fetch.py",HERE/name/"sources.json"))
    for name in ("moments","passages","segments","retrieval","encoding","provider"):
        paths.append(ROOT/"learning"/(name+".py"))
    for name in ("queries","prepare","vision","metal"):
        paths.append(HERE.parent/"lecture"/(name+".py"))
    paths.extend([ROOT/"scripts/describe_moment.py", ROOT/"scripts/setup_search.py"])
    return {str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in sorted(paths)}


def weights():
    from learning import encoding
    from evals.lecture.run import digest
    found = {f:digest(encoding.PATH/f) for f in encoding.FILES}
    if found!=read(ROOT/".local/find/manifest.json")["weights"]:
        raise ValueError("Embedding weights changed")
    return dict(revision=encoding.REVISION,weights=found)


def report_path(split):
    return RESULTS/(split+".json")


def raw_path(split):
    return RESULTS/(split+"-decisions.json.gz")


def save(split,report,decisions,runtime):
    RESULTS.mkdir(parents=True,exist_ok=True)
    blob = gzip.compress(json.dumps(decisions,sort_keys=True,allow_nan=False,
                                    separators=(",",":")).encode(),mtime=0)
    with raw_path(split).open("xb") as f:
        f.write(blob)
    put(report_path(split),dict(report=report, measurements=runtime, rows_sha256=sha(blob),
                                gates=decision(report,runtime)))


def decision(report, runtime):
    if report["split"]!="test":
        return None
    systems = report["methods"]
    return metrics.gates(systems[report["settings"]["selected"]],systems["captions"],
                         systems["dense"],runtime["median_ms"])


def seal_data():
    dev = read(report_path("dev"))["report"]
    return dict(code=code(),probes=probes.fingerprint(),dev=sha(report_path("dev").read_bytes()),
                settings=dev["settings"],document_hashes=dev["document_hashes"])


def check():
    seal = read(SEAL)
    if seal["experiment"]!=seal_data():
        raise ValueError("Experiment changed after freezing")
    return seal


def show(result):
    print(result["split"],result["settings"]["selected"])
    for arm in metrics.CONTROLS+metrics.NOTES:
        a = result["methods"][arm]
        d = a["overall"]
        print(arm, "first",d["first"],"visible",d["hit"],"raw",d["raw"],
              "false",d["suggested"],"min",round(a["minimum"],6))


def reconstruct(raw):
    return [passages.Found(moments.Interval(*h[:4]),h[4]) for h in raw]


def verified_rows(split):
    """Re-count from stored source times, scores and authored references only."""
    result = read(report_path(split))
    blob = raw_path(split).read_bytes()
    assert sha(blob)==result["rows_sha256"]
    decisions = json.loads(gzip.decompress(blob))
    report = result["report"]
    assert report["split"]==split
    rows = [row for i in ([1] if split=="dev" else [2,3])
            for row in read(probes.PATH/f"m{i}.json")]
    ids = {r["id"] for r in rows}
    assert len(ids)==len(rows)==(60 if split=="dev" else 120)
    assert decisions["midpoints"].keys()==ids
    for row in rows:
        midpoint = decisions["midpoints"][row["id"]]
        if row["lesson"]:
            assert abs(row["at"]-midpoint)<=.001001
        else:
            assert midpoint is None
        row["at"] = midpoint
    methods = report["methods"]
    assert methods.keys()==set(metrics.CONTROLS+metrics.NOTES)==decisions["library"].keys()
    outcomes = {}
    for method,top in decisions["library"].items():
        assert top.keys()==ids
        ranks = [reconstruct(top[row["id"]]) for row in rows]
        for hits in ranks:
            assert len(hits)<=3 and sorted(hits,key=lambda h:-h.score)==hits
            for j,h in enumerate(hits):
                assert -1<=h.score<=1
                assert all(o.interval.lesson!=h.interval.lesson or abs(o.interval.at-h.interval.at)>=30
                           for o in hits[:j])
        minimum = report["settings"]["thresholds"][method]
        if split=="dev":
            assert metrics.tune(rows,ranks)==minimum
        outcomes[method] = [metrics.outcome(r,hits,[h for h in hits if h.score>=minimum])
                            for r,hits in zip(rows,ranks,strict=True)]
        assert methods[method]==dict(minimum=minimum,**metrics.report(outcomes[method]))
    best = report["settings"]["selected"]
    if split=="dev":
        assert best==metrics.choose(methods)
    assert report["versus"]=={name:metrics.paired(outcomes[best],outcomes[name]) for name in metrics.CONTROLS}
    assert decisions["paused"].keys()=={best,"captions"}
    for name,scoped in decisions["paused"].items():
        assert scoped.keys()=={r["id"] for r in rows if r["lesson"]}
        for label in ("first","later"):
            for recency in (False,True):
                scored = []
                for r in rows:
                    if r["id"] not in scoped:
                        continue
                    d = scoped[r["id"]][label]
                    hits = reconstruct(d["recent" if recency else "results"])
                    assert all(h.interval.end<=d["pause"] and h.interval.lesson==r["lesson"] for h in hits)
                    kept = [h for h in hits if recency or h.score>=methods[name]["minimum"]]
                    scored.append(metrics.outcome(r,hits,kept))
                assert report["paused"][name][label+("_recent" if recency else "")]==metrics.totals(scored)
    assert decision(report,result["measurements"])==result["gates"]
    return report, decisions


def run(action, *, confirm=False, replay=False):
    if action=="dev":
        from .study import experiment
        if SEAL.exists() or START.exists() or report_path("dev").exists():
            raise ValueError("Development already recorded")
        report,decisions,runtime = experiment("dev")
        save("dev",report,decisions,runtime)
        show(verified_rows("dev")[0])
        print(runtime)
    elif action=="freeze":
        from .study import experiment
        if verified_rows("dev")!=experiment("dev",replay=True)[:2]:
            raise ValueError("Development replay mismatch")
        put(SEAL,dict(experiment=seal_data(),encoder=weights(),at=datetime.now(timezone.utc).isoformat()))
        print("Frozen",sha(SEAL.read_bytes()))
    elif action=="test":
        if not confirm:
            raise ValueError("Use --confirm-holdout for the one authorised test")
        from .study import experiment
        sealed = check()
        from .study import validate_settings
        validate_settings("test",sealed["experiment"]["settings"])
        if sealed["encoder"]!=weights():
            raise ValueError("Wrong weights")
        put(START,dict(seal=sha(SEAL.read_bytes()),at=datetime.now(timezone.utc).isoformat()))
        settings = sealed["experiment"]["settings"]
        report,decisions,runtime = experiment("test",settings=settings)
        if report["document_hashes"]!=sealed["experiment"]["document_hashes"]:
            raise ValueError("Changed document vectors")
        save("test",report,decisions,runtime)
        show(verified_rows("test")[0])
        print(runtime,decision(report,runtime))
    elif action=="verify":
        sealed = check()
        if read(START)["seal"]!=sha(SEAL.read_bytes()):
            raise ValueError("Changed seal")
        if replay:
            from .study import experiment
            assert sealed["encoder"]==weights()
        for split in ("dev","test"):
            result, rows = verified_rows(split)
            assert sealed["experiment"]["settings"]==result["settings"]
            assert sealed["experiment"]["document_hashes"]==result["document_hashes"]
            if replay:
                settings = result["settings"] if split=="test" else None
                assert (result,rows)==experiment(split,settings=settings,replay=True)[:2]
            print(split,"replay" if replay else "recount","verified",len(result["methods"]),"methods")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=["dev","freeze","test","verify"])
    cli.add_argument("--confirm-holdout",action="store_true")
    cli.add_argument("--replay",action="store_true")
    args = cli.parse_args()
    if not __debug__:
        cli.error("Run with assertions enabled")
    run(args.action,confirm=args.confirm_holdout,replay=args.replay)
