"""Compare the dashboard and its predecessor on the already published Canvas development quarter."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path

from evals.replay import run, protocol
from learning import routing, recommend

HERE = Path(__file__).resolve().parent


def compare(ds, scenarios, previous):
    reference, current = [], []
    users, cache, catalog_cache = [], {}, {}
    n_changed = 0
    for case in scenarios:
        state = run.build_state(case, ds, "history_only")
        key = (case.quarter, case.prefix, case.candidates)
        if key not in cache:
            # Only registration history is supplied. There are no clicks, goals or launch dates.
            pair = []
            for model in (recommend, routing):
                catalog = run.build_catalog(case, ds, catalog_cache)
                ranked = model.recommend(catalog, dict(enrolled=list(state["enrolled"])), k=protocol.K)
                assert len(ranked) <= protocol.K and len(set(ranked)) == len(ranked)
                assert set(ranked) <= set(case.candidates)
                pair.append(ranked)
            cache[key] = pair
        old, new = cache[key]
        n_changed += old != new
        users.append(case.user)
        for ranking, out in ((old,reference),(new,current)):
            out.append(run.metrics.score_ranking(ranking,case.targets,set(case.candidates),protocol.K))
    def summary(pairs):
        return run.metrics.bootstrap({out:[r[raw] for r in pairs] for raw,out in run.METRIC_NAMES.items()},
                                     users,protocol.BOOTSTRAP_RESAMPLES,protocol.BOOTSTRAP_SEED)
    diff = [{k:new[k]-old[k] for k in old} for old,new in zip(reference,current,strict=True)]
    base = summary(reference)
    assert base == previous["metrics"]["product[history_only]"]
    assert len(users)==previous["info"]["queries"]==len(set(users))
    return dict(quarter=protocol.DEV_QUARTERS[0], n=len(users), distinct_inputs=len(cache),
                changed=n_changed, before=base, current=summary(current), paired=summary(diff),
                hits=sum(int(r["hit@k"]) for r in current))


def replay():
    previous = HERE.parent/"evidence/results/replay-dev.json"
    old = json.loads(previous.read_bytes())
    assert old["run"]["split"]=="dev" and protocol.DEV_QUARTERS == ("2015 Q1",)
    assert old["run"]["protocol_sha256"] == protocol.protocol_sha256()
    assert old["run"]["eval_code_sha256"] == run._sha_files(Path(run.__file__).parent.glob("*.py"))
    assert old["run"]["data_sha256"] == run.fetch.PINNED_SHA256[run.fetch.CSV_NAME]
    ds = run.load(run._verify_default_data())
    rows,_ = run.build_queries(ds,run.quarter_index(protocol.DEV_QUARTERS[0]))
    result = compare(ds,rows,old)
    paths = [Path(__file__).resolve(), previous, *[run.ROOT/"learning"/(f+".py")
                                                 for f in ("routing","suggestions","recommend")]]
    result["sha256"] = {str(p.relative_to(run.ROOT)):sha256(p.read_bytes()).hexdigest() for p in paths}
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,help="Write a new development record. Default checks the stored result.")
    args=parser.parse_args()
    if not __debug__ or (args.out and args.out.exists()):
        parser.error("Use assertions and a fresh output path")
    result=replay()
    if args.out:
        with args.out.open("x") as f:
            json.dump(result,f,indent=2)
            f.write("\n")
    else:
        assert result == json.loads((HERE/"registrations.json").read_bytes())
    print("Known development registrations",result["n"],"changed",result["changed"],
          "hits",result["hits"],"nDCG@3",result["current"]["ndcg@3"],"delta",result["paired"]["ndcg@3"])
