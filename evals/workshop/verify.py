"""Offline checks for the authoring experiment. Never execute archived source snapshots."""
from collections import Counter, defaultdict
from hashlib import sha256

from evals.transfer.verify import Tape, require
from learning import provider
from . import run


def strip_time(row):
    return {k:v for k,v in row.items() if k!="time"}


def replay(job, starts, receipts, done):
    key, arm, lesson, topic, kind, _ = job
    at, section = run.secure(job)
    recorded = defaultdict(list)
    tape = Tape(receipts)
    transport = run.Provider(section, key, lambda label, meta: recorded[label].append(meta), tape)
    error = ""
    try:
        output = run.run_method(arm, lesson, topic, kind, at, transport)
        run.verify_result(output, section, topic)
    except provider.ModelError as exc:
        error = str(exc)
        output = dict.fromkeys(("quiz", "explain") if kind=="pair" else (kind,))
    require(not tape.calls, f"Unused response at {key}")
    require(recorded["starts"]==list(map(strip_time,starts)), f"Request changed at {key}")
    require(recorded["receipts"]==list(map(strip_time,receipts)), f"Receipt changed at {key}")
    require(output==done["output"] and error==done["error"], f"Result changed at {key}")


def verify_dir(directory):
    m = run.load(directory/"manifest.json")
    jobs = run.tasks(m["split"])
    sealed = m["budget"]!="dev"
    require(m["model"] == provider.MODEL, "Model differs")
    require(m["budget"] == (m["split"] if m["split"] in run.LIMIT else "dev"), "Budget mismatch")
    require(m["cases"] == sha256(run.dumps(jobs).encode()).hexdigest(), "Cases changed")
    require(run.digest(directory/"author.py.txt")==m["files"]["scripts/author.py"], "Author snapshot changed")
    exact = run.fingerprint(sealed)==m["files"]
    if sealed:
        require(exact and directory.name==m["split"]+"-final", "Different assessment policy")
    starts, completed, receipts = defaultdict(list), {}, defaultdict(list)
    for row in run.rows(directory/"starts.jsonl"):
        stream = starts[row["task"]]
        require(len(stream)+1 == row["n"] <= (2 if row["task"].split("/")[0] in ("author","screened") else 1),
                "Duplicated or extra request")
        stream.append(row)
    for row in run.rows(directory/"receipts.jsonl"):
        key = row["task"]
        i = len(receipts[key])
        require(i<len(starts[key]) and all(row[k]==v for k,v in strip_time(starts[key][i]).items()),
                f"Unmatched receipt at {key}")
        receipts[key].append(row)
    for row in run.rows(directory/"completed.jsonl"):
        require(row["task"] not in completed and row["elapsed_ms"]>=0, "Invalid completion")
        completed[row["task"]] = row
    require(starts.keys()==receipts.keys()==completed.keys()=={j[0] for j in jobs}, "Missing or extra task")
    results = []
    for job in jobs:
        key, arm, _, topic, kind, expected = job
        done = completed[key]
        require(len(starts[key])==len(receipts[key]), "Missing receipt")
        if exact:
            replay(job, starts[key], receipts[key], done)
        at, section = run.secure(job)
        require(set(done["output"])==({"quiz","explain"} if kind=="pair" else {kind}), "Missing activity")
        for i,(k,o) in enumerate(done["output"].items()):
            results.append(dict(id=key.split("/")[1].rsplit(".",1)[0]+"."+k,
                                arm=arm,section=section,topic=topic,at=at,output=o,expected=expected,
                                task=key,elapsed_ms=done["elapsed_ms"] if i==0 else 0,error=done["error"]))
    require(results==list(run.rows(directory/"rows.jsonl")), "Rows differ")
    journal = list(run.rows(directory/"receipts.jsonl"))
    require(run.stats(results, journal)==run.load(directory/"stats.json"), "Summary changed")
    return m["budget"],len(journal),len(results) if exact else 0


def verify():
    freeze = run.load(run.LOCK)
    require(freeze["files"]==run.fingerprint(True), "Freeze mismatch")
    totals = Counter()
    checks = Counter()
    compared = set()
    for path in sorted(run.RUNS.glob("*/manifest.json")):
        kind, n, replayed = verify_dir(path.parent)
        totals[kind] += n
        checks[kind] += replayed
        if replayed and kind=="dev":
            compared.add(path.parent.name)
    require(compared==set(freeze["matched_development"]), "Different development run")
    require({"dev","panel","seen"} <= totals.keys(), "Missing comparison")
    for key,n in totals.items():
        require(n<=run.LIMIT[key], f"{key} budget exceeded")
    print("Starts",dict(totals),"reproduced activity rows",dict(checks))
    print("Earlier pilots have separate source snapshots. Only their journals, inputs and totals were checked.")


if __name__=="__main__":
    verify()
