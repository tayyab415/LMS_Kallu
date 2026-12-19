"""Bounded, opt-in provider calls. No fallback bank, no learner or platform records."""
import argparse
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from evals.live_tutor import IsolatedCall, digest
from evals.teachers.corpus import ROOT,HERE,cases
from evals.tutor.checks import check
from learning import provider,tutor


def run(part,out,client):
    examples=list(cases(part))
    assert len(examples)==72
    files=[Path(__file__),HERE/"corpus.py",HERE/"PROTOCOL.md",HERE/"gp.json",HERE/"threeblue.json",
           ROOT/"content/catalog.json",Path(tutor.__file__),Path(provider.__file__),
           ROOT/"evals/live_tutor.py",ROOT/"evals/tutor/checks.py"]
    manifest=dict(split=part,utc=datetime.now(timezone.utc).isoformat(),model=provider.MODEL,
                  hashes={str(f.relative_to(ROOT)):digest(f) for f in files})
    out.mkdir(parents=True,exist_ok=False)
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    groups={name:Counter() for name in ("mock","gp","threeblue")}
    errors=0
    with (out/"rows.jsonl").open("x") as rows:
        for case in examples:
            key,kind=case["id"],case["kind"]
            stats=groups[case["group"]]
            wire=IsolatedCall(client,case)
            try:
                item,receipt=tutor.generate(case["lesson"],case["at"],case["topic"],kind,wire)
            except provider.ModelError as err:
                item,receipt=None,{"status":"transport_error","detail":str(err)}
                errors+=1
            codes=check(case,item)
            if case["expect"]=="decline":
                assert wire.sent is None and item is None and not codes
                stats["early_blocked"]+=1
            else:
                assert wire.sent
                stats["requests"]+=1
                stats["answered"]+=int(item is not None)
                stats["structural_pass"]+=int(not any(c.startswith("fail.") for c in codes))
                stats["clean_answer"]+=int(item is not None and not codes)
                stats[receipt["status"]]+=1
                print(key,receipt["status"],codes,flush=True)
            print(json.dumps(dict(id=key,at=case["at"],input=wire.sent,output=item,receipt=receipt,
                                  codes=codes),ensure_ascii=False),file=rows,flush=True)
            if errors>=2 or receipt.get("detail") in ("Response HTTP 401","Response HTTP 403","Unexpected model"):
                raise SystemExit("Stopped on provider failure. Retain partial results.")
    assert all(digest(f)==manifest["hashes"][str(f.relative_to(ROOT))] for f in files)
    (out/"summary.json").write_text(json.dumps(groups,indent=2)+"\n")
    print(groups)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    p.add_argument("--split",choices=["dev","final"],default="dev")
    p.add_argument("--confirm-final",action="store_true")
    p.add_argument("--opencode",action="store_true")
    p.add_argument("--live",action="store_true",required=True)
    a=p.parse_args()
    if a.split=="final" and not a.confirm_final:
        p.error("Freeze the implementation before the final half.")
    run(a.split,a.out,provider.Luna(provider.credential(opencode=a.opencode),limit=36,timeout=55))
