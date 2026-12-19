# Recommendation evaluation protocol (internal)

Written 18 Dec 2026, before any candidate run. Private eval code. Nothing here ships in the learner app, and the app never imports `evals.*`.

**Revision 1 (18 Dec 2026, still before any `learning.recommend` run).** Dev runs with baselines only showed three simulator and evaluator defects, fixed before any candidate saw the data:
1. Most courses needed skills taught only elsewhere, against the contract's "earlier lessons within a course can supply prerequisites". Intro courses are now self-contained; working and advanced courses close in-domain prerequisites with probability 0.5 and 0.3.
2. Stated interests barely predicted choices (next course matched an interest 14.7% of the time against a 10.9% base rate). A hidden `goal` process now drives choices, and stated interests are a noisy copy of the goals.
3. Plans that broke rules could earn quality credit. Quality metrics now use only rule-abiding lessons and stop at the first lesson that exceeds the budget.
Seeds did not change. Holdout has never been built.

## What is evaluated

The three functions in `.local/contract.md`, loaded from `learning.recommend` (or any module or file with the same functions):

- `recommend(catalog, state, k=3)`: next-course ranking.
- `plan(course, state, budget=None)`: adaptive lesson plan for one course.
- `reason(course, state)`: one short rationale.

The candidate only ever receives a deep copy of the contract inputs. Hidden truth (latent preferences, true mastery, future enrolments) never reaches it.

## Simulated world (independent of candidate code)

`world.py` builds a deterministic catalogue from a seed:

- 7–9 subject domains, each a prerequisite DAG of 5–10 skills. Some deep skills also require a foundation skill from another domain. A few lessons require an "unknown" skill no lesson teaches.
- 26–34 courses at three levels (intro, working, advanced). Some mix two domains. Some teach the same skill twice (part 1 and 2). Lessons are in topological order.
- Intro courses supply all in-domain prerequisites; working and advanced courses do so with probability 0.5 and 0.3, otherwise they build on skills from other courses.
- Lesson durations are log-normal (median about 7 min, 90 s to 45 min). Chapters partition each lesson with inclusive start and exclusive end.
- IDs are random opaque slugs, so ID order and ID text carry no signal.
- A hidden popularity value per course.

`population.py` simulates learners. Each learner has hidden state: a domain affinity vector, 1–3 goal skills (mostly unmastered, in a liked domain), a set of truly mastered skills (closed under prerequisites) and a mixture of seven preference processes:

| Process | Utility component |
|---|---|
| affinity | mean domain affinity of the course's skills |
| goal | share of the learner's open goal skills the course teaches |
| progression | share of lessons that are new and ready, minus already-known and blocked shares |
| popularity | log hidden popularity |
| recency | overlap with the domain and skills of the latest course (affinity drifts toward recent courses) |
| short | shorter total course time |
| support | overlap with failed skills and their prerequisites |

Components are z-scored across the courses still open to the learner, weighted, scaled by 2.5 and perturbed with Gumbel noise. Enrolments are drawn one after another from this utility (Plackett–Luce). Each enrolment produces a time-ordered trace: watch, seek, pause, replay, speed, transcript, explain and help events, progress with unique seconds and position, and practice, independent and diagnostic attempts whose correctness depends on true mastery (open-book practice is easy to pass without mastery). Mastery changes during the trace. Noise: abandoned watches, stray help and seek events, duplicate watch events, missing optional state fields.

Stated interests: 75% of learners (50% of cold, 100% of contradictory) state some. Each goal is stated with probability 0.75, and a random skill is added 25% of the time.

Held-out future: after the history, three further courses are drawn from the updated utility. Gains: first 3, second 2, third 1. These courses are never enrolled and have no activity or progress in the state. Diagnostic attempts happen before the draw and may name any lesson that teaches the skill.

Cohorts (60 learners each on dev):

| Cohort | Shape |
|---|---|
| cold | no history; half have no state at all, half state only interests |
| typical | mixed processes, 1–3 courses |
| skip | experienced; diagnostic attempts mostly correct |
| diagnostic | diagnostic attempts mixed correct and incorrect |
| contradictory | stated interests point at the lowest-affinity domain, unrelated to goals; watched lessons later failed |
| returning | 3–5 courses, recency-heavy, last course in progress |
| short_time | lesson budget 300–1200 s; prefers short courses |
| support | low mastery, slow learning, many help events and failures |
| seeker | seeks to the end of lessons without watching them |

Every learner gets plan contexts: the current enrolled course, the first future course, and for some learners another course with blocked prerequisites. Budget is drawn per context (`None`, 900, 1800 or 3600 s; 300–1200 s for short_time).

## Seeds (fixed before evaluation)

| Split | World seed | Population seed | Learners | Use |
|---|---|---|---|---|
| dev | 20261218 | 1218001 | 540 | development, baselines, smoke candidates, any number of runs |
| holdout | 90417 | 90418 | 720 | one final run by the parent only |
| test | 7 | 8 | small | unit tests only |

Bootstrap seed 99, 2000 resamples. The holdout world has a different shape (9 domains, 34 courses, 80 learners per cohort) so dev tuning cannot fit its structure. Holdout is locked: the CLI needs `--confirm-holdout`, refuses `--force`, never overwrites a holdout output folder and appends every holdout run to `runs/holdout/LEDGER.jsonl`.

## Systems compared

Ranking baselines: `order` (catalogue order), `popularity` (enrolment counts in the split's observed histories, which the candidate cannot see), `interest` (overlap with stated interests), `recency` (decayed overlap with recently touched skills) and `hybrid` (interest + recency + popularity). Plan baselines: `order_fill` (teaching order, skip watched lessons, respect prerequisites and budget) and `order_fill_verified` (also skips skills with a correct diagnostic or independent check). `ceiling` uses hidden truth to show headroom; it is not a real system.

## Metrics

Ranking, per learner, then averaged with bootstrap 95% intervals:

- NDCG@3 with linear gains and log2 discount; ideal DCG from the learner's three future gains. Cross-checked against `sklearn.metrics.ndcg_score` on every row with a full valid list; a manual check runs in tests.
- Recall@3 over the three future courses, Hit@3, Next@3 (the actual next course is in the top 3), MRR@3 of the next course.
- Catalogue coverage (share of courses recommended to anyone) and concentration (share of all slots taken by the most common course).
- Paired difference against every baseline on NDCG@3 across the same learners: mean, bootstrap interval, wins/ties/losses, exact two-sided sign test.

Plans (each context, checked against rules recomputed here, not by the candidate):

- Hard guardrails: unknown or duplicate lesson, over budget, unmet prerequisite (a lesson's required skill is not watched to 90%, has no correct latest attempt and is not taught earlier in the plan; latest incorrect overrides watched; unknown skills always block), rewatch (lesson watched to 90% with no incorrect latest attempt for its skill), seek invariance (adding seeks to the end, speed changes and pauses, plus the matching `position`, must not change the set of planned lessons when `budget=None`), nondeterminism, input mutation, exceptions.
- Soft warnings: incomplete unlimited plan (a lesson that is needed and reachable from in-course evidence is missing), missed revisit, skipping on a single open-book practice pass, empty plan when something fits.
- Quality against hidden truth, on the valid part of the plan only (rule-abiding lessons, cut at the first lesson that exceeds the budget): needed precision (planned lessons whose skill is not truly mastered), waste seconds, needed coverage (needed seconds in the plan over needed seconds in a truth-aware greedy plan under the same budget), first lesson useful, revisit recall.

Recommendation guardrails: wrong type, more than k, duplicates, unknown IDs, enrolled courses, nondeterminism, input mutation, exceptions. Warnings: short or empty list when courses remain, course with no reachable lesson.

Reason guardrails: non-string or empty, longer than 240 characters, numeric score (decimal, percent, "score", "rating", "match" with a number), technical references (model terms or raw IDs), age references. A bare digit is a warning.

## Outputs

`runs/<split>/<name>/`: `manifest.json`, `summary.json`, `report.md`, `examples.md`, `rec_rows.jsonl`, `plan_rows.jsonl`, `reason_rows.jsonl`, `failures.jsonl`.

## Limitations

- The population is synthetic. Results show whether the code follows the contract and uses the signals the simulator plants. They say nothing about real learners.
- The seven preference processes are my assumptions. A candidate that copies them would score well on both splits.
- Embedding vectors are not simulated; routing on `vector` fields is untested.
- `plan` sees one course, so prerequisites watched in another course are invisible to it unless an attempt names the skill. Guardrails count those as satisfied; completeness uses in-course evidence only. `--plan-catalog` also passes `catalog=` to `plan` and `reason` when they accept it, which goes beyond the contract.
- The popularity baseline sees population data the candidate does not.
