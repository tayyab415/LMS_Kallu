"""Package completed experiments offline. No inference, ranking, raw registrations or credentials.

This is the one-off export recipe for the December run. Use verify.py on the
existing results. The input paths refer to private caches on the test machine.
"""
from __future__ import annotations
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / ".local"


def sanitise(obj):
    if isinstance(obj, dict):
        return {k: sanitise(v) for k, v in obj.items() if k != "response_id"}
    if isinstance(obj, list):
        return [sanitise(v) for v in obj]
    if isinstance(obj, str):
        return obj.replace(str(ROOT)+"/", "")
    return obj


def export(out):
    out.mkdir(parents=True, exist_ok=False)

    def write(name, raw):
        if re.search(rb"(?i)(?:/Users/|X-Amz-Signature|sk-[a-zA-Z0-9_-]{24}|resp_[0-9a-z]{20}|userid_DI)",raw):
            raise ValueError(f"Unsafe output in {name}")
        target = out / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(gzip.compress(raw, mtime=0) if name.endswith(".gz") else raw)

    def copy(file, name):
        if file.suffix == ".json":
            obj = sanitise(json.loads(file.read_bytes()))
            if name.startswith(("replay-", "challenger-")):
                assert set(obj) <= {"info","metrics","paired_vs_product","paired_vs_primary","run",
                                    "decision","segments","top3_composition"}
            data = json.dumps(obj, ensure_ascii=False, indent=2)+"\n"
        elif file.suffix == ".jsonl":
            data = "".join(json.dumps(sanitise(json.loads(line)), ensure_ascii=False)+"\n"
                           for line in file.read_text().splitlines())
        else:
            data = sanitise(file.read_text())
        write(name, data.encode())

    sources = {
        "replay-dev": "paired/replay-dev-final", "replay-final":"frozen/replay",
        "replay-observed":"replay/observed-only",
        "challenger-dev":"challenger/results/dev-2026-12-18T114407+0000",
        "challenger-dev-before-fix":"challenger/results/dev-2026-12-18T112732+0000",
        "challenger-final":"frozen/challenger", "teacher-routes":"paired/routes",
        "teacher-clips":"teachers/replays/report", "teacher-sources":"teachers/sources",
        "teacher-blind-key":"teachers/blind-key", "teacher-raw":"teachers/raw",
        "index-dev":"semantic-dev","index-test":"semantic-test",
        **{"teacher-index-"+part:"teachers/similarity/"+part for part in ("dev","selection","final")},
    }
    for name, origin in sources.items():
        copy(CACHE/(origin+".json"), name+".json")
    for tag, folder in (("dev", CACHE/"paired/dev/focus"), ("final",ROOT/"evals/recs/runs/holdout/final")):
        for file in ("manifest.json","summary.json","report.md","examples.md","rec_rows.jsonl",
                     "plan_rows.jsonl","reason_rows.jsonl","failures.jsonl"):
            copy(folder/file, "synthetic-"+tag+"/"+file+(".gz" if file.endswith(".jsonl") else ""))
    copy(CACHE/"paired/smoke.log", "synthetic-dev/smoke.log")
    for tag, origin in (("dev1","round1/tutor"), ("dev2","round2/tutor"), ("dev3","tables"),
                        ("dev4","reasoning"), ("dev5","quiz-final"), ("targeted","tutor-transfer"),
                        ("final","frozen/tutor"), ("teachers-dev1","teachers/dev1"),
                        ("teachers-dev2","teachers/dev2"), ("teachers-final","teachers/final")):
        for file in (["rows.jsonl"] if tag=="targeted" else ["rows.jsonl","summary.json","manifest.json"]):
            copy(CACHE/origin/file,"tutor/"+tag+"/"+file)
    inventory = {str(p.relative_to(out)):hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in sorted(out.rglob("*")) if p.is_file()}
    write("sha256.json", (json.dumps(inventory,indent=2)+"\n").encode())
    print(f"Saved {len(inventory)} checked files.")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_folder", type=Path, help="A new, empty destination outside the source caches")
    export(parser.parse_args().new_folder.resolve())
