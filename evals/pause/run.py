"""One sealed test of removing bad matches during playback. Never calls a model provider."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import gzip
import json
from math import isfinite

from . import data, decision, scoring
from .data import HERE,ROOT,digest,read,save

SEAL=HERE/"freeze.json"
START=HERE/"test-start.json"
RESULTS=HERE/"results"


def snapshot():
    files = [*HERE.glob("*.py"), HERE/"documents.json", HERE/"PROTOCOL.md"]
    files += [HERE/x/f for x in ("gp","tb") for f in ("fetch.py","sources.json")]
    files += [ROOT/"learning"/f for f in ("encoding.py","retrieval.py","segments.py","recordings.py")]
    files += [HERE.parent/"lecture"/f for f in ("queries.py","prepare.py","timelines.py")]
    files += [HERE.parent/"moments/gp/fetch.py"]
    files += [data.PROBES/f"p{i}.json" for i in (1,2,3)]
    return {str(f.relative_to(ROOT)):digest(f) for f in sorted(files)}


def check_weights():
    from learning import encoding
    from .study import INDEX
    weights = read(ROOT/".local/find/manifest.json")["weights"]
    if {f:digest(encoding.PATH/f) for f in encoding.FILES}!=weights:
        raise ValueError("Wrong local embeddings")
    if digest(INDEX)!=read(HERE/"documents.json")["index"]:
        raise ValueError("Local snapshot changed")
    return dict(revision=encoding.REVISION,sha256=weights)


def summary_path(split):
    return RESULTS/f"{split}.json"


def trace_path(split):
    return RESULTS/f"{split}-events.json.gz"


def publish(split,report,events,timing):
    RESULTS.mkdir(parents=True,exist_ok=True)
    with trace_path(split).open("xb") as f:
        f.write(gzip.compress(json.dumps(events,sort_keys=True,allow_nan=False,
                                        separators=(",",":")).encode(),mtime=0))
    gates = None if timing is None else scoring.gates(report["methods"],report["selected"],timing["median_ms"])
    save(summary_path(split),dict(results=report,measurements=timing,gates=gates,rows=digest(trace_path(split))))
    print(split,report["selected"],"timing",timing,"gates",gates)
    for key in decision.CONTROLS+decision.RULES:
        s=report["methods"][key]["overall"]
        print(key,s["hit"],s["first"],s["early_suggestions"],s["absent_suggestions"],round(s["utility"],5))


def recount(split):
    from .study import evaluate
    saved=read(summary_path(split))
    assert saved["rows"]==digest(trace_path(split))
    events=json.loads(gzip.decompress(trace_path(split).read_bytes()))
    report=saved["results"]
    settings=report["settings"]
    assert split==report["split"] and settings["selected"]==report["selected"]
    assert events.keys()==set(decision.CONTROLS+decision.RULES)
    names=("id","lesson","language","case","target","at")
    targets=[tuple(t[k] for k in names) for t in events["archive"]]
    total=120 if split=="dev" else 240
    assert len({(t[0],t[3]) for t in targets})==len(targets)==total
    assert report["verified_archive"]==total
    assert all((row["target"] is not None)==(row["case"]=="after") for row in events["archive"])
    for key,d in events.items():
        assert [tuple(t[k] for k in names) for t in d]==targets
        for row in d:
            assert len(row["results"])==len(row["scores"])==len(row["relevant"])<=3
            assert all(isfinite(v) for v in row["scores"]) and sorted(row["scores"],reverse=True)==row["scores"]
            for i,(start,seek,end) in enumerate(row["results"]):
                assert 0<=start<=seek<end<=row["at"]
                assert all(abs(seek-e[1])>=30 for e in row["results"][:i])
                want=row["target"]
                assert row["relevant"][i]==bool(want and start<=want[0] and end>=want[1])
        if split=="dev" and key in decision.RULES:
            assert scoring.scan(d)==settings["minimum"][key]
    both=evaluate(events,settings["minimum"],settings["selected"] if split=="test" else None)
    assert all(report[k]==v for k,v in both.items())
    if split=="test":
        assert scoring.gates(report["methods"],report["selected"],
                             saved["measurements"]["median_ms"])==saved["gates"]
    return report,events


def frozen():
    seal=read(SEAL)
    if (seal["hashes"]!=snapshot() or seal["dev"]!=digest(summary_path("dev"))
            or read(summary_path("dev"))["results"]["settings"]!=seal["settings"]):
        raise ValueError("Study changed since development")
    return seal


def main(args):
    from . import study
    if args.action=="dev":
        if START.exists() or SEAL.exists() or summary_path("dev").exists():
            raise ValueError("Development already run")
        check_weights()
        publish("dev",*study.run("dev"))
        recount("dev")
    elif args.action=="freeze":
        if START.exists():
            raise ValueError("Test already attempted")
        initial=recount("dev")
        assert initial==study.run("dev",replay=True)[:2]
        save(SEAL,dict(hashes=snapshot(),encoder=check_weights(),dev=digest(summary_path("dev")),
                       settings=initial[0]["settings"],time=datetime.now(timezone.utc).isoformat()))
        print("Frozen",digest(SEAL))
    elif args.action=="test":
        if not args.confirm_holdout:
            raise ValueError("Use --confirm-holdout for the one test after freezing")
        seal=frozen()
        study.settings_valid("test",seal["settings"])
        assert seal["encoder"]==check_weights()
        save(START,dict(time=datetime.now(timezone.utc).isoformat(),seal=digest(SEAL)))
        publish("test",*study.run("test",seal["settings"]))
        recount("test")
    elif args.action=="verify":
        seal=frozen()
        assert read(START)["seal"]==digest(SEAL)
        for split in ("dev","test"):
            report,outputs=recount(split)
            assert report["settings"]==seal["settings"]
            if args.replay:
                assert seal["encoder"]==check_weights()
                settings=seal["settings"] if split=="test" else None
                assert study.run(split,settings,replay=True)[:2]==(report,outputs)
            print(split,len(outputs),"methods verified",len(outputs["archive"]),"trials")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("dev","freeze","test","verify"))
    p.add_argument("--replay",action="store_true")
    p.add_argument("--confirm-holdout",action="store_true")
    if not __debug__:
        p.error("Do not disable assertions")
    main(p.parse_args())
