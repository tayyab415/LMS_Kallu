# Next-item replay on OULAD: protocol `nextcourse-v1`

Internal, developer-only. Written on 18 Dec 2026 **before any method was scored**. Only the dev-split shape had been profiled: item counts, eligible learners per cutoff and targets per learner. The final split (2014J) was cached in a separate file and has not been profiled, loaded or scored.

## Question

Given only what a learner and their cohort did before a cutoff, does a ranker put an item the learner went on to open for the first time in the next 7 days in its top 3?

This is a **proxy**. An OULAD "item" is one page, resource, quiz, forum or similar object in one run of one Open University module. It is not a course. The local product recommends whole courses. A hit measures agreement with what learners opened next. It is not evidence of learning, completion or benefit.

## Data

Open University Learning Analytics Dataset (OULAD). Kuzilek, Hlosta and Zdrahal, *Scientific Data* 4:170171 (2017), https://doi.org/10.1038/sdata.2017.171. UCI ML Repository id 349, https://doi.org/10.24432/C5KK69. Licence CC BY 4.0, stated in the paper and in the UCI licence field and checked on 18 Dec 2026. Anonymised integer student IDs. No names. The archive SHA-256 is pinned in `fetch.py`.

Fields used: `vle.csv` (item ID, module run, activity type, planned week), `studentVle.csv` (student, item, day, clicks), `studentRegistration.csv` (registration and withdrawal day), `courses.csv` (run length). `studentInfo.csv` (demographics) and assessment scores are never read.

## Splits (fixed)

| Split | Module runs | Use |
|---|---|---|
| dev | all 2013B, 2013J and 2014B runs (15) | profiling, debugging, all tuning |
| final | all 2014J runs (7) | one scored run per frozen method, only with `--confirm-holdout` |

The final runs start in October 2014, after every dev run. Item IDs are unique to one run, so no item is shared across splits. A student can appear in both splits. Their final-split cases use only events from that 2014J run.

## Cases

- **Cutoffs:** days c = 14, 28, …, 224 from the run's start (16 cutoffs).
- **Eligible learner at (run, c):** registered on or before c, not withdrawn on or before c, at least one click before c, and at least one target in the window.
- **Target:** an item whose first click by this learner falls on a day in [c, c+7).
- **Sample:** for each (run, c), the first 60 eligible learners when sorted by `sha1("nextcourse-v1:{run}:{c}:{student}")`. This rule is identical for both splits.
- **History (observed only):** all events of this run with day < c. The learner's history is their own events with day < c. Cohort signals use every registered learner's events with day < c. No same-day or later event enters any input.

## Candidate set (common to every method)

Every item in the run, minus items the learner has already opened, minus items whose planned `week_from` is later than the target week (week = floor(c/7)). Items without a planned week count as available. That is the only availability information in the data. Items opened before c are marked `enrolled`. A ranked ID outside the candidate set, or a duplicate, uses a slot and scores zero.

## Methods

All methods receive the same candidate set and the same pre-cutoff events.

Controls:
1. **random**: exact expectation, no sampling.
2. **popularity**: distinct learners who opened the item before c.
3. **recent trend**: distinct learners who opened it in [c−7, c).
4. **type affinity**: the learner's share of past opens in the item's activity type. Popularity breaks ties.
5. **item-item**: cosine co-occurrence between the candidate and the learner's 10 most recent distinct items, computed over learners' pre-c item sets. Recent trend breaks ties.
6. **schedule**: planned week equals the target week first, then recent trend.

Product and candidates (through the contract in README.md):
7. **product**: `learning.recommend.recommend(catalog, state, k=3)`, unchanged. Its sha256 is recorded.
8. **candidate**: `evals.nextcourse.candidates.peer_next`, a contract-only ranker meant to generalise to the local catalogue. Its weights are tuned on dev only and frozen before the final run.
9. Any `--candidate dotted.module` exposing `recommend(catalog, state, k=3)`.

Reference only, never a baseline: **leaky oracle**, which ranks by distinct learners opening each item inside the target window. It shows the ceiling for cohort-popularity signals and is labelled LEAKY.

Negative controls for the tuned candidate, dev only:
- **signals shuffled**: the cohort signal blocks are permuted across catalogue items within the case. Expected to fall towards the type-affinity control.
- **other learner**: the activity sequence of a different sampled learner from the same (run, c) replaces this learner's. The learner's own opened set stays, so candidates and targets are unchanged. This measures how much the personal sequence contributes.

## Metrics

- Primary: **nDCG@3** with binary relevance; IDCG uses min(|targets|, 3).
- Secondary: hit@3 (one or more targets in the top 3), recall@3 and **coverage**: the share of distinct (run, item) candidates that appear in one or more top-3 lists.
- Uncertainty: 95% percentile intervals from 1,000 bootstrap resamples **grouped by student ID**, seed 20261218. Paired differences against the product and the best control use the same draws.
- Also reported: cases, learners, mean candidates and mean targets, product exceptions, invalid IDs, and a breakdown by module.

## Tuning and freezing

- Tuning runs on dev only. Grid and selection rule: maximise dev nDCG@3 over a grid of four candidate weights, fixed in `candidates/peer_next.py` (`GRID`). Report before (default weights) and after (selected weights) on dev. The dev score after selection is optimistic.
- `python -m evals.nextcourse.run --freeze` writes `FREEZE.json` with the SHA-256 of this protocol, the harness code, the candidate module and its config. A final run refuses to start if any frozen hash differs. It also appends one line per run to `.local/nextcourse/final-runs.log`.
- The final split is run by Tayyab with `--confirm-holdout`, not by the implementing agent.

## Amendments

- **A1 (18 Dec 2026, after a one-run dev smoke test on EEE-2014B, before any full dev run or tuning).** The first "other learner" control swapped the whole state, including the opened set. It then recommended items this learner had already opened, which confounds personalisation with invalid slots. It now swaps only the activity sequence. Cases whose new opens all fall outside the candidate set (planned for a later week) are dropped. The original text implied this but did not say it.

- **A2 (18 Dec 2026, after the full dev run before tuning and the stage 1 grid; final still unopened).** Stage 1 (81 combinations, all dev) selected trend 2.0, related 0.5, schedule 0, type 0. That is on the grid edge, at dev nDCG@3 0.4291, below the recent-trend control at 0.4332. Stage 2 searches `GRID2` (72 combinations: trend 2/4/8, related 0/0.25/0.5, schedule 0/0.25, type 0/0.25, popularity 0/0.25). It selects on the 2013B and 2013J dev runs only and reports the 2014B dev runs as an inner check. The stage 2 selection is frozen. Both stages are reported.

## Known limits

- An item is a page-level object, not a course. Activity type (20 values) and planned week are the only content labels. Items have no titles or topics.
- One UK distance-learning university, 2013–2014. Choices are strongly shaped by the module's study calendar, so cohort-trend controls are expected to be strong.
- First opens include incidental clicks. Repeat visits are not targets.
- Conditioning on one or more targets in the window excludes learners who went quiet.
- 60 learners per (run, c) caps the size, and cases from one learner are correlated. The grouped bootstrap accounts for this.
