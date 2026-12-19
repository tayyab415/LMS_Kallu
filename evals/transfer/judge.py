"""Prepare masked packets and recompute agreement and paired outcomes after independent grading."""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import itertools
import random
from statistics import mean

from .run import HERE, ROOT, RUNS, load, rows, save, dumps, digest

PACKETS=ROOT/".local/transfer/blind"
REVIEWS=HERE/"reviews"


def items(mode):
    if mode=="seen":
        for row in rows(HERE.parent/"evidence/results/tutor/teachers-final/rows.jsonl"):
            if not row["id"].endswith(".early"):
                yield "original",row["id"],row["input"]["chapter"],row["output"]
    for row in rows(RUNS/(mode+"-final")/"rows.jsonl"):
        if row["expect"]=="answer":
            yield row["arm"],row["id"],row["section"],row["output"]


def control_data():
    return {c["id"]:c for c in load(HERE/"controls/calibration.json")}


def build(mode,reader):
    rng=random.Random("Orbit/181226/"+mode+"/"+reader)
    refs=list(items(mode))
    controls=control_data()
    rng.shuffle(refs)
    deck=[(a,k,ch,k.split(".")[-1],out) for a,k,ch,out in refs if out]
    deck.extend(("control",k,r["chapter"],r["kind"],r["output"]) for k,r in controls.items())
    rng.shuffle(deck)
    masked,link={},{}
    for a,k,ch,kind,out in deck:
        label=rng.randbytes(6).hex()
        assert label not in masked
        link[label]=(a,k)
        masked[label]={"section":{s:ch.get(s,"") for s in ("title","text","visual")},
                       "kind":kind,"item":{s:v for s,v in out.items() if s!="topic"}}
    return masked,link


def pack(mode,reader):
    packet,_=build(mode,reader)
    PACKETS.mkdir(parents=True,exist_ok=True)
    path=PACKETS/f"{mode}-{reader}.jsonl"
    content="".join(dumps({"id":k,**row})+"\n" for k,row in packet.items())
    if path.exists():
        if path.read_text()!=content:
            raise ValueError("Existing packet changed")
    else:
        path.write_text(content)
    return path


def assess_reader(mode,reader):
    deck,key=build(mode,reader)
    path=REVIEWS/f"{mode}-{reader}.json"
    result=load(path)
    if set(deck)!=set(result):
        raise ValueError("Missing or extra votes",reader, sorted(set(deck)^set(result)))
    votes={}
    counts=Counter()
    controls=control_data()
    for label,row in result.items():
        if (set(row)!={"grade","why"} or row["grade"] not in ("pass","weak","wrong")
                or type(row["why"]) is not str or len(row["why"].strip())<5):
            raise ValueError(reader, label,"Invalid verdict")
        a,k=key[label]
        voted=row["grade"]
        if a=="control":
            gold=controls[k]["grade"]
            counts["binary_correct"]+=(gold=="pass") == (voted=="pass")
            counts["exact"]+=voted==gold
            counts["severe_detected"]+=gold=="wrong" and voted=="wrong"
            counts["severe_total"]+=gold=="wrong"
            counts["n"]+=1
        else:
            votes[a,k]=row
    return votes,dict(counts,qualified=counts["binary_correct"]>=10 and
                      counts["severe_detected"]==counts["severe_total"],
                      packet=digest(pack(mode,reader)),grades=digest(path))


def paired(passes,arm):
    """One random sign per lecture, never one per answer."""
    units={}
    for key in passes["candidate"]:
        unit=".".join(key.split(".")[:2])
        units[unit]=units.get(unit,0)+int(passes["candidate"][key])-int(passes[arm][key])
    deltas=list(units.values())
    dist=[sum(d*s for d,s in zip(deltas,sign)) for sign in itertools.product([-1,1],repeat=len(deltas))]
    rng=random.Random(181226)
    samples=sorted(sum(rng.choices(deltas,k=len(deltas))) for _ in range(10000))
    denom=len(passes["candidate"])
    return dict(net=sum(deltas),interval_hits=[samples[249],samples[974]],n=denom,lessons=len(deltas),
                exact_two_sided=sum(abs(x)>=abs(sum(deltas)) for x in dist)/len(dist),
                by_lesson=units,
                wins=sum(v and not passes[arm][k] for k,v in passes["candidate"].items()),
                losses=sum(not v and passes[arm][k] for k,v in passes["candidate"].items()))


def score(mode,readers):
    if len(set(readers))<2:
        raise ValueError("At least two independent readers")
    votes,controls=zip(*(assess_reader(mode,r) for r in readers))
    output={}
    complete={}
    for a,k,ch,item in items(mode):
        grades=[v.get((a,k),{"grade":"missing","why":"No answer to grade."}) for v in votes]
        assert all((g["grade"]=="missing")==(not item) for g in grades)
        output.setdefault(a,{})[k]=grades
        complete.setdefault(a,{})[k]=all(g["grade"]=="pass" for g in grades)
    if not all(len(keys)==36 and keys.keys()==complete["original"].keys() for keys in complete.values()):
        raise ValueError("Expected exactly 36 paired items per arm")
    measures={}
    for arm,records in output.items():
        m=measures[arm]={}
        for subset in ("all","quiz","explain","gp","mock","threeblue"):
            data={k:[g["grade"] for g in r] for k,r in records.items()
                  if subset=="all" or k.startswith(subset+".") or k.endswith("."+subset)}
            present=[s for s in data.values() if "missing" not in s]
            m[subset]=dict(n=len(data),missing=len(data)-len(present),
                useful=sum(complete[arm][k] for k in data),
                disagreement=sum(len(set(x=="pass" for x in v))>1 for v in present),
                any_wrong=sum("wrong" in v for v in present),
                by_reader=[dict(Counter(v[i] for v in present)) for i in range(len(readers))])
            if len(readers)==2 and present:
                p,q=(mean(v[i]=="pass" for v in present) for i in range(2))
                expected=p*q+(1-p)*(1-q)
                obs=1-m[subset]["disagreement"]/len(present)
                m[subset]["kappa"]=(obs-expected)/(1-expected) if expected<1 else None
    return dict(mode=mode,counts=measures,controls=dict(zip(readers,controls)),
                paired={a:paired(complete,a) for a in complete if a!="candidate"},
                votes=output)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=("panel","seen"))
    p.add_argument("--readers",nargs="+",default=["r1","r2"])
    p.add_argument("--score",action="store_true")
    args=p.parse_args()
    REVIEWS.mkdir(parents=True,exist_ok=True)
    if not args.score:
        for name in args.readers:
            print(pack(args.mode,name))
    else:
        summary=score(args.mode,args.readers)
        path=REVIEWS/(args.mode+"-"+"-".join(args.readers)+".json")
        if path.exists():
            if load(path)!=summary:
                raise ValueError("Recount changed")
        else:
            save(path,summary)
        for arm,m in summary["counts"].items():
            print(arm,m["all"])
        print(summary["paired"],summary["controls"])
