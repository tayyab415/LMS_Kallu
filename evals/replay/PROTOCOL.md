# Replay protocol: next course choice on real MOOC data (frozen)

Frozen on 18 Dec 2026, before any metric was computed. The only prior looks at the data were column profiles and counts of eligible users per quarter. `protocol.py` holds the same constants, and every result file records the SHA-256 of this file. If you change a rule, write a new protocol version and treat old dev results as stale. Holdout numbers from different protocol versions are not comparable.

## Question

A learner has registered for some courses. Given only what was known before the current quarter, does `learning.recommend.recommend(catalog, state, k=3)` put a course they really chose that quarter in its top 3? We compare it with baselines that see the same catalog and history.

## Data

- Canvas Network Person-Course (1/2014–9/2015) De-Identified Dataset, version 2.0. https://doi.org/10.7910/DVN/1XORAL. Licence CC BY 4.0, attribution "Canvas Network, Instructure, Inc.".
- File `CNPC_1401-1509_DI_v1_1_2016-03-01.csv` (Dataverse file id 2789854, `?format=original`). Publisher MD5 `9086dcdead3758eced7e5d4eb4ba402c`. SHA-256 pinned in `fetch.py`.
- One row per person and course: 325,199 rows, 224,914 de-identified users, 238 courses, 10 disciplines.
- Fields used: `course_id_DI`, `discipline`, `userid_DI`, `course_start`, `course_end`, `start_time_DI`, plus course-level `course_length`, `course_reqs` and `grade_reqs` as catalog metadata. Grades, completion, activity counts, survey answers and demographics are not used. Several of these are measured after the decision point, and the contract excludes age assumptions.

## Proxies (stated plainly)

1. **Choice = registration.** A row is a registration. Registrations without any activity still count as choices.
2. **Choice time = quarter.** Dates are binned to quarters. Event quarter = `start_time_DI` (first interaction) when present, otherwise `course_start`. `start_time_DI` exists only for 2015 interactions, so rows with no activity get their course's start quarter as the choice time. The real registration may have come earlier.
3. **Skill = discipline.** The catalog exposes only a discipline label, no title, so each course has one skill: its discipline as a slug. Courses get one placeholder lesson of 3600 s with no prerequisites. The lesson structure is synthetic; only the discipline and course-level flags are real.
4. **Availability = official schedule.** At quarter q a course is in the catalog if `course_start <= q <= course_end`.

## Queries

For each target quarter q and each user:
- **Prefix (enrolled)** = the user's courses with event quarter < q. Same-quarter order is unknown, so same-quarter courses are never in the prefix.
- **Targets** = the user's courses with event quarter == q that are open at q and not in the prefix.
- **Candidates** = courses open at q, minus the prefix.
- **Eligible** when the prefix has at least 1 course and there is at least 1 target. One query per (user, quarter). Duplicate user-course rows keep their earliest event.
- Courses the user takes after q stay in the candidates and count as misses. This is conservative.
- The engine receives `catalog` = candidates plus prefix courses, in a deterministic hashed order (not by ID or time). It also receives `state = {"enrolled": [prefix course IDs, oldest first]}`. No attempts, activity, progress or vectors are passed.
- **Secondary condition `interests`:** the same state plus `interests` = the prefix disciplines, ordered by first appearance. This is a derived proxy for a learner's stated interests, not a real profile answer.

## Splits

- Target quarters 2014 are excluded. Without `start_time_DI` there, a 2014 course joined later could enter a 2014 prefix early (future leakage).
- **Dev:** q = 2015 Q1. Fit data = every event before 2015 Q1.
- **Holdout:** q = 2015 Q2 and 2015 Q3, rolling origin. For each q, fit data = every event before q. That includes the dev quarter, as a deployed system would have it.
- Iterate on dev only. The parent agent runs holdout once per frozen engine version. Each holdout run is appended to `.local/replay/holdout_runs.log`.

## Methods compared (same candidates, same k = 3, prefix always excluded)

- `random`: exact expectation over uniform random top-3, no sampling noise.
- `popularity`: the candidate's registration count in the fit data, backed off to its discipline's count. Fit data only.
- `recent_popularity`: the same, counting only quarter q−1.
- `history_discipline`: candidates whose discipline appears in the prefix come first, ordered by how often it appears there. Ties are broken by `popularity`. A plain skill-overlap heuristic.
- `discipline_transition`: first-order discipline transitions P(d' | d) from fit-data users, where a course in d is followed by one in d' in a strictly later quarter. Scores are summed over prefix disciplines, with `popularity` as a tie-break.
- `product`: `learning.recommend.recommend`. Any ID that is not a candidate counts as a miss and is reported. Exceptions are counted and score zero.
- `oracle_quarter_popularity`: registrations at q itself. **This uses future data.** It is a reference for how far popularity alone could go and never counts as a baseline.

Ties inside any method are broken by SHA-256(salt + course id). The salt is fixed.

## Metrics

Per query: Hit@3 (some target in the top 3), Recall@3 (targets hit ÷ min(#targets, 3)) and nDCG@3 with binary relevance. Each metric is a mean over queries. 95% CIs come from 1000 cluster-bootstrap resamples over users, seed 20261218. We also report the paired difference, product − each baseline, with a bootstrap CI. The primary metric is nDCG@3 under the `history_only` condition.

## Selection bias and limits (to be repeated with results)

- One US-based open-course platform in 2014–2015. Professional development and education courses dominate. This is not Indian government training.
- Only users with a registration in an earlier quarter are eligible. Before filters, that was 7,136 of the 42,061 users with a course starting in 2015 Q1. Repeat MOOC users are over-represented; 82% of all users have exactly one course.
- Course choice on this platform was driven by marketing, scheduling and email. Unobserved exposure means popularity is a strong confound.
- Discipline is a weak skill proxy, with 10 values across 238 courses. A skill-based engine can at best rank the right discipline first; it cannot tell apart courses within one discipline. Expect low absolute scores.
- Offline replay measures agreement with past choices, not learning benefit.

## Amendment A1 (18 Dec 2026, protocol `replay-v1.1`)

**Trigger.** One 300-query dev smoke run of the baselines only. No product run and no holdout run had happened. Train-only `popularity` scored below `random`: hit@3 0.040 against 0.091. On dev, 94.2% of targets are runs that launch in the target quarter. Those make up 69.0% of candidates and have almost no registrations in the fit data, so counts favour older runs.

**Change.** Two baselines were added. They use only the scheduled `course_start`, catalog metadata known before q. No existing rule, split or metric changed.
- `new_runs_first`: runs that start at q come first, then `popularity` order. Ties fall back to fit-data discipline counts.
- `history_discipline_new_runs`: runs that start at q come first. Within each group, `history_discipline` order applies.

Both can only raise the bar for the product. "Best baseline" means the best non-leaky baseline, including these two.

## Amendment A2, 18 December 2026, replay-v1.2

The [publisher’s data dictionary](https://dataverse.harvard.edu/api/access/datafile/2789855?format=original) defines course length using the greater of the course’s official duration and the duration of observed participant activity. This can reveal future behaviour. Remove it from the loader and from every model. Neither version of the learner ranker read this field. The LightFM experiment did. Treat every prior LightFM result as superseded, rerun development without it and retain the existing v3 seeds and model settings. The course and grade requirement flags describe the published structure. We assume those and the planned opening and closing quarters were knowable at launch.

The optional comparison switch adds the saved first product ranker and a separate run of the revised ranker with only the scheduled launch flag added. It reports paired intervals against the first version, plus exact hit counts. It does not change the primary history-only inputs, split, tie rules, score or candidate pool. Identical history, quarter and candidate inputs can reuse a deterministic ranking. No scores from the two test quarters were available at this amendment. Initial source profiling had revealed their sizes and approximate share of launches. The 2014 histories and inferred event dates remain proxies even after removing course length.
