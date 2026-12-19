"""Assign one blind grade to each distinct activity, including identical outputs across methods."""
import argparse
from collections import Counter

from evals.workshop import judge
from .run import ARMS, FREEZE, HERE, ROOT, dumps, load, reconstruct, require, save, verify

ALL = (*ARMS, "combined")


def panel():
    require(FREEZE.exists(),"Requires frozen inputs")
    verify("panel")
    data,_=reconstruct("panel")
    entries=[]
    keys={}
    lookup={}
    for r in data:
        if r["expected"]!="answer":
            continue
        arm,key,output=r["arm"],r["id"],r["output"]
        ref=(key,dumps(output))
        if output and ref not in keys:
            require(arm!="combined","Combined must only select earlier activities")
            keys[ref]=arm,key
            entries.append((arm,key,r["section"],output))
        lookup[arm,key]=keys.get(ref)
    require(len(lookup)==36*len(ALL),"Missing or repeated trial")
    study=judge.Study("second",entries,set(ARMS),"combined",packets=ROOT/".local/secondpass/blind",
                      reviews=HERE/"reviews",calibration=HERE/"controls/calibration.json")
    return study,lookup


def score(study,lookup,readers):
    require(len(set(readers))==len(readers)>=2,"Distinct reviewers required")
    graded,calibration=zip(*(judge.assess_reader(study,r) for r in readers))
    result={}
    counts={}
    good={}
    for arm in ALL:
        votes=result[arm]={}
        for (a,k),ref in lookup.items():
            if a==arm:
                votes[k]=[g[ref] if ref else {"grade":"missing","why":"No result."} for g in graded]
        good[arm]={k:all(x["grade"]=="pass" for x in v) for k,v in votes.items()}
        metrics=counts[arm]={}
        for label in ("all","quiz","explain","gp","threeblue","mock"):
            subset={k:[x["grade"] for x in v] for k,v in votes.items()
                    if label=="all" or k.startswith(label+".") or k.endswith("."+label)}
            metrics[label]=dict(n=len(subset),useful=sum(good[arm][k] for k in subset),
                missing=sum("missing" in x for x in subset.values()),
                any_wrong=sum("wrong" in x for x in subset.values()),
                disagreement=sum(len(set(g=="pass" for g in x))>1 for x in subset.values()),
                by_reader=[dict(Counter(v[i] for v in subset.values())) for i in range(len(readers))])
    pairs={a:judge.paired(good,a,"combined") for a in ARMS}
    require(pairs["author"]["losses"]==0,"Replaced an initial answer")
    return dict(counts=counts,votes=result,controls=dict(zip(readers,calibration)),paired=pairs)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--readers",nargs="+",default=["r1","r2"])
    p.add_argument("--score",action="store_true")
    args=p.parse_args()
    require(all(r.isalnum() for r in args.readers),"Invalid reader")
    study,lookup=panel()
    study.reviews.mkdir(exist_ok=True)
    for r in args.readers:
        print(judge.pack(study,r))
    if args.score:
        out=score(study,lookup,args.readers)
        file=study.reviews/("second-"+"-".join(args.readers)+".json")
        if not file.exists():
            save(file,out)
        require(load(file)==out,"Recount differs")
        for arm,m in out["counts"].items():
            print(arm,m["all"])
        for reader,quality in out["controls"].items():
            print(reader,quality["binary_correct"],quality["severe_detected"],quality["qualified"])
        print("Paired against Author",out["paired"]["author"])
