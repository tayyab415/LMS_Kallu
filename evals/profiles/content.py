"""Blind solves for the final local bank and unprompted matching of individual notes."""
import argparse
from hashlib import sha256
from random import Random
from pathlib import Path

from learning.materials import BANK,RECHECKS,LATER,FEEDBACK
from learning.learner import ROOT,LESSONS
from learning import tutor
from evals.transfer.run import load, save, dumps

OUT=ROOT/".local/transfer"
HERE=Path(__file__).resolve().parent


def records(*, current=False, revision=False):
    if current:
        first, second, notes_bank, delayed = BANK, RECHECKS, FEEDBACK, LATER
    else:
        snapshot=HERE/"assessed"
        updates=load(snapshot/"clarifications.json")
        first,second=[load(ROOT/"content"/(k+".json")) for k in ("study","recheck")]
        for name,bank in zip(("study","recheck"),(first,second)):
            for key,patch in updates[name].items():
                bank[key].update(patch)
        notes_bank,delayed=[load(snapshot/(k+".json")) for k in ("feedback","later")]
        if revision:
            patch=load(HERE/"followup"/"patch.json")
            notes_bank.update(patch["feedback"])
            delayed.update(patch["later"])
    rng=Random(18912)
    qs,notes={},{}
    assert set(delayed)==set(second)==set(notes_bank)
    for key,item in sorted(delayed.items()):
        lid,t,_=key.split(".")
        ch=LESSONS[lid]["chapters"][int(t)]
        prompts=(first[key],second[key],item)
        assert len({q["question"] for q in prompts})==3
        for q in prompts:
            assert q["topic"]==int(t)
            assert tutor.valid({k:v for k,v in q.items() if k!="topic"}|{"supported":True},"quiz",ch)
            assert len(q["question"].split())<=32 and max(len(c.split()) for c in q["choices"])<=16
            assert len(q["explanation"].split())<=36
        evidence={"text":ch["text"],"visual":ch["visual"]}
        idx=rng.randbytes(5).hex()
        qs[idx]=(dict(id=idx,source=evidence,question=item["question"],choices=item["choices"],
            earlier=[{"question":q["question"],"choices":q["choices"]} for q in prompts[:2]]),
            dict(key=key,answer=item["answer"]))
        for i,q in enumerate(prompts[:2]):
            feedback=notes_bank[key][i]
            assert feedback[q["answer"]] is None and len(set(feedback))==3
            errors=[j for j,n in enumerate(feedback) if n]
            assert len(errors)==2
            for j in errors:
                assert 8<=len(feedback[j].split())<=22
                choices=errors.copy()
                rng.shuffle(choices)
                nid=rng.randbytes(5).hex()
                notes[nid]=(dict(id=nid,source=evidence,question=q["question"],
                         errors=[q["choices"][c] for c in choices],note=feedback[j]),
                         dict(key=key,variant=i,choice=j,answer=choices.index(j)))
    # Each note goes to one reader. The other reader gets the other note on this question.
    pairs={}
    for uid,(row,target) in notes.items():
        pairs.setdefault((target["key"],target["variant"]),[]).append(uid)
    for order in pairs.values():
        rng.shuffle(order)
    return {"later":qs,"notes":notes,**{f"notes{i+1}":{arr[i]:notes[arr[i]] for arr in pairs.values()} for i in (0,1)}}


def materialise(kind):
    packet=records(revision=kind.startswith('revision-'))[kind.removeprefix('revision-')]
    rng=Random("Orbit/Course/1/"+kind)
    ids=list(packet)
    rng.shuffle(ids)
    text="".join(dumps(packet[i][0])+"\n" for i in ids)
    path=OUT/(kind+"-masked.jsonl")
    OUT.mkdir(parents=True,exist_ok=True)
    if path.exists():
        if path.read_text()!=text:
            raise ValueError("The earlier packet has already been written")
    else:
        path.write_text(text)
    return ids,packet,sha256(text.encode()).hexdigest()


def score(kind, judgments):
    ids,masked,digest=materialise(kind)
    results=load(judgments)
    assert set(results)==set(ids)
    flags={}
    failed=0
    for i,v in results.items():
        expect=masked[i][1]
        assert set(v)=={"answer","issue"} and type(v["answer"]) is int
        assert v["answer"] in ([-1,0,1,2] if kind.endswith("later") else [-1,0,1])
        assert type(v["issue"]) is str
        failed+=int(v["answer"]!=expect["answer"])
        if v["issue"] or v["answer"]!=expect["answer"]:
            flags[i]=expect|v|{"expected":expect["answer"]}
    return dict(n=len(ids),matches=len(ids)-failed,review=flags,packet=digest)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("kind",choices=("notes","notes1","notes2","later","revision-notes1","revision-notes2","revision-later"))
    p.add_argument("--votes",type=Path)
    args=p.parse_args()
    if args.votes:
        print(score(args.kind,args.votes))
    else:
        ids,_,h=materialise(args.kind)
        print(len(ids),h)
