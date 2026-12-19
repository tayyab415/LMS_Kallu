# evals/recs (internal)

The [December evaluation](../../reports/learner-evaluation.md#simulated-learners-and-course-maps) is complete. Use `python3 -m evals.develop` for a new offline development run, or `python3 -m evals.evidence.verify` to recount the stored results.

Private evaluator for `learning.recommend`: next-course ranking, adaptive lesson plans and reasons, scored on a simulated population. Internal only. The learner app must never import this folder. Read [PROTOCOL.md](PROTOCOL.md) first.

Run from the repo root with Python 3.11. Dependencies: stdlib. numpy is used for the bootstrap and sklearn for the NDCG cross-check if they are installed.

```sh
# split statistics, no candidate
python3 -m evals.recs describe --split dev

# check the evaluator still catches every broken smoke candidate (exit 1 if one slips through)
python3 -m evals.recs smoke --split dev [--force]

# baselines only
python3 -m evals.recs run --split dev --name baselines [--force]

# a candidate on dev (module path, .py file, smoke:NAME or baseline:NAME; repeatable)
python3 -m evals.recs run --split dev --candidate learning.recommend --name cand-v1
python3 -m evals.recs run --split dev --candidate learning.recommend --plan-catalog --name cand-v1-cat
#   --fail-on-guardrail exits 1 on any hard rule break; --no-determinism skips repeat calls

# the single final holdout run (parent only; never overwritten, logged in runs/holdout/LEDGER.jsonl)
python3 -m evals.recs run --split holdout --confirm-holdout --candidate learning.recommend --name final

# tests
python3 -m unittest discover -s tests -p 'test_recs_eval.py'
```

Output goes to `evals/recs/runs/<split>/<name>/` (git-ignored): `report.md` (tables), `examples.md` (failures, biggest losses against the best baseline, weakest plans, each with a learner digest), `summary.json`, `manifest.json` (seeds, fingerprints, candidate file hash, versions) and raw `*_rows.jsonl` and `failures.jsonl`.

| File | Role |
|---|---|
| `world.py` | seeded catalogue: skill DAGs, courses, lessons, chapters, hidden popularity |
| `population.py` | learners, hidden preferences, traces, held-out futures, cohorts |
| `splits.py` | dev, holdout (locked) and test seeds |
| `rules.py` | contract rules recomputed independently; plan quality against hidden truth |
| `metrics.py` | NDCG, recall, hit, MRR, coverage, paired bootstrap, sign test, sklearn cross-check |
| `baselines.py` | order, popularity, interest, recency, hybrid, order_fill, truth-aware ceiling |
| `smoke.py` | two clean controls and 12 deliberately broken candidates, with the failure each must trip |
| `runner.py`, `report.py`, `cli.py` | evaluation loop, reports, guarded CLI |
