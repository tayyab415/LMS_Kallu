# Cohort signals in the course ranker (internal)

Internal, 21 Dec 2026. Read [PROTOCOL.md](PROTOCOL.md) first: the hold-out rule, the new seeds and the stop rule were written before tuning, and the freeze record before any unseen run. Nothing here ships except [learning/cohort.py](../../learning/cohort.py). The learner app never imports this folder.

Every number below is agreement with a past or simulated choice. None of it measures learning.

## Result in one table

| Dataset, unseen part | Cohort ranker | Best simple reference | Paired difference, 95% interval | Verdict |
|---|---:|---:|---|---|
| OULAD, six held-out 2014B runs, 5,439 cases | nDCG@3 .4486, hit@3 66.8% | `peer_next` .4325, 64.6% | +.0161 (+.0111 to +.0213) | **beats every control and `peer_next`** |
| Simulated learners, 12 new catalogues, 2,592 learners | .3908, 72.3% | population reference .3927, 72.6% | −.0019 (−.0148 to +.0114) | **not shown**: a tie. Beats the previous ranker |
| Canvas Network, development quarter, check half, 3,127 queries | .1214, 20.2% | prior subject + new opening .1196, 19.8% | +.0018 (.0000 to +.0036) | **not shown**: no unseen Canvas data, and the signals changed nothing |

One frozen set of weights produced all three rows: trust .4, calm 4, settled .25, near 3, fade .85.

## What changed in the product

`learning/cohort.py` is a new entry point in front of `learning/routing.py`. `recommend.py`, `suggestions.py` and `routing.py` are byte-identical, so their frozen hashes still hold. `learning/learner.py` now imports `recommend` and `reason` from `cohort`.

- **No signals, no change.** If no catalogue entry carries a usable `signals` dict, the call goes to `routing.recommend`. Neither the six local courses nor the two lecture courses supply these counts.
- **Same pool.** With signals, the ranker scores the same eligible courses as before. Hidden, unavailable, enrolled, fully known and unreachable courses stay out.
- **Two views, averaged.** The personal view is the existing score turned into shares. The cohort view is built from `recent_learners`, `learners` and `related`. A course must be likely under one of them. A flat cohort view changes little. A sharp one, as when most of a class opened the same page this week, can lead.
- **The learner's own part** is the recent distinct lessons the ranker already used, then earlier enrolments. Seeks, pauses, speed and replays add nothing. Opting out of activity removes it here too.
- **New openings.** A newly available course with no record gets the cohort's average, and the cohort's say shrinks with the squared share of the pool that has a record.
- **Reasons.** When the cohort view carried a pick, the reason states a fact the learner can check: "37 other learners opened this recently." or "Often opened by learners who also opened Gear." Otherwise the usual reason stays.

## OULAD next item

Unchanged [nextcourse](../nextcourse/PROTOCOL.md) cases, candidates, metrics and student-grouped bootstrap (1,000 draws). Only `--split dev` data was loaded. The 2014J final split was never run and stays sealed for the owner.

Split fixed before tuning: tune on the nine 2013 runs, hold out the six 2014B runs, score them once after the freeze.

| Method | Tuning runs (8,428 cases) | Held-out 2014B (5,439 cases, 3,112 learners) | 95% interval | hit@3 | hits |
|---|---:|---:|---|---:|---:|
| **cohort ranker** | .4629 | **.4486** | .4378–.4588 | 66.8% | 3,632 |
| `peer_next` (tuned earlier with all dev runs in view) | .4407 | .4325 | .4213–.4430 | 64.6% | 3,512 |
| recent_trend | .4372 | .4271 | .4156–.4374 | 63.7% | 3,467 |
| schedule | .3848 | .3895 | .3779–.4007 | 57.4% | 3,122 |
| item_item | .1567 | .1768 | .1678–.1849 | 31.4% | 1,709 |
| type_affinity | .1276 | .1241 | .1169–.1314 | 23.9% | 1,298 |
| popularity | .1072 | .1120 | .1049–.1190 | 21.7% | 1,178 |
| product, unchanged `learning.recommend` | .0554 | .0710 | .0658–.0758 | 14.4% | 781 |
| random, exact expectation | .0196 | .0243 | .0237–.0249 | 5.8% | — |
| cohort ranker, signals shuffled across items | .0150 | .0219 | .0192–.0247 | 4.9% | 267 |

Paired nDCG@3 on the held-out runs, cohort ranker minus each method, same draws:

- `peer_next`: +.0161 (+.0111 to +.0213). hit@3 +2.2 points (+1.5 to +2.9).
- recent_trend: +.0215 (+.0164 to +.0265). hit@3 +3.0 points (+2.2 to +3.9).
- schedule +.0592, item_item +.2719, type_affinity +.3245, popularity +.3366, product +.3776. Every interval excludes zero.
- It leads in all six held-out modules, including CCC, which has no tuning run (.362 against .348 and .337).
- No exceptions and no invalid slots. With signals shuffled the score falls to chance, so the gain depends on signals being attached to the right items.

Files: [oulad-tune.json](oulad-tune.json), [oulad-heldout.json](oulad-heldout.json).

Limits. An item is a page, not a course. The held-out runs come from the same dev split whose published aggregates I had read (PROTOCOL section 3), and from the same modules as the tuning runs except CCC. A fitted tree model with 45 features scored .4663 on these runs in the [pacing study](../pacing/README.md), so this hand-set rule is not the ceiling. The final-split number does not exist yet.

## Simulated learners

Signals for each learner come from the *other* learners' observed histories in the same catalogue ([signals.py](signals.py)): how many have the course in their history, how many have it as their latest course, and which courses the same learners took. The learner's own history is left out. No held-out future is read. The population reference gets its enrolment counts from the same histories.

Tuned on the 540 development profiles. Then 12 catalogues that had never been built: world seeds 21122100–21122111, learner seeds 22122100–22122111, 216 learners each. No course ID, learner ID or non-empty state overlaps earlier samples (145 empty cold-start states repeat, as they must).

| System | nDCG@3 | hit@3 | Interests covered | Dev profiles nDCG@3 |
|---|---:|---:|---:|---:|
| **Cohort ranker** | **.3908** | 72.3% | 63.9% | .4221 |
| Previous ranker (`routing.recommend`, no signals) | .3752 | 70.5% | 71.8% | .4046 |
| Population reference (`make_rec_hybrid`) | .3927 | 72.6% | 67.9% | .4000 |
| Cohort ranker without activity | .3825 | 71.5% | 68.9% | .4136 |
| Cohort ranker without stated interests | .3839 | 71.5% | 33.4% | .4148 |
| Cohort ranker, signals shuffled across courses | .3478 | 68.6% | 60.7% | .3680 |
| Enrolment counts alone | .1418 | 39.8% | 19.3% | .1424 |

Paired over whole catalogues (10,000 draws, seed 211226), cohort ranker minus each system:

| Against | nDCG@3 | 95% interval | Catalogues won | hit@3 | 95% interval |
|---|---:|---|---:|---:|---|
| Previous ranker | +.0156 | +.0093 to +.0216 | 11 of 12 | +1.9 pts | +0.7 to +3.0 |
| Population reference | −.0019 | −.0148 to +.0114 | 5 of 12 | −0.3 pts | −2.3 to +1.7 |
| Without activity | +.0083 | +.0054 to +.0114 | 12 of 12 | +0.8 pts | +0.1 to +1.7 |
| Without stated interests | +.0069 | +.0030 to +.0107 | 10 of 12 | +0.8 pts | −0.2 to +1.8 |
| Signals shuffled | +.0429 | +.0321 to +.0530 | 12 of 12 | +3.7 pts | +1.9 to +5.4 |
| Counts alone | +.2490 | +.2274 to +.2703 | 12 of 12 | +32.5 pts | +27.8 to +37.4 |

**Hard violations: zero** for the cohort ranker and its ablations, over 2,592 rankings and 5,970 plans. Checked: duplicate, unknown, enrolled, unavailable, already-known course, no reachable new lesson, hidden pick returned, nondeterminism, input mutation, change under seek spam, a ranking that differs from the previous ranker when signals are absent, and for plans prerequisite order, budget and rewatch. The population reference was flagged 1,722 times for a course with no reachable new lesson and 25 times for a fully known course. It is not held to the app's rules.

**Reading.** The gap to the population reference closed from −.0132 in the [19 Dec comparison](../profiles/README.md) to −.0019, a tie. It is not a win. The cost is interest coverage: 63.9% against 71.8% for the previous ranker.

**Why a tie (exploratory, [posthoc.json](posthoc.json), computed after the single run, nothing retuned).** 24.1% of the simulated future, weighted by gain, lies in courses the app refuses to suggest because the learner has no lesson they can start or already knows the course. The reference may suggest those. Held to the app's pool, the reference scores .3628 and the cohort ranker leads by +.0279 (+.0183 to +.0356, 11 of 12). So the remaining gap is the price of the eligibility rule, which the brief says must not be traded away. The reference still does better for cold starts inside the pool (.257 against .219), where the app has the least to go on.

Files: [sim-dev.json](sim-dev.json), [sim-new.json](sim-new.json).

## Canvas Network, development quarter only

Only 2015 Q1 was built. The spent holdout quarters were never loaded. Signals at the query quarter come from earlier registrations: all earlier, previous quarter, co-registration, plus the opening flag the catalogue knows in advance. Users were split by hash into a tune half and a check half before tuning.

| Method | Tune half (3,080) nDCG@3 | Check half (3,127) nDCG@3 | 95% interval | hit@3 | hits |
|---|---:|---:|---|---:|---:|
| Cohort ranker, with opening dates | .1175 | .1214 | .1130–.1316 | 20.2% | 633 |
| App ranker, with opening dates, no signals | .1175 | .1214 | .1130–.1316 | 20.2% | 633 |
| Prior subject + new opening rule | .1155 | .1196 | .1111–.1295 | 19.8% | 620 |
| Product, history only | .0972 | .0974 | .0899–.1066 | 16.4% | 513 |
| Random expectation | .0446 | .0444 | .0434–.0456 | 8.8% | — |
| Popularity | .0157 | .0143 | .0115–.0173 | 3.3% | 104 |
| Cohort ranker, **no** opening dates | .0101 | .0133 | .0101–.0166 | 2.8% | 87 |

- The cohort ranker returned the same lists as the app ranker without signals on the check half (paired difference exactly 0). Cohort signals added nothing here.
- Why: 94% of tune-half targets (5,615 of 5,979) are courses that open in the query quarter with no earlier registration. No count exists for them.
- Against the rule the difference is +.0018 (.0000 to +.0036). This is the already-used development quarter, and the same narrow lead reversed on the spent holdout in the [earlier report](../../reports/learner-evaluation.md) (.107 against .149). **Nothing here shows the ranker beats that rule on unseen Canvas data, and nothing can until new data exists.**
- **A failure to know about.** If a catalogue supplies old registration counts but no opening dates, the cohort ranker follows the counts and drops to .0133, far below the product on history alone (.0974). Counts from earlier terms are not a live cohort. Pass `signals` only for a cohort on a shared calendar, or together with `newly_available`.

Files: [canvas-tune.json](canvas-tune.json), [canvas-check.json](canvas-check.json).

## What was tried and dropped (development data only)

- **Adding cohort terms to the score.** One weight could not serve both regimes: OULAD needed the cohort term about 20 times stronger than the simulated profiles tolerate. Replaced by the blend (PROTOCOL A1).
- **Related courses in the forward direction** (a course appears in the related lists of my recent courses): +.003 at best on the OULAD tuning runs, against +.006 for the reverse direction that was kept.
- **A bonus for newly available items on OULAD**: every positive weight lowered the score (−.003 to −.014).
- **A hazard-style score** (recent openers over learners who have not opened yet): .396, below recent_trend at .437.
- **Treating every zero-count course as having no record**: protected Canvas without dates but cost .022 on OULAD (PROTOCOL A2).
- **`settled` .5**: best on the stage 1 grid, but .75 loses .03, so it sits next to a cliff. Fixed at .25 (A3).
- Not repeated: neural knowledge models, a fitted regression or tree model, another learner's stated interests as a method.

## Reproduce

Run from the repo root, one at a time, one thread. The OULAD cache (`.local/nextcourse/`) and the Canvas file (`.local/replay/raw/`) must already exist; no command here uses the network.

```sh
python3 -m pytest tests/test_cohort.py tests/test_suggestions.py tests/test_nextcourse.py -q
python3 -m evals.profiles.rank verify          # frozen 19 Dec comparison still reproduces
python3 -m evals.profiles.replay_routing       # 2,592 rankings and 5,976 plans unchanged
python3 -m evals.profiles.registrations        # Canvas development replay unchanged

python3 -m evals.recs2.tune cache              # development caches, about 90 s
python3 -m evals.recs2.tune grid               # stage 2 grid -> tuning.json, about 3 min
python3 -m evals.recs2.oulad tune --out NEW.json       # 2013 runs, several minutes
python3 -m evals.recs2.sim dev
python3 -m evals.recs2.canvas tune

# Unseen runs. Each was run once on 21 Dec 2026 after the freeze. Rerunning them
# reproduces the stored files; it is no longer a first look.
python3 -m evals.recs2.oulad heldout --out NEW.json    # several minutes
python3 -m evals.recs2.sim assess --out NEW.json       # about 2 min
python3 -m evals.recs2.canvas check --out NEW.json
python3 -m evals.recs2.posthoc                         # exploratory
```

Never run `python3 -m evals.nextcourse.run --split final` or pass `--confirm-holdout`. That run is the owner's. To score this ranker there: `python3 -m evals.nextcourse.run --split final --confirm-holdout --candidate learning.cohort`.

## Not verified

- No final-split OULAD number and no unseen Canvas number.
- The simulator is a constructed world. Its seven choice processes are assumptions.
- No real catalogue with a live cohort has been tried. The app's own catalogue has no signals, so this code path does not run in the demo today.
- The reason sentences were checked by unit tests for truth against the signals, not read by learners.
