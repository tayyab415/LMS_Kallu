"""Offline audit. Match request journals to model returns and reapply the frozen live policies."""
from __future__ import annotations

from collections import Counter,defaultdict
from hashlib import sha256

from learning import provider
from . import run, recount


def require(ok, message):
    if not ok:
        raise ValueError(message)


class Tape:
    """Return the exact recorded result. There is no network fallback."""
    def __init__(self, calls):
        self.calls=list(calls)

    def request(self,*args,**kwargs):
        require(self.calls, "Unexpected request")
        call=self.calls.pop(0)
        if "error" in call:
            raise provider.ModelError(call["error"])
        if "output" not in call:
            # A start without a result must stay missing. Do not recover a grade.
            raise provider.ModelError("interrupted")
        require(call["model"].startswith(provider.MODEL), "Different model")
        require(0<=call["output_tokens"]<=call["tokens"] and call["input_tokens"]>0, "Invalid usage")
        return call["output"],{k:call[k] for k in ("input_tokens","output_tokens","model","elapsed_ms")}


class Capture:
    def __init__(self):
        self.requests=[]

    def failed(self, message):
        pass

    def log(self,name,meta):
        require(name=="requests","Unexpected ledger")
        self.requests.append({k:v for k,v in meta.items() if k!="utc"})


def check_call(row, case, expected):
    tape=Tape(row["calls"])
    cap=Capture()
    actual=run.assess(case,row["arm"],tape,cap)
    require(not tape.calls, "Unused responses")
    require(cap.requests==[{k:v for k,v in c.items() if k!="utc"} for c in expected],"Request changed")
    actual["elapsed_ms"]=row["elapsed_ms"]
    if row["status"]=="interrupted":
        require(actual["status"]=="transport" and actual["early_checked"],"Interrupt not reproducible")
        require(row["calls"]==expected and actual["calls"][-1]["error"]=="interrupted","Bad interruption")
        actual.update(status="interrupted",early_checked=False,calls=expected)
    require(actual==row,"Replay differs at "+row["arm"]+"/"+row["id"])


def verify_dir(folder):
    m=run.load(folder/"manifest.json")
    sealed=m["budget"] in ("panel","seen")
    info=run.fingerprint(sealed)
    cases=run.cases(m["split"])
    info["case_list"]=sha256(run.dumps(cases).encode()).hexdigest()
    fields=m["files"]
    require(info["case_list"]==fields["case_list"],"Changed case list")
    if not sealed:
        require(run.digest(folder/"coach.py.txt")==fields["learning/coach.py"],"Changed pilot snapshot")
    current=all(info.get(k)==v for k,v in fields.items())
    if sealed:
        require(current,"Frozen source differs")
    inputs={arm+"/"+c["id"]:c for c in cases for arm in m["arms"]}
    starts=defaultdict(list)
    for item in run.rows(folder/"requests.jsonl"):
        key=item["key"]
        require(key in inputs,"Unknown request")
        require(item["call"]==len(starts[key])+1 <=(1 if key.startswith("original/") else 2),
                "Duplicated or skipped request")
        starts[key].append(item)
    output=list(run.rows(folder/"rows.jsonl"))
    require(len(inputs)==len(output) and run.summary(output)==run.load(folder/"summary.json"),
            "Case count or score differs")
    for r in output:
        key=r["arm"]+"/"+r["id"]
        need=starts[key]
        require(len(need)==len(r["calls"]),"Request count changed")
        for call,expected in zip(r["calls"],need):
            require(all(call[k]==expected[k] for k in ("payload","name","instruction","tokens")),
                    "Receipt differs from original start")
        c=inputs.pop(key)
        if current:
            check_call(r,c,need)
    require(not inputs,"Missing case")
    return m["budget"],sum(map(len,starts.values())),len(output) if current else 0


def verify():
    frozen=run.load(run.HERE/"freeze.json")
    require(frozen["files"]==run.fingerprint(True),"Freeze mismatch")
    totals=Counter()
    replays=0
    for path in sorted(run.RUNS.glob("*/manifest.json")):
        label,n,k=verify_dir(path.parent)
        totals[label]+=n
        replays+=k
    for label,n in totals.items():
        require(n<=run.LIMITS[label],"Budget exceeded")
    print("Starts",dict(totals),"replayed live-policy cases",replays)
    print("Earlier pilots have separate source snapshots. Only their journals and totals were checked.")
    run.audit_old()
    recount.main()


if __name__=="__main__":
    verify()
