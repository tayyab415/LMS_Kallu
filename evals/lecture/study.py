"""Measure full-catalog search and apply the identical decision to pause-limited evidence."""
from __future__ import annotations
from dataclasses import asdict

import numpy as np

from learning import retrieval
from . import board, controls, methods, metrics, queries, prepare, vision


def index(*,check,extension=True):
    windows=prepare.recordings()
    timing={}
    matrices={}
    for name in ("gemma","e5"):
        matrices[name],timing[name]=prepare.text_data(windows,name,check=check)
    matrices["frame"],preview=vision.assemble(windows,check=check)
    timing["frame"]=preview["seconds"]
    board_meta={}
    if extension:
        # Reuse the same primary caption vector in a window with no legible board.
        other,board_meta=board.vectors(windows,matrices["gemma"],check=True)
        matrices.update(other)
        for k in list(board_meta):
            if k.endswith("_seconds"):
                timing[k.removesuffix("_seconds")]=board_meta.pop(k)
    refs,note_vectors,timing["reviewed"]=queries.notes(check)
    manifest=dict(timeline=prepare.signature([asdict(s) for s in windows]),
                  matrix_sha256={k:prepare.digest(v.tobytes()) for k,v in matrices.items()},
                  passages=len(windows),frame_inputs=preview["frame_id_hash"],
                  visual_windows=sum(preview["windows"].values()),frames=preview["unique"],
                  lessons_with_images=sum(n>0 for n in preview["windows"].values()),
                  board=board_meta,reviewed=prepare.signature([asdict(s) for s in refs]),
                  reviewed_sha256=prepare.digest(note_vectors.tobytes()))
    return (retrieval.Collection(windows,matrices),retrieval.Collection(refs,{"gemma":note_vectors}),
            manifest,timing)


def queries_for(rows,check):
    data={}
    for name in ("gemma","e5"):
        data[name],_=queries.query_data(rows,name,check)
    return data


def run(view,ref,q,rows,split,*,config=None):
    if (split=="dev")!=(config is None):
        raise ValueError("Fit only on development and score test with the frozen models")
    target=queries.targets(split)
    scores=methods.cosines(view,q)
    output={}
    output["bm25"]=methods.compare(view,rows,methods.lexical(view,rows),target,minimum=1e-12)
    reference=ref.cosine("gemma",q["gemma"])
    output["reviewed"]=methods.compare(ref,rows,reference,target)
    for mode,weights,expand in methods.configs():
        result=view.blend(scores,weights,expand=expand)
        if mode=="frame":
            result[:,~view.has_frame]=-10
        output[mode]=methods.compare(view,rows,result,target,expand=expand,minimum=-9 if mode=="frame" else -np.inf)
    if "board" in view.collection.tables:
        for method,values in methods.extra(view,q["gemma"]).items():
            output[method]=methods.compare(view,rows,values,target)
    if config is None:
        model,score=methods.train(view,scores,rows)
    else:
        model=config["model"]
        score=methods.learned(model["full"],methods.features(view,scores))
    output["logistic"]=methods.compare(view,rows,score,target,expand=True)
    thresholds=({k:metrics.tune(v) for k,v in output.items()} if config is None
                else config["thresholds"])
    summary={k:metrics.summary(v,thresholds[k]) for k,v in output.items()}
    selected=methods.choose(summary) if config is None else config["selected"]
    alternate=None
    if "board" in view.collection.tables:
        alternate=methods.choose(summary,extension=True) if config is None else config["alternative"]
    return output,summary,dict(thresholds=thresholds,model=model,selected=selected,alternative=alternate)


def single(view,q,variant,model,minimum=-np.inf):
    """Only load a query encoder when the selected method actually needs it."""
    if not view.items:
        return []
    if variant=="logistic":
        scores=methods.learned(model,methods.features(view,methods.cosines(view,q)))
        return view.rank(scores[0],expand=True,minimum=minimum)
    if variant in methods.ALTERNATIVES:
        return view.rank(methods.extra(view,q["gemma"])[variant][0],minimum=minimum)
    _,weights,expand=next(row for row in methods.configs() if row[0]==variant)
    parts={}
    for name in weights:
        source="e5" if name=="e5" else "gemma"
        table="gemma" if name=="short" else name
        parts[name]=view.cosine(table,q[source],256 if name=="short" else None)
    scores=view.blend(parts,weights,expand=expand)
    if variant=="frame":
        scores[:,~view.has_frame]=-10
        minimum=max(-9,minimum)
    return view.rank(scores[0],expand=expand,minimum=minimum)


def audit(collection,records,rows,q,split,config):
    target=queries.targets(split)
    report={}
    restricted={}
    # Audit the learned and expanded methods even if the primary choice is simpler.
    for method in dict.fromkeys(["gemma",config["selected"],"logistic","gemma-context",config["alternative"]]):
        if not method:
            continue
        paused,whole=[],[]
        n=cuts=expanded=0
        threshold=config["thresholds"][method]
        full=collection.select()
        for i,row in enumerate(rows):
            phrase={k:v[i] for k,v in q.items()}
            model=methods.fitted(config["model"],row,split)
            def search(view,minimum=-np.inf):
                return single(view,phrase,method,model,minimum)
            actual=metrics.entry(row,search(full),target)
            stored=records[method][i]
            assert [h[:4] for h in actual["top"]]==[h[:4] for h in stored["top"]],row["id"]
            for h,j in zip(actual["top"],stored["top"],strict=True):
                assert abs(h[4]-j[4])<.0001
            visible=metrics.entry(row,search(full,threshold),target)
            expected=[h[:4] for h in stored["top"] if h[-1]>=threshold]
            assert [h[:4] for h in visible["top"]]==expected,(row["id"],method)
            n+=1
            if row["kind"]=="unknown":
                continue
            key=row["lesson"],row["topic"]
            whole.append(metrics.entry(row,search(collection.select(key[0])),target))
            cutoff=target[key]["end"]
            matches=search(collection.select(key[0],cutoff))
            assert all(hit.passage.lesson==key[0] and hit.end<=cutoff for hit in matches)
            paused.append(metrics.entry(row,matches,target))
            # Just before both the centre window and the expanded context become eligible.
            for hit in matches[:1]:
                for end in sorted({hit.passage.end,hit.end}):
                    before=float(np.nextafter(end,-np.inf))
                    earlier=collection.select(key[0],before)
                    if end==hit.passage.end:
                        assert hit.passage not in earlier.items
                        cuts+=1
                    else:
                        expanded+=1
                    assert all(h.end<=before and h.passage.lesson==key[0] for h in search(earlier))
        report[method]=dict(paused=metrics.summary(paused,threshold),
                            own_video=metrics.summary(whole,threshold),
                            preceding_cutoffs=cuts,expanded_cutoffs=expanded,replayed=n)
        restricted[method]=dict(paused=paused,own_video=whole)
    return report,restricted


def evaluate(split,*,check=False,config=None,extension=True):
    rows=queries.read(split)
    duplicates=[]
    if split=="test":
        prior={queries.phrase_key(r["q"]) for r in queries.read("dev")}
        duplicates=[r["id"] for r in rows if queries.phrase_key(r["q"]) in prior]
    collection,refs,manifest,timing=index(check=check,extension=extension)
    queries_in=queries_for(rows,check)
    output,summary,choice=run(collection.select(),refs.select(),queries_in,rows,split,config=config)
    comparison={k:metrics.paired(output["gemma"],v,choice["thresholds"]["gemma"],
                                 choice["thresholds"][k]) for k,v in output.items()}
    audits,restricted=audit(collection,output,rows,queries_in,split,choice)
    control_summary,control_rows=controls.check(collection,rows,queries_in["gemma"],split,
                                                choice["thresholds"]["gemma"])
    assert control_summary["actual-0"]==audits["gemma"]["paused"]
    return dict(split=split,query_file=prepare.digest((queries.PROBES/(split+".json")).read_bytes()),
                query_embeddings={k:prepare.digest(v.tobytes()) for k,v in queries_in.items()},
                index=manifest,repeat_queries=duplicates,methods=summary,versus_gemma=comparison,
                selection=choice,audits=audits,controls=control_summary),dict(
                    library=output,restricted=restricted,controls=control_rows),timing
