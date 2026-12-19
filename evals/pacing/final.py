"""One guarded call to the frozen replay, plus a paired contrast on its very same predictions."""
from __future__ import annotations
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import sys

from evals.nextcourse import run
from evals.nextcourse import data as d
from evals.nextcourse.metrics import score_ranking, Bootstrap
from . import cohort, personal
from .score import HERE

LOCK=HERE/"lock.json"
PAIRED=HERE/"paired.json"
RESULT=run.RESULTS/"final.json"
TRACK=("evals.pacing.cohort","evals.pacing.personal")


def files():
    run.check_freeze()
    paths=sorted(HERE.glob("*.py"))+sorted((HERE/"models").glob("*.json"))
    paths.extend([HERE/"PROTOCOL.md",HERE/"development.json",run.FREEZE,d.CACHE/"dev.npz",
                  d.CACHE/"presentations.json",run.ROOT/"learning/recommend.py",run.RESULTS/"dev.json"])
    return {str(f.relative_to(run.ROOT)):run.sha(f) for f in paths}


def write(path, obj):
    with path.open("x") as fp:
        json.dump(obj,fp,sort_keys=True,indent=2,allow_nan=False)
        fp.write("\n")


@contextmanager
def retain(module):
    """Observe only the returned lists, in memory, for a paired calculation after the run."""
    records=[]
    original=module.recommend
    def capture(catalog,state,k=3):
        result=original(catalog,state,k)
        records.append(tuple(result))
        return result
    module.recommend=capture
    try:
        yield records
    finally:
        module.recommend=original


def compare(cohort_orders,personal_orders,official):
    # Rebuild the labels only. Neither ranker is called here.
    students=[]
    metrics={n:[] for n in TRACK}
    for g in d.iter_groups(d.load_split("final",confirm_holdout=True)):
        for case in g.cases:
            for name,orders in zip(TRACK,(cohort_orders,personal_orders)):
                scored=score_ranking(list(orders[len(students)]),case.targets,case.candidates)
                assert not scored["invalid"]
                metrics[name].append(scored["ndcg@3"])
            students.append(case.student)
    assert len(students)==len(cohort_orders)==len(personal_orders)==official["cases"]
    b=Bootstrap(students)
    for n,values in metrics.items():
        assert b.summary(values)==official["methods"][n]["ndcg@3"]
    pref,base=metrics[TRACK[1]],metrics[TRACK[0]]
    return dict(cases=len(students),learners=len(set(students)),personal_minus_cohort=b.paired(pref,base),
                wins=sum(a>b for a,b in zip(pref,base)),losses=sum(a<b for a,b in zip(pref,base)),
                lock=run.sha(LOCK),official=run.sha(RESULT))


def launch():
    if RESULT.exists() or PAIRED.exists() or run.FINAL_LOG.exists():
        raise ValueError("The resource test has already been opened")
    if json.loads(LOCK.read_text())!=files():
        raise ValueError("Pacing code, model, original controls or input changed")
    args=["--split","final","--confirm-holdout","--candidate",TRACK[0],"--candidate",TRACK[1]]
    # Use the existing harness unchanged, including the consent check, candidate hashes,
    # final log, model import path, fresh JSON inputs, controls and bootstrap.
    prior=sys.argv
    try:
        sys.argv=[prior[0],*args]
        with retain(cohort) as ordinary,retain(personal) as personalised:
            run.main(args)
    finally:
        sys.argv=prior
    result=json.loads(RESULT.read_bytes())
    for name in TRACK:
        assert result["methods"][name]["exceptions"]==0
    paired=compare(ordinary,personalised,result)
    write(PAIRED,paired)
    print(paired)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    a=p.add_mutually_exclusive_group(required=True)
    a.add_argument("--freeze",action="store_true")
    a.add_argument("--confirm-holdout",action="store_true")
    a.add_argument("--verify",action="store_true")
    args=p.parse_args()
    if not __debug__:
        p.error("Requires assertions")
    if args.freeze:
        write(LOCK,files())
    elif args.verify:
        assert json.loads(LOCK.read_text())==files()
        pair=json.loads(PAIRED.read_text())
        assert run.sha(LOCK)==pair["lock"] and run.sha(RESULT)==pair["official"]
        log=run.FINAL_LOG.read_text().splitlines()
        assert len(log)==1
        baseline=json.loads(RESULT.read_text())
        assert json.loads(log[0])["candidates"]==baseline["candidates"]
        a,b=[baseline["methods"][k]["ndcg@3"]["mean"] for k in TRACK]
        assert abs(pair["personal_minus_cohort"]["mean"]-(b-a))<1e-12
        print("Matched one final run, all input and model hashes, and the paired result.")
    else:
        launch()
