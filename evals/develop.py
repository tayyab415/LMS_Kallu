"""Repeat the development checks without touching final splits or making network requests."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys

from .tutor.audit import audit
from .tutor.cases import cases
from learning.tutor import source

ROOT=Path(__file__).resolve().parents[1]


def check_tutor():
    problems=audit("dev")
    if problems:
        raise ValueError(problems)
    rows=cases("dev")
    for case in rows:
        lesson,at,topic=case["lesson"],case["at"],case["topic"]
        actual=source(lesson,at,topic)
        if type(topic) is not int or not 0<=topic<len(lesson["chapters"]):
            expected=None
        else:
            ch=lesson["chapters"][topic]
            expected={k:(ch.get(k) or "").strip() for k in ("title","text","visual")} if ch["end"]<=at else None
        assert actual==expected,case["id"]
    print(f"Checked {len(rows)} developer cases against the tutor input boundary.",flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-registrations",action="store_true",help="Also replay development registrations from the local cache")
    args=parser.parse_args()
    if not __debug__:
        raise SystemExit("Enable Python assertions when running development checks.")
    root=Path(".local/development")/datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    (ROOT/root).mkdir(parents=True,exist_ok=False)
    print(f"Development results in {root}",flush=True)
    def run(*cmd):
        # The journeys and rankers follow the film rules. Lecture courses are covered by
        # tests/test_lectures.py and evals/lectures.
        subprocess.run([sys.executable,*cmd],check=True,cwd=ROOT,env=dict(os.environ,ORBIT_LECTURES="off"))

    check_tutor()
    run("-I","evals/editorial/validate.py")
    run("-m","evals.journeys",root/"journeys.json")
    run("-m","evals.profiles.simulate",root/"personalisation.json")
    run("-m","evals.profiles.later_flow")
    run("-m","evals.teachers.plans",root/"modules.json")
    run("-m","evals.recs","smoke","--split","dev","--runs-root",root)
    run("-m","evals.recs","run","--split","dev","--runs-root",root,"--name","current",
        "--candidate","evals.baselines.initial","--candidate","learning.recommend",
        "--candidate","learning.routing","--plan-catalog","--fail-on-guardrail")
    if args.with_registrations:
        run("-m","evals.replay.run","--split","dev","--compare","--out",root/"registrations.json")
        run("-m","evals.profiles.registrations","--out",root/"dashboard-registrations.json")
    report=root/"dev/current"
    summary=json.loads((ROOT/report/"summary.json").read_bytes())
    print(f"\nRead {report/'report.md'} and {report/'examples.md'}.")
    print(f"Inspect the weakest cohorts against {summary['best_baseline']} before changing the ranker.")


if __name__=="__main__":
    main()
