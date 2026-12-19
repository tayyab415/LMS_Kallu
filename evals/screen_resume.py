"""Complete the unissued suffix of the interrupted December screen revision exactly once."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from .screen import cases, practice, provider, Logged, LESSONS, tutor, ROOT, recount


def resume(path):
    manifest=json.loads((path/"manifest.json").read_bytes())
    for p,digest in manifest["sha256"].items():
        assert sha256((ROOT/p).read_bytes()).hexdigest()==digest,p
    rows=list(map(json.loads,(path/"rows.jsonl").read_text().splitlines()))
    samples=list(cases())
    assert [r["id"] for r in rows]==[r[0] for r in samples[:8]]
    assert sum(len(r["calls"]) for r in rows)==7
    assert samples[8][0]=="keep.aperture.2.explain" and samples[9][0]=="reject.aperture.2.explain"
    with (path/"continuation.json").open("x") as stream:
        json.dump({p:sha256((ROOT/p).read_bytes()).hexdigest()
                   for p in ("evals/screen_resume.py","evals/evidence/screen-interruption.md")}, stream,indent=2)
    engine=provider.Luna(provider.credential(opencode=True),limit=18)
    with (path/"rows.jsonl").open("a") as out:
        for i,(key,lid,topic,kind,original) in enumerate(samples[8:],8):
            lesson=LESSONS[lid]
            at=lesson["chapters"][topic]["end"]
            ch=tutor.source(lesson,at,topic)
            draft=original
            log=Logged(engine)
            accepted=None
            missing={8:"incomplete",9:"other worker outcome unavailable"}.get(i)
            if not missing:
                try:
                    if original is None:
                        draft,_=tutor.generate(lesson,at,topic,kind,practice._Creator(log,kind),retry=True)
                    if draft:
                        accepted=practice.screen(ch,kind,draft,log)
                except provider.ModelError as error:
                    missing=str(error)
            row=dict(id=key,item=draft,accepted=accepted,calls=log.calls)
            if missing:
                row.update(missing=missing)
            out.write(json.dumps(row,ensure_ascii=False)+"\n")
            out.flush()
            print(key, missing or bool(accepted),flush=True)
    recount(path)
    print("Both interrupted verdicts are unobserved. See the separate replay check.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path",type=Path)
    parser.add_argument("--live",required=True,action="store_true")
    resume(parser.parse_args().path)
