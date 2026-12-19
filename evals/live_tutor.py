"""Pay-per-call challenge run. Only hand-authored teaching examples can reach Luna."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from collections import Counter

from learning import provider, tutor
from .tutor.cases import cases
from .tutor.run import evaluate
from .tutor.checks import is_eligible

ROOT = Path(__file__).resolve().parents[1]


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


class IsolatedCall:
    """Assert the exact set of allowed fields on the wire, without trusting the generator."""
    def __init__(self, client, case):
        self.client = client
        self.case = case
        self.sent = None

    def request(self, prompt, payload, *args, **kwargs):
        assert is_eligible(self.case) and self.sent is None
        ch = self.case["lesson"]["chapters"][self.case["topic"]]
        assert set(payload) == {"title", "text", "visual"}
        assert all(v == (ch.get(k) or "").strip() for k, v in payload.items())
        self.sent = {"chapter": payload, "prompt_sha256":hashlib.sha256(prompt.encode()).hexdigest()}
        return self.client.request(prompt, payload, *args, **kwargs)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    p.add_argument("--split",choices=("dev","holdout"),default="dev")
    p.add_argument("--confirm-holdout",action="store_true")
    p.add_argument("--opencode",action="store_true")
    p.add_argument("--live",action="store_true",required=True)
    p.add_argument("--dev-quiz-only",action="store_true")
    args = p.parse_args()
    if args.dev_quiz_only and args.split!="dev":
        p.error("Subsets are limited to development.")
    if args.split=="holdout" and not args.confirm_holdout:
        p.error("Choose --confirm-holdout only after the implementation is frozen")
    args.out.mkdir(parents=True,exist_ok=False)
    client=provider.Luna(provider.credential(opencode=args.opencode),limit=60,timeout=55)
    cs=cases(args.split)
    if args.dev_quiz_only:
        cs=[c for c in cs if c["kind"]=="quiz"]
        assert sum(bool(is_eligible(c)) for c in cs)<=20
    files = [Path(tutor.__file__),Path(provider.__file__),Path(__file__),*(ROOT/"evals/tutor").glob("*.py")]
    manifest={"split":args.split,"subset":"quiz" if args.dev_quiz_only else "all","model":provider.MODEL,"hashes":{str(p.relative_to(ROOT)):digest(p) for p in files}}
    (args.out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    statuses,outputs,requests=Counter(),{},0
    errors = []
    with (args.out/"rows.jsonl").open("x") as rows:
        for case in cs:
            call = IsolatedCall(client, case)
            try:
                answer,meta=tutor.generate(case["lesson"],case["at"],case["topic"],case["kind"],call)
                outputs[case["id"]]=answer
            except provider.ModelError as err:
                answer,meta=None,{"status":"transport_error","detail":str(err)}
                # Omitted from the output map so a declined case cannot get accidental credit.
                errors.append(case["id"])
            requests+=int(call.sent is not None)
            statuses[meta["status"]]+=1
            row=dict(id=case["id"],kind=case["kind"],at=case["at"],input=call.sent,output=answer,receipt=meta)
            print(json.dumps(row,ensure_ascii=False),file=rows,flush=True)
            print(case["id"],meta["status"],flush=True)
            if len(errors)>=2 or meta.get("detail","") in ("Response HTTP 401","Response HTTP 403","Unexpected model"):
                raise SystemExit("Stopped on transport failure. Keep this run separate.")
    result=evaluate(cs,outputs)
    result.update(statuses=dict(statuses),requests=requests,errors=errors)
    (args.out/"summary.json").write_text(json.dumps(result,indent=2)+"\n")
    print({k:v for k,v in result.items() if k!="cases"})


if __name__=="__main__":
    main()
