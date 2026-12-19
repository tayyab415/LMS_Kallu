# Real-data replay check for `recommend()` (internal)

**Historical development notes, 18 Dec 2026.** The diagnosis below applies to the [first product](../baselines/initial.py). The [comparison after the fix](../../reports/learner-evaluation.md#course-choices) and [completed replay](../evidence/results/replay-final.json) supersede the earlier status. Use the development split for further work.

Internal only. This check counterbalances the synthetic benchmark. It asks whether `learning.recommend.recommend(catalog, state, k=3)` puts a course real learners went on to choose in its top 3. Every baseline sees the same candidates and the same history. The product never imports this folder; a test enforces that.

## Data

**Canvas Network Person-Course (1/2014–9/2015) De-Identified Dataset**, version 2.0, https://doi.org/10.7910/DVN/1XORAL
- Licence: **CC BY 4.0**, attribution "Canvas Network, Instructure, Inc." Checked on 18 Dec 2026 through the Dataverse API (`termsOfUse` field). It is public, with no login, fee or access request.
- 325,199 rows, one per person and course. 224,914 users and 238 open courses across 10 disciplines. Dates are binned to quarters.
- The fetched CSV is 36,066,330 bytes. MD5 `9086dcdead3758eced7e5d4eb4ba402c` matches the publisher's. SHA-256 `e0c8d433…a483326` is pinned in `fetch.py`.
- Raw rows stay in `.local/replay/raw/` (git-ignored, 35 MB, capped at 100 MB by `fetch.py`). Nothing is uploaded. Results hold aggregates only, with no per-user rows. User IDs are random de-identified numbers and are never printed.

**Alternatives rejected**
- HarvardX Person-Course AY2013 (https://doi.org/10.7910/DVN/26147): 16 courses, and use falls under Dataverse community norms rather than an open licence. Checked through the API.
- EdNet (https://github.com/riiid/ednet): CC BY-NC 4.0, which rules out commercial use, and KT1 is about 1 GB zipped. Checked in the README.
- OULAD (https://analyse.kmi.open.ac.uk/open_dataset): only 7 modules, too few for a top-3 test. Its licence is not confirmed on either page; it is often cited as CC BY 4.0.

## Protocol (frozen before results)

The full rules are in [PROTOCOL.md](PROTOCOL.md), and each result file records its SHA-256. In short:
- **Query:** one per (user, quarter q).
  - `enrolled` holds the user's courses from quarters before q.
  - Targets are the courses they registered for in q, among courses open at q.
  - Candidates are every course open at q, minus enrolled courses: about 62 per query.
  - Same-quarter order is unknown, so same-quarter courses never enter the prefix.
- **Dev:** q = 2015 Q1, fit on everything before it: 6,207 queries.
- **Holdout:** 2015 Q2 and Q3, rolling origin. The parent runs it once per frozen engine. Each run is logged.
- **Excluded:** 2014 target quarters, because missing first-interaction dates there could leak future choices into a prefix.
- **Baselines:** exact random, popularity, recent popularity, discipline of history, discipline transitions, newly launched runs first, and launched runs with history discipline. All are fit only on events before q.
- **Oracle:** an oracle that uses q's own registrations is shown as a **leaky reference** and never counted as a baseline.
- **Statistics:** 95% CIs from 1000 user-cluster bootstrap resamples, plus paired differences against the product.
- **Amendment A1:** two schedule-aware baselines were added after a 300-query smoke run of baselines only. No product or holdout run had happened yet. The added baselines raise the bar; they cannot help the product. The reason is recorded in PROTOCOL.md.

### Proxies (always state these next to any number)
1. A choice is a registration, including registrations never opened.
2. Choice time is the quarter: first interaction if known, otherwise the course start.
3. **Skill = discipline**, the only content label (10 values). Each course gets one placeholder lesson of 3600 s with no prerequisites. That lesson structure is synthetic.
4. A course is available while its official run is open.

### Selection bias
- One US open-course platform in 2014–2015, mostly professional-development and education courses. It says nothing direct about Indian government trainees.
- Only repeat learners qualify: 6,495 of 41,824 users active in 2015 Q1 had an earlier course. 82% of users in the dataset took exactly one course.
- Choices were shaped by unobserved marketing, email and launch timing.
- Agreement with past choices is not learning benefit.

## Dev results

Run on 18 Dec 2026 10:38 UTC. Protocol `replay-v1.1` (sha `3061ee8a…`), product `learning/recommend.py` sha `3700e636…`, eval code sha `9e746d87…`. Reproduce with `python3 -m evals.replay.run --split dev`.

6,207 queries, 6,207 users, 62.3 candidates and 1.93 targets on average. There were no product exceptions and no invalid IDs.

| method | hit@3 | nDCG@3 (95% CI) |
|---|---|---|
| random (exact) | 0.089 | 0.044 [0.044, 0.045] |
| popularity (train) | 0.034 | 0.015 [0.013, 0.017] |
| recent popularity | 0.022 | 0.010 [0.008, 0.011] |
| discipline transition | 0.040 | 0.020 [0.017, 0.022] |
| history discipline | 0.092 | 0.049 [0.045, 0.054] |
| new runs first (A1) | 0.083 | 0.040 [0.036, 0.043] |
| **history discipline + new runs (A1)** | **0.198** | **0.118 [0.111, 0.124]** |
| **product, history only (primary)** | **0.060** | **0.030 [0.027, 0.034]** |
| product, + interests derived from history | 0.160 | 0.090 [0.084, 0.095] |
| oracle quarter popularity (LEAKY) | 0.215 | 0.104 [0.099, 0.110] |

Paired nDCG@3, product (history only) minus baseline: −0.014 [−0.017, −0.011] against random, and −0.087 [−0.094, −0.080] against the best baseline.

### What dev says about the product

1. **With history only, the product scores below random.** Courses in the learner's own discipline get *lower* scores. `_profile` treats enrolled courses' skills as half-novel (`novelty` = 0.5), and that is the only use of enrolment history. On a quarter of dev queries (scratch diagnostic, 1,552 queries), 0.2% of the product's top-3 slots were in a history discipline. Random picks put 35.6% there. Yet 65.4% of real queries include a chosen course in a history discipline. The penalty makes sense for fine-grained skills, where you shouldn't re-teach what was covered. The flaw is that history gives no positive signal of the learner's area at all. **Suggested change:** when `interests` is empty, treat the areas of enrolled courses as weak interests, kept apart from the per-skill novelty penalty. Re-check on dev and on the synthetic suite.
2. **With interests derived from history, the product beats every popularity and transition baseline.** The gain over `history_discipline` comes from tie-breaking, not from better matching. The same heuristic with hashed ties scores nDCG@3 ≈ 0.099 on the diagnostic subsample. Here, train-only popularity favours old runs.
3. **Launch timing matters most on this platform.** 94% of choices are runs launching that quarter; they make up 69% of candidates. The contract has no field for start or launch date, so the product cannot use this signal. Adding an optional field would be a product decision. The effect may be specific to this platform.
4. Train-only popularity scores *below* random here. Any popularity prior in the product should account for recency and launches.

## Limits

- Discipline is the only real content signal. A skill-based engine can at best rank the right discipline first; it cannot separate courses within one discipline. Absolute scores will stay low.
- The data has no lesson-level behaviour, so `plan()`, prerequisites, budgets, attempts and activity go untested. This checks `recommend()` only.
- Quarter binning blurs order. Registrations without activity are dated by course start, and the true registration may be earlier.
- Holdout has not been run. The dev numbers above guided the A1 amendment and the diagnosis, so treat them as optimistic for any engine tuned to them.

## Commands

```bash
python3 evals/replay/fetch.py                       # one time; ~36 MB into .local/replay/raw, checksums verified
python3 -m evals.replay.run --split dev             # ~90 s, ~230 MB peak RAM on the M2
python3 -m evals.replay.run --split dev --no-product   # baselines only
python3 -m evals.replay.run --split dev --max-queries 300  # smoke only, flagged non-official
python3 -m evals.replay.run --split holdout --confirm-holdout   # parent only, once per frozen engine
python3 -m unittest discover -s tests -p 'test_replay.py'      # 21 tests, synthetic fixtures only
```

Results go to `.local/replay/results/<split>-<utc>.json`, with protocol, code, product and data hashes. Holdout runs are appended to `.local/replay/holdout_runs.log`.

## Files

- `fetch.py`: streaming, capped download with MD5 and SHA-256 checks. Stdlib only.
- `data.py`: streaming loader and adapter to the catalog contract.
- `split.py`: chronological queries and fit-before-q statistics.
- `methods.py`: baselines, state and catalog building, product loader.
- `metrics.py`: hit, recall and nDCG@k, exact random expectation, cluster bootstrap. nDCG is checked against scikit-learn's `ndcg_score` in tests.
- `run.py`: the CLI. `protocol.py` and `PROTOCOL.md` hold the frozen protocol.
- No collaborative-filtering library is used. Every target is a run that launches in the target quarter and has almost no history, so item-to-item or matrix-factorisation methods have nothing to learn. Installing one would also need a new environment.
