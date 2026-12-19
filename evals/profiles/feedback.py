"""Can a reviewer map the two hints to the two errors without seeing their positions?"""
from __future__ import annotations
import argparse
from hashlib import sha256
import json
from pathlib import Path
from random import Random

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/".local/transfer"
HERE=Path(__file__).parent
RAW=ROOT/"evals/editorial"


def read(p):
    return json.loads(p.read_bytes())


def items(filename=None):
    if filename:
        bank=read(filename)
    else:
        bank=read(RAW/"feedback-a.json")|read(RAW/"feedback-b.json")
    first=read(ROOT/"content/study.json")
    second=read(ROOT/"content/recheck.json")
    lessons={l["id"]:l for c in read(ROOT/"content/catalog.json") for l in c["lessons"]}
    if set(bank)!=set(second):
        raise ValueError("Missing notes")
    for k,pair in bank.items():
        lesson,i,_=k.split(".")
        ch=lessons[lesson]["chapters"][int(i)]
        for version,q in enumerate((first[k],second[k])):
            notes=pair[version]
            if (len(notes)!=3 or notes[q["answer"]] is not None or len(set(notes))!=3 or
                any(not 6<=len(t.split())<=24 for t in notes if t is not None)):
                raise ValueError((k,version))
            yield k,version,ch,q,notes


def packet(filename=None):
    rng=Random(433102)
    result={}
    answer={}
    for k,v,ch,q,notes in items(filename):
        key=rng.randbytes(5).hex()
        order=[i for i,t in enumerate(notes) if t]
        rng.shuffle(order)
        selected=rng.choice(order)
        result[key]=dict(question=q["question"],errors=[q["choices"][i] for i in order],
                         note=notes[selected],other_note=notes[next(i for i in order if i!=selected)],
                         source=ch["text"]+" "+ch["visual"])
        answer[key]=dict(key=k,variant=v,which=order.index(selected))
    order=list(result)
    rng.shuffle(order)
    return {k:result[k] for k in order},answer


def audit(path,votes):
    content,key=packet(path)
    answers=read(votes)
    assert set(answers)==set(key)
    conflicts={}
    wrong=[]
    for id,case in answers.items():
        assert type(case["which"]) is int and case["which"] in (-1,0,1)
        if case["which"]!=key[id]["which"]:
            wrong.append(key[id])
        if case["issue"]:
            conflicts[id]=key[id]|{"issue":case["issue"]}
    return dict(n=len(key),distinct=sum(x["which"]!=-1 for x in answers.values()),mismatches=wrong,
                exact=len(key)-len(wrong),flags=conflicts,packet_sha256=sha256(
                    json.dumps(content,ensure_ascii=False).encode()).hexdigest())


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--bank",type=Path)
    p.add_argument("--out",type=Path,default=OUT/"feedback.jsonl")
    p.add_argument("--votes",type=Path)
    args=p.parse_args()
    if args.votes:
        print(json.dumps(audit(args.bank,args.votes),indent=2))
    else:
        with args.out.open("x") as f:
            for k,row in packet(args.bank)[0].items():
                print(json.dumps({"id":k,**row},ensure_ascii=False),file=f)
        print(len(packet(args.bank)[0]),"masked pairs")
