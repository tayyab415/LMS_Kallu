"""Blind copy review for the optional worked examples. No network and no app imports of this file."""
from collections import Counter
from pathlib import Path
import argparse

from learning import tutor, clips
from learning.learner import LESSONS, ROOT
from learning.materials import BANK
from evals.workshop import judge
from evals.workshop.run import digest, dumps, load, rows, save, RUNS

HERE=Path(__file__).resolve().parent
FILES=("sky-maps","optics-camera","weather-data")
DRAFTS=RUNS/"course-final/rows.jsonl"


def validate(edited):
    assert edited.keys()=={k for k in BANK if k.endswith(".explain")}
    for k,item in edited.items():
        lid,t,_=k.split(".")
        ch=LESSONS[lid]["chapters"][int(t)]
        assert type(item["topic"]) is int and item["topic"]==int(t),k
        obj={s:v for s,v in item.items() if s!="topic"}
        assert tutor.valid(dict(obj,supported=True),"explain",ch),k
        assert item["steps"]!=BANK[k]["steps"],k
        for i,s in enumerate(item["steps"]):
            assert len(s.split())<=15 and len(s)<=100 and not any(c in s for c in ":;—"),(k,s)
            assert len(clips.card(i,s))==448*648*3,k


def revisions():
    edited={}
    for file in FILES:
        part=load(HERE/(file+".json"))
        assert len(part)==18 and not (set(edited)&set(part))
        edited.update(part)
    return edited


def masked():
    drafts={row["id"]:row["output"] for row in rows(DRAFTS) if row["id"].endswith(".explain")}
    # An editor refined two captions after both independent packets went out.
    # Reproduce exactly what both readers received, including those two earlier versions.
    updated=revisions() | load(HERE/"as-read.json")
    validate(updated)
    assert drafts.keys()==updated.keys()
    deck=[]
    ids={}
    for k,item in updated.items():
        lid,t,_=k.split(".")
        ch=LESSONS[lid]["chapters"][int(t)]
        deck.append(("edited",k,ch,item))
        ids["edited",k]=("edited",k)
        if drafts[k] and drafts[k]!=item:
            deck.append(("draft",k,ch,drafts[k]))
        ids["draft",k]=("edited",k) if drafts[k]==item else ("draft",k) if drafts[k] else None
    return judge.Study("course",deck,{"draft","edited"},"edited",packets=ROOT/".local/examples",
            reviews=HERE/"reviews",calibration=HERE.parent/"workshop/controls/calibration.json"),ids


def score(study,ids,readers):
    assert len(set(readers))==len(readers)>=2
    votes,controls=zip(*(judge.assess_reader(study,r) for r in readers))
    results={arm:{} for arm in study.arms}
    totals={}
    for (a,k),ref in ids.items():
        results[a][k]=[v[ref] if ref else dict(grade="missing",why="No draft.") for v in votes]
    for a,out in results.items():
        totals[a]=dict(n=len(out),both_pass=sum(all(g["grade"]=="pass" for g in vals) for vals in out.values()),
                       no_result=sum(v[0]["grade"]=="missing" for v in out.values()),
                       wrong=sum(any(g["grade"]=="wrong" for g in vals) for vals in out.values()),
                       disagreement=sum(len({g["grade"]=="pass" for g in vals})>1 for vals in out.values()),
                       by_reader=[dict(Counter(vals[i]["grade"] for vals in out.values())) for i in range(len(votes))])
    return dict(totals=totals,controls=dict(zip(readers,controls)),grades=results)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--score",action="store_true")
    p.add_argument("--readers",nargs="+",default=["r1","r2"])
    args=p.parse_args()
    s,ids=masked()
    s.reviews.mkdir(exist_ok=True)
    for reader in args.readers:
        assert reader.isalnum()
        print(judge.pack(s,reader))
    if args.score:
        x=score(s,ids,args.readers)
        path=s.reviews/("course-"+"-".join(args.readers)+".json")
        if not path.exists():
            save(path,x)
        assert load(path)==x
        print(x["totals"])
        print({k:(v["binary_correct"],v["severe_detected"],v["qualified"]) for k,v in x["controls"].items()})
