"""Text-only development sanity checks before costing the images. Cannot access final queries."""
import json
import argparse
from dataclasses import asdict
from learning import retrieval
from . import prepare, queries, methods, metrics, study


def benchmark():
    rows=queries.read("dev")
    text=study.queries_for(rows,True)
    windows=prepare.recordings()
    search=retrieval.Collection(windows,{k:prepare.text_data(windows,k,True)[0] for k in text}).select()
    ref,note_vectors,_=queries.notes(True)
    editor=retrieval.Collection(ref,{"gemma":note_vectors}).select()
    target=queries.targets("dev")
    candidates={"reviewed":methods.compare(editor,rows,editor.cosine("gemma",text["gemma"]),target)}
    candidates["bm25"]=methods.compare(search,rows,methods.lexical(search,rows),target,minimum=1e-12)
    scores={k:search.cosine(k,v) for k,v in text.items()}
    scores["short"]=search.cosine("gemma",text["gemma"],256)
    for name,w,expand in methods.configs():
        if "frame" in w:
            continue
        candidates[name]=methods.compare(search,rows,search.blend(scores,w,expand=expand),target,expand=expand)
    # Recount the original snapshot with its original fields.
    def original(d):
        if isinstance(d,dict):
            return {k:original(v) for k,v in d.items() if k not in ("raw_by_teacher","covers")}
        return d
    return {name:original(metrics.summary(replies,metrics.tune(replies)))
            for name,replies in candidates.items()}


if __name__=="__main__":
    results=benchmark()
    out=prepare.HERE/"text-pilot.json"
    if out.exists():
        assert results==json.loads(out.read_bytes())
    else:
        with out.open("x") as f:
            json.dump(results,f,indent=2,ensure_ascii=False)
            f.write("\n")
    print("method raw@3 visible@3 false+ dev-only")
    for k,r in results.items():
        v=r["visible"]
        print(k,r["raw"]["hit"],v["hit"],v["suggested"])
