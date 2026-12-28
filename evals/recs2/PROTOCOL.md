# Cohort signals in the course ranker: protocol `recs2-v1`

Internal, developer-only. Started 21 Dec 2026. Sections 1 to 6 were written **before any tuning run and before any unseen case was scored**. Section 7 (freeze record) is filled in after tuning and before the unseen runs. Amendments are dated at the end.

## 1. Question

Can the product ranker, given the cohort `signals` a catalogue may carry, beat every simple reference rule on data it was not tuned on? Three datasets, three references:

| Dataset | Reference it lost to | Unseen data available here |
|---|---|---|
| Simulated learners ([recs](../recs/PROTOCOL.md), [ranking](../profiles/RANKING.md)) | population reference, nDCG@3 .3834 against .3702 | yes: new seeds |
| OULAD next item ([nextcourse](../nextcourse/PROTOCOL.md)) | six controls and `peer_next` | partly: dev runs held out by rule below. The 2014J final split stays sealed for the owner |
| Canvas Network registrations ([replay](../replay/PROTOCOL.md)) | prior subject + new opening rule | no: the holdout is spent. Development quarter only |

A hit is agreement with a past or simulated choice. Nothing here measures learning.

## 2. What changes in the product

A new module `learning/cohort.py` sits in front of `learning/routing.py`. `learning/recommend.py`, `learning/suggestions.py` and `learning/routing.py` do not change, so their frozen hashes stay valid.

- If no catalogue entry carries a usable `signals` dict, it returns `routing.recommend(...)` unchanged. Rankings are byte-identical.
- If signals are present, it scores the same eligible pool (`routing._visible`, then `suggestions._candidates`) and adds cohort terms to the existing score. Hidden, unavailable, enrolled, fully known and unreachable courses stay out because the pool is unchanged.
- Signals used: `learners`, `recent_learners`, `planned_week` (through `newly_available`) and `related`, as described in [nextcourse/README.md](../nextcourse/README.md). The learner's own input is the same recent distinct lessons the product already uses. Seeks, speed, pauses and replays add nothing beyond that.
- One frozen set of weights serves all three datasets. No dataset detector. Any behaviour that depends on context must be computed from the contract inputs.
- Each cohort-driven pick gets a one-line reason that states the count a learner could check.

## 3. OULAD: hold-out rule (fixed now)

The 15 dev runs are split by presentation, before any of my rankers has been scored on any of them:

- **Tune:** the nine 2013 runs: AAA-2013J, BBB-2013B, BBB-2013J, DDD-2013B, DDD-2013J, EEE-2013J, FFF-2013B, FFF-2013J, GGG-2013J.
- **Held out, scored once after the freeze:** the six 2014B runs: BBB-2014B, CCC-2014B, DDD-2014B, EEE-2014B, FFF-2014B, GGG-2014B. They start later than every tuning run, and module CCC appears only here.
- **Never run:** `--split final`, `--confirm-holdout`.

Rule: presentation code ends in `2014B` → held out. Cases, cutoffs, candidates, metrics and the student-grouped bootstrap (1,000 draws, seed 20261218) are the unchanged nextcourse harness. I call `evals.nextcourse.run.evaluate(split="dev", limit_runs=...)`.

Disclosure: before writing this I read the published dev aggregates in nextcourse/README.md and the pacing study ([pacing/README.md](../pacing/README.md), `development.json`). Those include 2014B and final-split scores of *other* methods: recent demand .4271 on 2014B and .4279 on final, `peer_next` .4325 and .4466, a fitted tree model with personal features .4663 and .4848. No ranker of mine had been scored anywhere. `peer_next` weights were chosen with all dev runs in view (its stage 1 grid), so the held-out comparison favours the reference, not my ranker.

Compared on the held-out runs: my ranker against `random_expected`, `popularity`, `recent_trend`, `type_affinity`, `item_item`, `schedule`, `product` (unchanged `learning.recommend`) and `peer_next`. Primary metric nDCG@3, secondary hit@3. Paired differences against the best control and against `peer_next` from the same bootstrap draws. Negative control: signals shuffled across items within a case.

## 4. Simulated learners

- **Signals, fair by construction.** For each target learner, signals come only from the *other* learners' observed `state["enrolled"]` lists in the same catalogue. No learner's held-out `future` is read, and the target learner's own history is left out (leave one out).
  - `learners`: other learners with the course in their history.
  - `recent_learners`: other learners whose latest course it is.
  - `related`: up to 20 courses ranked by cosine co-enrolment over the other learners' histories.
  - `planned_week`: none. The simulator has no calendar.
- **Tune:** the existing 540 development profiles (world seed 20261218, learner seed 1218001).
- **Unseen, scored once after the freeze:** 12 new catalogues with 216 learners each (24 per cohort, nine cohorts), 2,592 learners. World seeds **21122100 to 21122111**, learner seeds **22122100 to 22122111**. Shapes cycle as in RANKING.md: 6, 8, 10 areas with 22, 30, 38 courses and 0.10, 0.18, 0.26 cross-area prerequisite chance; odd-numbered catalogues use 15% higher choice noise. Seeds already used and therefore excluded: world 7, 90417, 20261218, 18122060–18122071; learner 8, 90418, 1218001, 19122060–19122071 (splits.py, RANKING.md, rank.py). The recs holdout (90417/90418) is never built.
- **Systems:** mine (`learning.cohort.recommend` on the catalogue with signals), previous (`learning.routing.recommend`, no signals), population reference (`baselines.make_rec_hybrid(observed_counts(learners))`, unchanged), mine without activity, mine without stated interests, mine with signals shuffled across courses (negative control), and cohort counts alone (popularity).
- **Metrics:** nDCG@3 and hit@3 per catalogue, then the mean over catalogues. Paired differences resample whole catalogues, 10,000 draws, seed 211226. Also interest coverage as in rank.py.
- **Hard violations**, checked with `evals.recs.rules` as rank.py does: duplicate, unknown, enrolled, unavailable, already-known course, no reachable new lesson, hidden pick returned, nondeterminism, input mutation, change under seek spam. Plans: `routing.plan` for every context, checked by `rules.check_plan` (prerequisite order, budget, rewatch). **Zero is required** for mine.

## 5. Canvas Network (development quarter only)

Replays 2015 Q1 only (6,207 already-seen queries). Signals per query quarter q come from registrations strictly before q: `learners` (all earlier), `recent_learners` (quarter q−1), `related` (co-registration cosine), `newly_available` (course opens at q; catalogue metadata known in advance). Compared with every replay baseline and the stored product arms. The holdout quarters are never loaded. Because this quarter was already used for development, its number is labelled development, not unseen. To get one cleaner figure, users are split by `sha256("recs2-v1|" + user)`: even first hex digit → tune half, odd → check half, scored once after the freeze. The courses are shared by both halves, so this checks learners, not catalogues.

## 6. Tuning, freeze and stop rule

- Tune on: OULAD 2013 runs, the 540 simulated development profiles, the Canvas tune half. A small grid of round weights, selected by the mean of the three development margins over each dataset's best simple reference, subject to no development margin being made negative when a setting with all three positive exists.
- No fitted model. No coefficients learned by regression. Weights are a handful of round numbers in `learning/cohort.py`.
- **Freeze:** when tuning stops, record the SHA-256 of `learning/cohort.py` and of the scripts in this folder in section 7. Only then run the unseen sets, each **once**: OULAD 2014B, the 12 new catalogues, the Canvas check half.
- **Stop rule:** one unseen run per dataset. No re-tuning after seeing an unseen number. If the ranker loses on unseen data, report the loss.
- **Claim rule:** "beats" needs a positive paired difference whose 95% interval excludes zero, on unseen data, with zero hard violations. A positive mean with an interval that includes zero is reported as "not shown".
- Outputs: `README.md` and JSON files with aggregates only. No per-learner rows.

## 7. Freeze record

Frozen 2026-12-20T21:12:12Z, after the development runs in section 6 and amendments A1 to A4, before any unseen case was scored. Full hashes are in [freeze.json](freeze.json).

Weights: trust 0.4, calm 4.0, settled 0.25, near 3.0, fade 0.85.

Development scores at the freeze (nDCG@3): OULAD 2013 runs .4629 (peer_next .4407, recent_trend .4372), simulated development profiles .4221 (population reference .4000, previous ranker .4046), Canvas tune half .1175 (prior subject + new opening rule .1155, app with opening dates .1175).

| File | SHA-256 |
|---|---|
| `learning/cohort.py` | `a6eaae7e18a25502…` |
| `learning/routing.py` | `aa4a36c1d15cea03…` |
| `learning/suggestions.py` | `88b4fe5d1d47e570…` |
| `learning/recommend.py` | `01108c5473daef3c…` |
| `evals/recs2/signals.py` | `0f4b914d69db15ee…` |
| `evals/recs2/controls.py` | `427c42cba4d5272e…` |
| `evals/recs2/tune.py` | `6c74b549994c2999…` |
| `evals/recs2/oulad.py` | `6723abf3d046af67…` |
| `evals/recs2/sim.py` | `9571b96f95d35c5b…` |
| `evals/recs2/canvas.py` | `4791bdca76fac6d1…` |
| `evals/recs2/tuning.json` | `aa2d130ea005f6f2…` |
| `evals/recs2/tuning-stage1.json` | `543e529bd7d350a1…` |

Unseen runs, one each, in this order:

```sh
python3 -m evals.recs2.oulad heldout --out evals/recs2/oulad-heldout.json
python3 -m evals.recs2.sim assess --out evals/recs2/sim-new.json
python3 -m evals.recs2.canvas check --out evals/recs2/canvas-check.json
```

## Amendments

All four were written on 21 Dec 2026 after development runs and **before the freeze and before any unseen case was scored**.

- **A1. Blend, not sum.** Section 2 says signals "add cohort terms to the existing score". On development data one additive weight could not serve both regimes: the OULAD tuning runs needed the cohort term about 20 times stronger than the simulated profiles tolerate. The ranker now averages two views as probabilities: the personal view (softmax of the existing score) and the cohort view (softmax of a cohort pull). A flat cohort view changes little, a sharp one can lead. The pool, the reasons and the no-signal path are as in section 2. With trust 0 the blend returns the existing scores (tested).
- **A2. Coverage rule, found on the Canvas tune half.** 94% of the tune-half targets (5,615 of 5,979) are courses that open in the query quarter and have no earlier registration. A first blend ranked old, much-registered courses above them and fell from .1175 to .0509 nDCG@3. Rule added: a newly available course with no record has no cohort opinion (it gets the average), and the cohort's trust is multiplied by the squared share of the pool that has a record. On the OULAD tuning runs this changed nothing (.4576 both ways; such launches are 831 of about 2.1 million candidate rows). The alternative of treating every zero-count course as unrecorded cost .022 there and was rejected.
- **A3. Two tuning stages.** Stage 1 ([tuning-stage1.json](tuning-stage1.json), 144 settings: trust .2–.5, calm 2–6, settled 0–.5, near 0–1.5) used unweighted membership in a related list. Its best mean margin (.0129) sat on two grid edges. A check outside the grid showed `settled` .75 loses .03 on the OULAD tuning runs, so .5 is next to a cliff and `settled` is fixed at .25. Stage 2 ([tuning.json](tuning.json), 36 settings: trust .3–.5, calm 4–8, near 2–6) weights a related list by rank (each step down counts 15% less), which raised both OULAD (.4586 to .4629) and the simulated profiles (.4142 to .4221) at matching settings.
- **A4. Selection.** The section 6 rule picks trust .3, calm 8, near 3 (mean margin .0173). That setting is on the calm edge, and its neighbour at trust .4 falls below the Canvas reference. I use a stricter rule: a setting is eligible only if every one-step neighbour in the stage 2 grid stays above all three references. Four eligible settings lie within .0003 of each other (.0166 to .0169). I take the one that is interior in trust and near: **trust .4, calm 4, settled .25, near 3, fade .85**. Development scores: OULAD tuning runs .4629, simulated profiles .4221, Canvas tune half .1175. This is a judgement call on development data and costs .0007 of mean development margin against the section 6 rule.

## Outcome

The three unseen runs were each executed once on 20 Dec 2026 between 21:12 and 21:15 UTC (21 Dec local time), in the order above, with the frozen files. Nothing was retuned afterwards. Results and the one exploratory follow-up are in [README.md](README.md).
