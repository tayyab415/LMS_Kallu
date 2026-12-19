# Open-source recommender challenger for the Canvas replay (internal)

Internal only. This tests whether a standard open-source hybrid recommender beats the replay baselines on the same real course-choice queries. The product never imports this folder; a test enforces that. Nothing here is learner-facing.

**Historical development notes, 18 Dec 2026.** This file describes the early experiments. The [final comparison](../../reports/learner-evaluation.md#course-choices) uses version four, which drops course length. The [advance registration correction](../evidence/advance-registration.md) and the [completed run](../evidence/results/challenger-final.json) supersede the earlier status below. Use the stored results for that comparison.

## What it predicts, and what it does not

The target is a **registration**: the course a learner signed up for in a quarter. Registration reflects exposure: launch emails, catalogue placement and timing. It is not learning. Nothing here uses grades, completion or activity, and no result says anything about learning benefit. Keep these numbers apart from any learning claim.

## Framework: LightFM 1.17

- Project: https://github.com/lyst/lightfm. Release on PyPI: https://pypi.org/project/lightfm/1.17/. Licence Apache-2.0 (GitHub API, checked 18 Dec 2026; the PyPI metadata field says MIT).
- Method paper: Kula, "Metadata Embeddings for User and Item Cold-start Recommendations", 2015, https://arxiv.org/abs/1507.08439.
- Maintenance: last release 1.17 on 20 Mar 2023, last push to the repo 24 Jul 2024 (GitHub API). It is stable but no longer developed. The pinned build below removes the install risk.

**Why this one.** In the dev quarter, 94% of chosen courses are runs launching that quarter. They have no registration history at all. A pure collaborative model (for example `implicit`, https://github.com/benfred/implicit) can only score items it has seen, so it cannot rank these. LightFM learns embeddings for *features*, so a brand-new run gets a score from its discipline, length, requirements and schedule. Learner features include the earlier courses themselves, which is the collaborative part. It trains with WARP, a ranking loss suited to top-k. It is a 2 MB build with no new dependencies beyond the NumPy and SciPy already installed. PyTorch-based libraries (for example RecBole) were not tried: PyTorch alone is unlikely to fit the 50 MB cap (unverified here), and the M2 has 852 MB of free disk.

## Reproducible setup

```bash
python3 evals/challenger/setup_lightfm.py      # once; ~3 s compile; 2.0 MB in .local/challenger/
python3 -m evals.challenger.run --split dev    # ~65 s, ~320–360 MB peak RAM on the M2
python3 -m evals.challenger.run --split holdout --confirm-holdout   # parent only, see below
python3 -m unittest discover -s tests -p 'test_challenger.py'      # 23 tests, ~2 s, synthetic data
```

- `setup_lightfm.py` downloads the pinned sdist (316,399 bytes) and checks its SHA-256 `2b77ada1…316697a8`. It extracts six Python files and the no-OpenMP C file with tarfile's `data` filter, then compiles one extension with `cc -O3 -ffast-math`. The build goes into `.local/challenger/site/`. Nothing is installed globally. `pip install` was not usable: the base interpreter's setuptools fails to import (`backports.tarfile`).
- `-march=native` from LightFM's `setup.py` is dropped so the build is the same on any Apple Silicon Mac. There is no OpenMP, so training runs on one thread.
- `site/BUILD.json` records the extension's SHA-256, compiler and Python version. Every result file copies it.
- `model.import_lightfm()` refuses any LightFM that is not version 1.17 inside `.local/challenger/site/`.

## How it works

**Strictly prior-only.** For target quarter q, the challenger sees `truncate(ds, q)`: events before q, and courses scheduled to start by q. It never reads the replay query's targets. `strip()` passes only the earlier courses (with their quarters) and the candidate IDs.

**Training.** Each earlier quarter t becomes one block. Rows are learners who chose something at t; columns are the courses open at t. Block t is built exactly like a replay query at t, so it uses only events before t plus the choices at t. LightFM's parameters belong to feature tokens, not to rows or columns, so blocks can differ in size. Fitting block by block keeps WARP's negative samples inside the courses that were open at t. Earlier courses that are still open go in as explicit zeros. LightFM skips them as positives but keeps them in its positives lookup, so they are never sampled as negatives. A test checks this.

**Features** are categorical tokens. Each row is L1-normalised.
- Course at t: discipline; age since launch (0, 1, 2+); quarters left (0, 1, 2+); length bin; course and grade requirement flags; registrations before t and in t−1, binned; discipline × is-new-launch; and, in hybrid variants, an `id=` indicator only if the course already had registrations before t.
- Learner at t: discipline shares of earlier courses; disciplines of the latest earlier quarter; number of earlier courses (1, 2, 3–4, 5+); quarters since the last course (1, 2, 3+); and, in hybrid variants, `took=<course>` indicators.
- There are no user-ID tokens, and no ID is used as a number. A test checks every token family.

**Cold handling.** Tokens that never occur in training rows are dropped at scoring and counted (`unseen_tokens_dropped_at_q`). On dev, 5,653 `took=` tokens were dropped. They are courses from the latest training quarter, which never appear inside a training prefix: the newest history is the least used. Nine `id=` tokens and one `discnew=` token were also dropped.

**Ties.** Courses with identical feature rows get bit-identical scores. Scores are computed once per distinct row. Ties are broken with the replay's SHA-256 tie key, as for every baseline. Each variant also gets a **tie-expected** score: the exact expectation if each tied group were ordered at random (checked against brute force in tests). Both are reported.

**Model selection, prior-only.** Train on quarters up to q−2, then choose (epochs, β) by nDCG@3 at q−1 from grids in the config. Ties go to fewer epochs, then the smaller β. Refit on every quarter before q. Scores are averaged over the seed ensemble.

**History term β.** Final score = LightFM score standardised over the query's candidates + β × the learner's share of earlier courses in the candidate's discipline. β = 0 is plain LightFM.

**Variants** (all in `config.json`, all reported on every run):

| variant | collaborative tokens | β |
|---|---|---|
| `hybrid` (v1 primary) | yes | 0 |
| `content` | no | 0 |
| `hybrid_blend` (v2 primary) | yes | chosen from {0, 0.5, 1, 2, 4} on q−1 |
| **`hybrid_beta1` (v3 primary)** | yes | fixed 1 (dev-informed) |
| `content_beta1` | no | fixed 1 (ablation) |

Fixed hyperparameters: 16 components, Adagrad at learning rate 0.05, L2 1e-6 on both sides, `max_sampled` 30, epoch grid {1, 2, 4, 8, 16, 32}, nine seeds 11, 22 … 99.

**Comparison.** Queries, candidates, k = 3, the six replay baselines, random expectation, the leaky oracle, metrics and the user-cluster bootstrap all come from `evals/replay` unchanged. Every method is scored on identical queries. One extra bar-raiser lives here: `rule_soft_history_discpop`. It has the same soft form as `hybrid_beta1`, with LightFM replaced by pooled discipline popularity. The decision rule counts it among the baselines it must beat.

**Decision rule (in config).** The primary is better only if its paired nDCG@3 difference against the best non-leaky baseline on the same split has a 95% CI entirely above zero.

## Version history (read before trusting any dev number)

1. **v1**, frozen before any challenger metric. Primary `hybrid`, three seeds.
   - First dev run: nDCG@3 0.102 against 0.1175 for the best baseline, `history_discipline_new_runs`. Paired −0.015 [−0.023, −0.007]: it lost.
   - Diagnosis: LightFM put 32% of its top-3 slots in the learner's own disciplines; the rule puts 90% there.
   - Segments: when the chosen course's discipline was in the learner's history (65% of dev queries), the rule won, 0.174 against 0.095. Otherwise LightFM won, 0.115 against 0.011.
   - Cause: a shift over time. In the training quarters, a chosen course was in a history discipline 41%, 51% and 48% of the time (2014 Q2–Q4). In dev it was 65%. On the inner validation quarter (2014 Q4), v1 scored 0.148 against the rule's 0.127, so prior data favoured it.
2. **A nondeterminism bug**, found when unchanged variants moved between runs. Training positives were built from a `frozenset`, whose order follows Python's per-process string hash. That changed LightFM's shuffle order. Fixed by sorting. A test now runs two processes with different `PYTHONHASHSEED` values, and it fails if the fix is reverted. The two pre-fix result files are in `.local/challenger/results/superseded/`.
3. **v2**, added after the v1 diagnosis. Primary `hybrid_blend`, with β chosen on q−1. With three seeds: 0.153, paired +0.035 [+0.029, +0.041]. A stability check across seed sets then showed that the β choice is noise. On 2014 Q4 every (epochs, β ≤ 1) setting lies between 0.145 and 0.153. The selection flipped between β = 0 and β > 0 across seed sets, and dev nDCG@3 swung from 0.109 to 0.153. With the nine frozen seeds it picks β = 0 and scores 0.109, below the rule.
4. **v3** (current `config.json`). Primary `hybrid_beta1`: β fixed at 1, nine seeds (11…99, a set not tried before freezing). **β = 1 was chosen after seeing dev, so its dev score is optimistic.** Its defence is stability, not prior-only selection. Holdout is the real test.

Stability on dev of the history term and the plain model (nDCG@3, paired difference against `history_discipline_new_runs`):

| seed set | `hybrid_beta1` | `hybrid_blend` (chosen ep, β) | `hybrid` (v1) |
|---|---|---|---|
| 11, 22, 33 | 0.153 (+0.036) | 0.153 (8, 1.0) | 0.104 |
| 1, 2, 3 | n/a | 0.133 (1, 0.5) | 0.124 |
| 101, 202, 303 | n/a | 0.138 (1, 0.5) | 0.099 |
| 7, 77, 777 | n/a | 0.148 (1, 0.5) | 0.120 |
| nine: 1…777 | 0.148 (+0.030) | 0.148 (1, 1.0) | 0.109 |
| nine: 11…111 | 0.151 (+0.034) | 0.109 (1, 0.0) | 0.109 |
| **nine: 11…99 (frozen v3)** | **0.150 (+0.033)** | 0.109 (1, 0.0) | 0.109 |

Plain LightFM (v1) ranges from 0.099 to 0.124 across seed sets. It sometimes beats the rule (0.1175) and sometimes loses. Training variance is large for every variant without the history term.

## Dev results, frozen v3

Run on 18 Dec 2026 at 11:07 UTC: `.local/challenger/results/dev-2026-12-18T110749+0000.json`. Challenger code sha `a8a20dbd…`, config sha `1e4544de…`, replay code sha `9e746d87…`, protocol `replay-v1.1` (sha `3061ee8a…`), data sha `e0c8d433…`. 6,207 queries, 6,207 users, 2015 Q1, fit on 2014 Q2–Q4 (14,209 rows, 25,573 choices). Took 63 s at 317 MB peak.

| method | hit@3 | recall@3 | nDCG@3 [95% CI] |
|---|---|---|---|
| **lightfm[hybrid_beta1] (primary)** | **0.264** | **0.184** | **0.150 [0.143, 0.157]** |
| lightfm[hybrid_beta1], tie-expected | 0.260 | 0.182 | 0.148 [0.141, 0.154] |
| lightfm[content_beta1] | 0.260 | 0.182 | 0.149 [0.142, 0.156] |
| history_discipline_new_runs (best baseline) | 0.198 | 0.136 | 0.118 [0.111, 0.124] |
| lightfm[content] | 0.217 | 0.140 | 0.115 [0.109, 0.121] |
| lightfm[hybrid] = lightfm[hybrid_blend] (β = 0 chosen) | 0.203 | 0.130 | 0.109 [0.103, 0.115] |
| rule_soft_history_discpop (bar-raiser) | 0.180 | 0.121 | 0.104 [0.099, 0.110] |
| oracle_quarter_popularity (LEAKY reference) | 0.215 | 0.146 | 0.104 [0.099, 0.110] |
| history_discipline | 0.092 | 0.064 | 0.049 |
| random (exact) | 0.089 | 0.054 | 0.044 |
| new_runs_first | 0.083 | 0.046 | 0.040 |
| discipline_transition | 0.040 | 0.022 | 0.020 |
| popularity | 0.034 | 0.021 | 0.015 |
| recent_popularity | 0.022 | 0.012 | 0.010 |

Paired differences for the primary:
- Against the best baseline: nDCG@3 +0.033 [+0.026, +0.039]; hit@3 +0.066 [+0.056, +0.076]. Under the decision rule, the challenger is better on dev.
- Against the soft pooled-popularity rule: nDCG@3 +0.046 [+0.039, +0.053]. Discipline popularity alone does not reproduce the gain.
- Against `content_beta1`: nDCG@3 +0.001 [−0.001, +0.002]. The collaborative tokens add nothing clear. With seeds 11, 22, 33 the difference was +0.002, and with seeds 11…111 it was +0.005. **The gain comes from content features plus the history term, not from collaborative filtering.**
- Against its own tie-expected score: +0.002. The hash tie-break helps slightly. On 9.0% of queries a tied pair straddles the top-3 boundary.

Segments (nDCG@3, primary against best baseline):
- Chosen discipline in history, 4,062 queries: 0.196 against 0.174.
- Chosen discipline not in history, 2,145 queries: 0.064 against 0.011.
- One earlier course, 2,817 queries: 0.136 against 0.106.
- Two or more, 3,390 queries: 0.162 against 0.127.
- A chosen course launched before q, 605 queries: 0.113 against 0.088.

Composition of the top 3: 100% new launches for both. 70% in a history discipline for the primary, 90% for the rule, 32% for the leaky oracle.

Throughput: fit 9.7 s for the primary (inner selection plus refit, nine seeds, one thread). Scoring runs at about 13,000 queries a second. The full dev run with five variants and all baselines takes about 65 s.

## What holdout should decide

- **Holdout is 2015 Q2 and Q3, rolling origin.** At Q2 the model refits on 2014 Q2 to 2015 Q1, with 2015 Q1 as the inner validation quarter. If the higher history share in 2015 persists, the adaptive `hybrid_blend` may choose β > 0 on its own there; it is reported as a secondary variant.
- **Guard.** `--split holdout` refuses to run without `--confirm-holdout`. It refuses `--max-queries` and `--seeds`. It also refuses unless `.local/challenger/results/` holds an official dev run with the same challenger code, config, replay code and LightFM build hashes. Official holdout runs are appended to `.local/challenger/holdout_runs.log`.
- **To freeze:** do not edit `evals/challenger/*.py` or `config.json` after the dev run you rely on. Any edit changes the hash and forces a new dev run.

## Disclosures and limits

- **Holdout-quarter descriptives were seen once.** While profiling the data before writing any model code, one script printed descriptive counts for 2014 Q2 to 2015 Q3. It covered query counts, the share of chosen courses launching that quarter, and the share whose (discipline, length, requirement flags) had appeared before. For 2015 Q2 it showed 6,854 queries and 93.8% launches. For 2015 Q3 it showed 5,012 queries and 81.7% launches. No method was scored on those quarters, and no design choice used them. The repeated-signature feature was considered and dropped because 116 of 157 signatures occur once.
- **β = 1 and the switch to nine seeds were chosen after dev results.** The dev gain of +0.033 is optimistic, and only holdout can confirm it.
- **The quarter shift is the main risk.** Learned weights fitted on 2014 underweighted the 2015 history pattern. The fixed β is a bet that this pattern lasts.
- **The collaborative part adds nothing clear.** Calling this "collaborative filtering" in any summary would overstate it. It is a content-feature ranking model with a history term.
- **Proxies from the replay protocol apply:** a choice is a registration; quarters are coarse; discipline is the only content label (10 values); availability follows the official schedule. Data comes from one US open-course platform in 2014–15, and only repeat learners qualify. Agreement with past registrations is not learning benefit.
- **The `rule_soft_history_discpop` bar-raiser** was added after dev results, and only one soft form was tried. A better hand-tuned rule might close part of the gap.
- **No product comparison in the official run.** `--with-product` adds `learning.recommend` under history only and records its hash. It was not used here.

## Files

- `config.json`: frozen hyperparameters, variants, grids, seeds, library pin and decision rule.
- `setup_lightfm.py`: pinned, checksum-verified local build.
- `features.py`: truncated view, prior-only counts, tokens, vocabulary, training blocks and masked interactions.
- `model.py`: pinned import, training, inner selection, ensemble scoring, history term, tie groups and the tie-expected metric.
- `run.py`: CLI, bar-raiser, segments, top-3 composition, paired bootstrap, decision and holdout guard.
- `tests/test_challenger.py`: 23 tests on synthetic data. They cover prior-only features, no user-ID tokens, cold items, the zero mask, future invariance (every event from q onward is redrawn and rankings must not change), training quarters before q, tie maths against brute force, determinism across hash seeds, throughput, the CLI guards, aggregate-only output and isolation from the product. The leakage and determinism tests were mutation-checked: each fails when its bug is reintroduced.
- Results: `.local/challenger/results/`, aggregate JSON only. `dev-2026-12-18T105443+0000.json` is the v2 official run; `stability-*.json` are non-official seed checks; `superseded/` holds the pre-fix runs.
