"""Recount the saved Orbit experiments. No network calls, new generations or new holdout runs.

Use --cached when the original machine's local model, timing and data caches are available.
Run 'python3 -m evals.develop' instead when testing a change to the learner application.
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
# Each entry is a fixed module invocation. Never forward a holdout or generation flag.
SAVED = (
    "evidence.verify",
    "evidence.practice",
    "transfer.verify",
    "clinic.review --score",
    "clinic.review --score --readers r2 r3",
    "clinic.review --score --readers r1 r2 r3",
    "workshop.verify",
    "workshop.judge panel --score",
    "workshop.judge seen --score",
    "secondpass.run verify",
    "secondpass.judge --score",
    "arithmetic.audit",
    "profiles.delivery",
    "profiles.later_flow",
    "profiles.rank verify",
    "profiles.replay_routing",
    "lecture.run verify",
    "moments.run verify",
    "pause.run verify",
    "relevance.run verify",
    "excerpts.judge",
)
CACHED = (
    "profiles.registrations",
    "knowledge.run verify",
    "pacing.final --verify",
    "find.run verify",
    "discovery.run verify",
    "lecture.run verify --replay",
    "moments.generate verify",
    "moments.audit",
    "moments.run verify --replay",
    "pause.run verify --replay",
    "pause.audit.sample",
    "excerpts.judge --replay",
    "profiles.search_flow --preview",
)

# Some of the archived scorers also implement an explicit opt-in generation path.
# Block outbound Python sockets here, even if one of those scorers changes.
RUNNER = """
import runpy, sys
def offline(event, args):
    if event in ('socket.connect', 'socket.getaddrinfo', 'socket.sendto'):
        raise RuntimeError('Offline verification cannot use the network')
sys.addaudithook(offline)
sys.argv = sys.argv[1:]
runpy.run_module(sys.argv[0], run_name='__main__', alter_sys=True)
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cached", action="store_true")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Assertions must be enabled")
    checks = SAVED + (CACHED if args.cached else ())
    failed = []
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
               VECLIB_MAXIMUM_THREADS="1", TOKENIZERS_PARALLELISM="false",
               # These receipts were recorded for the six film courses. The two lecture
               # courses have their own checks: tests/test_lectures.py and evals/lectures.
               ORBIT_LECTURES="off")
    for key in ("OPENAI_API_KEY","SARVAM_API_KEY","PYTHONOPTIMIZE"):
        env.pop(key, None)
    for name in checks:
        parts = ("evals." + name).split()
        result = subprocess.run([sys.executable,"-c",RUNNER,*parts], cwd=ROOT, env=env,
                                text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if result.returncode:
            failed.append(name)
        print("FAIL" if result.returncode else "ok  ", name, flush=True)
        if args.verbose or result.returncode:
            print(result.stdout.rstrip(), flush=True)
    print(len(checks)-len(failed),"of",len(checks),"checks passed")
    if failed:
        raise SystemExit("Review " + ", ".join(failed))


if __name__=="__main__":
    main()
