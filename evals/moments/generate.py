"""One bounded, auditable batch on the pinned public recordings. No query input or server route."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import fcntl
import json
import os
from statistics import median

from learning import provider
from scripts import describe_moment as writer
from . import smoke, source
from .smoke import CACHE, HERE, RECEIPTS, price, put, read, sha

LIMIT = .50
RESERVE = .002
WORKERS = 3
LEDGER = RECEIPTS / "requests.jsonl"
LOCK = RECEIPTS / "inputs.json"
PRIVATE = CACHE / "notes"
EMPTY = {"idea":"", "scene":""}


def request_for(records, e, effort):
    video = records[e.interval.lesson]
    if not e.slots and not e.excerpt:
        return None
    return writer.make_request(e.excerpt, [video.png(i) for i in e.slots], effort=effort)


def freeze(records, indexed):
    effort = smoke.ready()
    if (not effort or writer.MODEL != "gpt-6-luna" or writer.MAX_TOKENS != 480 or
            len(indexed) > 372 or len(records) != 12):
        raise ValueError("Unverified provider, pilot, scope or budget")
    files = [HERE/"PROTOCOL.md", HERE/"source.py", HERE/"smoke.py", HERE/"generate.py",
             HERE/"gp/fetch.py", HERE/"tb/fetch.py", smoke.ROOT/"learning/moments.py",
             smoke.ROOT/"learning/provider.py", smoke.ROOT/"scripts/describe_moment.py"]
    hashes = {str(f.relative_to(smoke.ROOT)):sha(f.read_bytes()) for f in files}
    return dict(effort=effort, model=writer.MODEL, hashes=hashes, limit=LIMIT,
                pilot={f.name:sha(f.read_bytes()) for f in sorted(RECEIPTS.glob("pilot-*.json"))},
                **source.inventory(records, indexed))


def pilot_price():
    return sum(price(read(path)["meta"]) if path.exists() else RESERVE
               for start in RECEIPTS.glob("pilot-*-start.json")
               for path in [start.with_name(start.name.replace("-start",""))])


def parse(lines, allowed):
    started, done = {}, {}
    for line in lines:
        entry = json.loads(line)
        key = entry["id"]
        if key not in allowed:
            raise ValueError("Job outside the manifest")
        if entry["event"] == "start" and key not in started:
            started[key] = entry["request"]
        elif entry["event"] == "end" and key in started and key not in done:
            done[key] = entry
        else:
            raise ValueError("Duplicate or out-of-order receipt")
    return started, done


def budget(started, done):
    return pilot_price()+sum(price(r["meta"]) for r in done.values())+(len(started)-len(done))*RESERVE


def stop(done):
    failures = 0
    for row in done.values():
        status = row["meta"]["status"]
        if status in {"mismatch","http_401","http_402","http_403"}:
            return True
        if status.startswith("http_") and status not in ("http_408","http_429") and not status.startswith("http_5"):
            return True
        if status == "transport" or status.startswith("http_"):
            failures += 1
            if failures >= 2:
                return True
        else:
            failures = 0
    return False


def log(f, entry):
    entry["timestamp"] = datetime.now(timezone.utc).isoformat()
    f.write(json.dumps(entry, sort_keys=True, allow_nan=False)+"\n")
    f.flush()
    os.fsync(f.fileno())


def run(records, indexed, snapshot):
    if read(LOCK) != snapshot:
        raise ValueError("Source or code changed after the prospective seal")
    with LEDGER.open("a+") as logbook:
        fcntl.flock(logbook, fcntl.LOCK_EX | fcntl.LOCK_NB)
        logbook.seek(0)
        started, done = parse(logbook, indexed)
        key = provider.credential(opencode=True)
        work = [k for k in indexed if k not in started]
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            for i in range(0, len(work), WORKERS):
                futures = {}
                if stop(done):
                    raise RuntimeError("Provider or transport stop. Do not retry.")
                for k in work[i:i+WORKERS]:
                    if budget(started, done) + RESERVE > LIMIT:
                        break
                    payload = request_for(records, indexed[k], snapshot["effort"])
                    if not payload:
                        continue
                    started[k] = sha(payload)
                    log(logbook,dict(id=k,event="start",request=started[k]))
                    futures[pool.submit(writer.send, payload, key)] = k
                for future in as_completed(futures):
                    k = futures[future]
                    value, meta = future.result()
                    note = value if meta["status"] == "ok" else EMPTY.copy()
                    put(PRIVATE / (k+".json"), note)
                    row = dict(id=k,event="end",meta=meta,note=source.signature(note))
                    log(logbook,row)
                    done[k] = row
                if i%30 == 0 or i + WORKERS >= len(work):
                    print(summary(started, done),flush=True)
                if budget(started, done) + RESERVE > LIMIT:
                    break


def summary(started,done):
    return dict(started=len(started), receipts=len(done),
                status=dict(Counter(r["meta"]["status"] for r in done.values())),
                median_ms=median([r["meta"]["milliseconds"] for r in done.values()] or [0]),
                nominal_with_pilot=round(budget(started,done),8),
                **{k:sum(r["meta"].get(k,0) for r in done.values())
                   for k in ("input_tokens","output_tokens")})


def verified(records, indexed):
    snapshot = freeze(records,indexed)
    if read(LOCK) != snapshot:
        raise ValueError("Preparation changed")
    with LEDGER.open() as f:
        fcntl.flock(f,fcntl.LOCK_SH|fcntl.LOCK_NB)
        started, done = parse(f,indexed)
    if budget(started,done) > LIMIT or len(started)>372:
        raise ValueError("Review usage")
    notes = {}
    for k,e in indexed.items():
        payload = request_for(records,e,snapshot["effort"])
        if k in started and (not payload or sha(payload)!=started[k]):
            raise ValueError("Payload mismatch")
        if payload and k not in started and not (stop(done) or budget(started,done)+RESERVE>LIMIT):
            raise ValueError("Pending preparation")
        note = EMPTY.copy()
        if k in done:
            note = read(PRIVATE/(k+".json"))
            if (source.signature(note)!=done[k]["note"] or writer.clean(note)!=note
                    or (done[k]["meta"]["status"]!="ok" and note!=EMPTY)):
                raise ValueError("Unusable or altered description")
        notes[k] = note
    return notes


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=["seal","run","verify","status"])
    cli.add_argument("--confirm-public-previews",action="store_true")
    args = cli.parse_args()
    if args.action == "status":
        lines = LEDGER.read_text().splitlines() if LEDGER.exists() else []
        print(summary(*parse(lines,{json.loads(x)["id"] for x in lines})))
        return
    records = source.recordings()
    indexed = source.cells(records)
    snapshot = freeze(records,indexed)
    if args.action=="seal":
        put(LOCK,snapshot)
        print(len(indexed), "intervals", snapshot["frames"], "previews", sha(LOCK.read_bytes()))
    elif args.action=="run":
        if not args.confirm_public_previews:
            cli.error("This makes paid external calls using the public recordings. Explicit opt-in required.")
        run(records,indexed,snapshot)
    else:
        notes = verified(records,indexed)
        print(summary(*parse(LEDGER.read_text().splitlines(),indexed)))
        print("Usable fields", {k:sum(bool(v[k]) for v in notes.values()) for k in EMPTY})


if __name__ == "__main__":
    main()
