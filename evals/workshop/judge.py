"""Prepare masked packets and recompute agreement and paired outcomes after independent grading."""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from hashlib import sha256
import itertools
import random
from statistics import mean

from .run import HERE, ROOT, RUNS, load, rows, save, dumps, digest

PACKETS=ROOT/".local/workshop/blind"
REVIEWS=HERE/"reviews"


def items(mode):
    if mode=="seen":
        for row in rows(HERE.parent/"evidence/results/tutor/teachers-final/rows.jsonl"):
            if not row["id"].endswith(".early"):
                yield "original",row["id"],row["input"]["chapter"],row["output"]
    for row in rows(RUNS/(mode+"-final")/"rows.jsonl"):
        if row["expected"]=="answer":
            yield row["arm"],row["id"],row["section"],row["output"]


@dataclass(frozen=True)
class Study:
    mode: str
    entries: list
    arms: set
    challenger: str
    packets: Path = PACKETS
    reviews: Path = REVIEWS
    calibration: Path = HERE/"controls/calibration.json"

    def controls(self):
        return {c["id"]:c for c in load(self.calibration)}


def study(mode):
    arms={"author","original"} if mode=="seen" else {"author","original","screened","reasoning"}
    return Study(mode,list(items(mode)),arms,"author")


def build(study,reader):
    rng=random.Random("Orbit/author-181226/"+study.mode+"/"+reader)
    refs=list(study.entries)
    controls=study.controls()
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


def pack(study,reader):
    packet,_=build(study,reader)
    study.packets.mkdir(parents=True,exist_ok=True)
    path=study.packets/f"{study.mode}-{reader}.jsonl"
    content="".join(dumps({"id":k,**row})+"\n" for k,row in packet.items())
    if path.exists():
        if path.read_text()!=content:
            raise ValueError("Existing packet changed")
    else:
        path.write_text(content)
    return path


def assess_reader(study,reader):
    deck,key=build(study,reader)
    path=study.reviews/f"{study.mode}-{reader}.json"
    import json
    def unique(pairs):
        if len(dict(pairs))!=len(pairs):
            raise ValueError("Duplicate key in the independent review")
        return dict(pairs)
    result=json.loads(path.read_text(),object_pairs_hook=unique)
    if set(deck)!=set(result):
        raise ValueError("Missing or extra votes",reader, sorted(set(deck)^set(result)))
    votes={}
    counts=Counter()
    controls=study.controls()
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
                      packet=digest(pack(study,reader)),grades=digest(path))


def paired(passes,arm,challenger="author"):
    """One random sign per lecture, never one per answer."""
    if not passes[challenger] or passes[challenger].keys()!=passes[arm].keys():
        raise ValueError("Paired activity IDs differ or are empty")
    units={}
    for key in passes[challenger]:
        unit=".".join(key.split(".")[:2])
        units[unit]=units.get(unit,0)+int(passes[challenger][key])-int(passes[arm][key])
    deltas=list(units.values())
    dist=[sum(d*s for d,s in zip(deltas,sign)) for sign in itertools.product([-1,1],repeat=len(deltas))]
    rng=random.Random(181226)
    samples=sorted(sum(rng.choices(deltas,k=len(deltas))) for _ in range(10000))
    denom=len(passes[challenger])
    return dict(net=sum(deltas),interval_hits=[samples[249],samples[9749]],n=denom,lessons=len(deltas),
                exact_two_sided=sum(abs(x)>=abs(sum(deltas)) for x in dist)/len(dist),
                by_lesson=units,
                wins=sum(v and not passes[arm][k] for k,v in passes[challenger].items()),
                losses=sum(not v and passes[arm][k] for k,v in passes[challenger].items()))


def score(study,readers):
    if len(set(readers))<2 or len(set(readers))!=len(readers):
        raise ValueError("At least two independent readers")
    votes,controls=zip(*(assess_reader(study,r) for r in readers))
    output={}
    complete={}
    for a,k,ch,item in study.entries:
        if k in output.get(a,{}):
            raise ValueError("Repeated opportunity")
        grades=[v.get((a,k),{"grade":"missing","why":"No answer to grade."}) for v in votes]
        assert all((g["grade"]=="missing")==(not item) for g in grades)
        output.setdefault(a,{})[k]=grades
        complete.setdefault(a,{})[k]=all(g["grade"]=="pass" for g in grades)
    if set(complete)!=study.arms:
        raise ValueError("Missing study arm")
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
    return dict(mode=study.mode,counts=measures,controls=dict(zip(readers,controls)),
                paired={a:paired(complete,a,study.challenger) for a in complete if a!=study.challenger},
                votes=output)


def run(study, readers, count):
    study.reviews.mkdir(parents=True,exist_ok=True)
    if any(not name.isalnum() for name in readers):
        raise ValueError("Use simple reader names")
    if not count:
        for name in readers:
            print(pack(study,name))
        return
    summary=score(study,readers)
    path=study.reviews/(study.mode+"-"+"-".join(readers)+".json")
    if path.exists():
        if load(path)!=summary:
            raise ValueError("Recount changed")
    else:
        save(path,summary)
    for arm,m in summary["counts"].items():
        print(arm,m["all"])
    for arm,out in summary["paired"].items():
        print(study.challenger,"vs",arm,out["net"],out["interval_hits"],out["exact_two_sided"])
    for r,out in summary["controls"].items():
        print(r,out["binary_correct"],out["severe_detected"],out["qualified"])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=("panel","seen"))
    p.add_argument("--readers",nargs="+",default=["r1","r2"])
    p.add_argument("--score",action="store_true")
    args=p.parse_args()
    run(study(args.mode),args.readers,args.score)
