"""Private, small retrieval ablation. No product imports of these queries or scores."""
from pathlib import Path
import argparse,json
import numpy as np
from scripts.semantic import ROOT, Encoder, unit

# Target the lesson containing the answer. Avoid copying lesson titles.
DEV = [
    ("I want to choose a hillside path that is easy on my knees.", "contours"),
    ("What would the lit side look like a few evenings later?", "phases"),
    ("How can I avoid smearing the image of a fast bird?", "shutter"),
    ("A plot falls briefly but still finishes higher. What's going on?", "trend"),
    ("A piece of glass fans a beam into a rainbow.", "prism"),
    ("Which side of a ridge gets the least precipitation?", "rain"),
    ("The picture shows two paths and a marked ruler at the bottom.", "scale"),
    ("There are rings packed tightly on just one side of the hill.", "contours"),
    ("One big bright orb, a blue planet, then a tiny object passing through a dark cone.", "eclipse"),
    ("A triangle with coloured rays spreading out of it.", "prism"),
    ("A bright opening with shutter blades around the edge.", "aperture"),
    ("Two vertical rectangles grow up from a cropped line.", "baseline"),
]
TEST = [
    ("The heavens seem to wheel around me. What makes the trails curve?", "rotation"),
    ("What should I expect after turning the sheet so the east edge faces me?", "bearing"),
    ("Where should I leave empty space when composing a moving subject?", "framing"),
    ("I only see the moisture once the air cools enough. Why?", "clouds"),
    ("How can the smaller club be more successful despite fewer finishers?", "rates"),
    ("How do display pixels produce white when the lamps are different hues?", "mixing"),
    ("A thin pennant waving from a pole with compass letters around it.", "winds"),
    ("Two sloping rays meet at a horizontal line and straddle a dotted guide.", "mirror"),
    ("A series of bright curves centred on one fixed point in a dark sky.", "rotation"),
    ("Three circular patches overlap with a brilliant white middle.", "mixing"),
    ("An orange disk in a photo frame with an arrow pointing ahead.", "framing"),
    ("Small bright dots gather into a pale cloud on blue.", "clouds"),
]


def main():
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    p.add_argument("--selected",type=float,help="Test the chosen weight once on the other lesson topics")
    args=p.parse_args()
    if args.out.exists():p.error("Choose a new run file")
    testing=args.selected is not None
    queries=TEST if testing else DEV
    vectors=np.load(ROOT/".local/lessons.npz")
    labels=[key for key,v in vectors.items() if v.ndim==2]
    assert len(labels)==18
    enc=Encoder()
    rows=[]
    for i,(question,gold) in enumerate(queries):
        q=unit(enc.similar(question)[:256])
        row={"query":question,"expected":gold,"kind":"concept" if i<6 else "diagram","ranks":{}}
        for w in ([0.,args.selected,1.] if testing else [0.,.15,.30,.5,1.]):
            def score(key):
                tx,pic=vectors[key]
                return float(q@unit(((1-w)*tx+w*pic)[:256]))
            order=sorted(labels,key=score,reverse=True)
            row["ranks"][str(w)]={"rank":order.index(gold)+1,"first":order[0]}
        rows.append(row)
    metrics={}
    for weight in rows[0]["ranks"]:
        ranks=[r["ranks"][weight]["rank"] for r in rows]
        metrics[weight]={"top1":ranks.count(1),"top3":sum(x<=3 for x in ranks),
                         "mrr":float(np.mean([1/x for x in ranks])),
                         "diagram_top1":ranks[6:].count(1)}
    # Development selection: maximize top1 then reciprocal rank. Prefer less
    # vision on ties. If w=0 wins, keep the visual index as an experiment.
    chosen=max(metrics,key=lambda w:(metrics[w]["top1"],metrics[w]["mrr"],-float(w)))
    args.out.write_text(json.dumps(dict(n=len(rows),subset="test" if testing else "dev",
        metrics=metrics,weight=args.selected if testing else float(chosen),rows=rows),indent=2)+"\n")
    print(metrics,flush=True)
if __name__=="__main__":main()
