"""Mask edited and original activities together. No provider, grades or future chapters as input."""
import argparse
from pathlib import Path
from random import Random

from learning import tutor
from evals.transfer import judge as historical
from evals.transfer.run import ROOT, digest, load, save, utc
from evals.workshop import judge

HERE = Path(__file__).resolve().parent
FOLDERS = ("mock","gp","threeblue")
LOCK = HERE/"lock.json"
CALIBRATION = historical.HERE/"controls/calibration.json"
ORIGINAL = HERE.parent/"evidence/results/tutor/teachers-final/rows.jsonl"


def fingerprint():
    paths = [HERE/(k+".json") for k in (*FOLDERS,"patches")]
    paths += [HERE/"PROTOCOL.md", Path(__file__), Path(judge.__file__), ORIGINAL,
              CALIBRATION, historical.HERE/"RUBRIC.md", Path(tutor.__file__)]
    return {str(p.relative_to(ROOT)):digest(p) for p in paths}


def activities():
    drafts = {k:r for group in FOLDERS for k,r in load(HERE/(group+".json")).items()}
    patches = load(HERE/"patches.json")
    assert set(patches)<=set(drafts)
    assert len(drafts)==36
    original = [(a,k,ch,r) for a,k,ch,r in historical.items("seen") if a=="original"]
    assert len(original)==36 and {k for a,k,ch,r in original}==drafts.keys()
    # Remove positional hints from the edited drafts, including runs of the first choice.
    order = [0,1,2]*6
    Random(181230).shuffle(order)
    final = []
    for a,k,ch,r in original:
        v = drafts[k] | patches.get(k,{})
        kind = k.split(".")[-1]
        assert type(v["topic"]) is int and v["topic"]==int(k.split(".")[2])
        if kind=="quiz":
            c=v["choices"][:]
            pos,prev=order.pop(),v["answer"]
            c[pos],c[prev]=c[prev],c[pos]
            v=dict(v,choices=c,answer=pos)
            texts=[v["question"],v["explanation"],*c]
            limits=[32,36,16,16,16]
        else:
            texts=v["steps"]
            limits=[15]*3
        assert all(len(t.split())<=n for t,n in zip(texts,limits)), (k,[len(t.split()) for t in texts])
        assert tutor.valid(dict(supported=True,**{s:x for s,x in v.items() if s!="topic"}),kind,ch), k
        final.append(("edited",k,ch,v))
    assert not order
    return original+final


def study():
    return judge.Study("repair",activities(),{"original","edited"},"edited",
                       ROOT/".local/clinic/blind",HERE/"reviews",CALIBRATION)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--readers",nargs="+",default=["r1","r2"])
    p.add_argument("--score",action="store_true")
    p.add_argument("--freeze",action="store_true")
    args=p.parse_args()
    if not __debug__:
        p.error("Requires assertions")
    s=study()
    if args.freeze:
        save(LOCK,dict(utc=utc(),files=fingerprint()))
    if load(LOCK)["files"]!=fingerprint():
        raise ValueError("Changed activity or scoring method")
    judge.run(s,args.readers,args.score)
