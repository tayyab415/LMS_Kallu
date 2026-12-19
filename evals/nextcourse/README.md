# Next-item replay on OULAD (developer-only)

Internal. This tests recommendation rankers on a second real dataset, after the spent Canvas registration holdout. Nothing here ships in the app, and the product never imports this folder. Read [PROTOCOL.md](PROTOCOL.md) first. It was written before scoring.

**What it measures.** For a learner at a cutoff day in a module run, does the ranker's top 3 contain an item they opened for the first time in the next 7 days? An item is one page, resource, quiz or forum in one Open University module run. **It is a proxy for course choice, not a course choice.** A hit is agreement with what learners opened next. It says nothing about learning gains.

## Data and rights

- **Source:** Open University Learning Analytics Dataset. Kuzilek, Hlosta and Zdrahal, *Scientific Data* 4:170171 (2017), https://doi.org/10.1038/sdata.2017.171. Copy from UCI ML Repository id 349, https://doi.org/10.24432/C5KK69.
- **Licence:** CC BY 4.0. The paper says "freely available … under a CC-BY 4.0 license". The UCI licence field reads "Creative Commons Attribution 4.0 International". Both checked on 18 Dec 2026. Attribution: *Kuzilek J., Hlosta M., Zdrahal Z., The Open University.*
- **Privacy:** anonymised integer student IDs, no names. The paper states the data cannot be linked to individual students. Demographics and assessment scores are never read. Results hold aggregates only.
- **Archive:** `oulad-uci-349.zip`, 46,748,244 bytes, SHA-256 `f2ed1902616c1fe8d2824d872c0b7d2d72be435bf0124d077044fe4be2c6d3e4` (pinned in `fetch.py`). Provenance is in `.local/nextcourse/raw/provenance.json`.
- **Local footprint:** about 60 MB in `.local/nextcourse/` (git-ignored, capped at 220 MB). The 454 MB click log is streamed from the zip and never extracted. Nothing is uploaded.

**Rejected after checking primary sources, 18 Dec 2026**
- [EdNet](https://github.com/riiid/ednet): CC BY-NC 4.0 (README), and too large.
- [MOOCCubeX](https://github.com/THU-KEG/MOOCCubeX): the repository is GPL-3.0 and the user profile file alone is 770 MB. The README gives no separate data licence.
- [XES3G5M](https://github.com/ai4ed/XES3G5M): MIT code, but the data is on Google Drive behind an unstated licence ("you agree to the license when you download").
- HarvardX Person-Course AY2013: community norms, not an open licence (see `evals/replay/README.md`).
- Canvas Network: already spent as a holdout.

## Commands

All commands run from the repo root with the project's Python. There are no global installs. Each command uses one CPU thread; `run.py` sets `OMP_NUM_THREADS` and similar variables to 1 before importing numpy.

```bash
python -m evals.nextcourse.fetch            # download, verify pinned SHA-256, write provenance
python -m evals.nextcourse.prepare          # build .local/nextcourse/cache/{dev,final}.npz (~17 s)
python -m evals.nextcourse.run --split dev  # controls + product + peer_next; ~1 min
python -m evals.nextcourse.run --split dev --candidate your.module --label mytry
python -m evals.nextcourse.run --split dev --negative-controls
python -m evals.nextcourse.run --split dev --runs EEE-2014B   # debug one run
python -m pytest tests/test_nextcourse.py -q

# Final, once per frozen engine (Tayyab only):
python -m evals.nextcourse.run --split final --confirm-holdout [--candidate your.module]
```

Results go to `evals/nextcourse/results/<label>.json`. They hold aggregates only: means, intervals, coverage, exceptions and module breakdowns. Every final run is appended to `.local/nextcourse/final-runs.log`. A final run refuses to start without `--confirm-holdout`, or if any file listed in `FREEZE.json` changed. Candidates passed with `--candidate` are not frozen. Their SHA-256 is recorded in the result and in the log.

## Candidate contract

A candidate is any importable module with:

```python
def recommend(catalog: list[dict], state: dict, k: int = 3) -> list[str]
```

It has the same signature as `learning.recommend.recommend`. The harness passes fresh JSON copies on every call, so a ranker cannot see other cases or change shared data. Exceptions are counted and scored as an empty list. IDs outside the candidate set, and duplicates, use a slot and score zero. Rankers must be deterministic.

**`catalog`**: one entry per item in the module run, in the run's order:

```json
{
  "id": "i546614",
  "title": "oucontent i546614",
  "description": "",
  "skills": ["oucontent", "week-5"],
  "lessons": [{"id": "i546614/l", "title": "oucontent i546614", "skill": "oucontent",
               "requires": [], "duration": 600}],
  "available": true,
  "newly_available": false,
  "signals": {"learners": 812, "recent_learners": 37, "planned_week": 5,
              "related": ["i546652", "i546671"]}
}
```

- `skills[0]` is the activity type, one of 20 values such as `resource`, `oucontent`, `quiz`, `forumng` or `url`. `week-N` is added only when the item has a planned week. That holds for 788 of 4,694 dev items. Items have no titles or topics. The title is synthetic.
- One synthetic lesson per item, 600 s, with no prerequisites.
- `available` is false only for items planned for a later week. `newly_available` is true when the item's planned week is the current week.
- `signals` are cohort counts from events **before the cutoff** in this run: distinct learners so far, distinct learners in the last 7 days, the planned week, and up to 20 items most co-opened with this one (cosine, ranked). The product ignores `signals`. A real LMS could compute each signal from its own records. The local six-course demo has no cohort, so it has none.

**`state`**: what this learner did before the cutoff:

```json
{
  "enrolled": ["i546614", "i546652"],
  "activity": [{"lesson": "i546614/l", "type": "watch", "value": 1.0, "day": 3}],
  "attempts": [], "interests": [], "progress": {}, "routes": {},
  "context": {"day": 56, "week": 8}
}
```

- `enrolled` lists opened items in first-open order. The harness and the product exclude them.
- `activity` holds one entry per distinct (item, day), chronologically, capped at the last 200. An open is labelled `watch` because the product has no "opened" type. A click says nothing about how much was read.
- `attempts`, `interests`, `progress` and `routes` are empty. OULAD assessments do not map to items, and no interests were stated.
- `context` holds the cutoff day and week. The product ignores it.

**Candidate set**: every item with `available: true` that is not in `enrolled`. On dev it averages 232.9 items per case (all 15 dev runs).

## Methods

| Name | What it uses |
|---|---|
| random_expected | exact expectation over the candidate set |
| popularity | distinct learners so far |
| recent_trend | distinct learners in the last 7 days |
| type_affinity | the learner's share of opens in this activity type |
| item_item | cosine co-opening with the learner's 10 latest items |
| schedule | planned week equals this week, then recent trend |
| product | `learning.recommend.recommend`, unchanged; SHA-256 recorded |
| peer_next | [candidates/peer_next.py](candidates/peer_next.py): contract-only blend of trend, related items, schedule, own activity types and popularity. It delegates to the product when no `signals` are present. |
| oracle_window_LEAKY | target-window cohort counts. A ceiling reference, never a baseline. |

## Dev results (18 Dec 2026, frozen at 15:42 UTC)

13,867 cases from 8,284 learners in 15 dev runs. Each case averages 232.9 candidates and 3.44 targets, and the candidate universe is 4,683 items. Product `learning/recommend.py` SHA-256 `01108c54…73d4`. The full run takes about 2 minutes on one thread. Files: [results/dev.json](results/dev.json) (after tuning) and [results/dev-before-tuning.json](results/dev-before-tuning.json). Intervals use 1,000 bootstrap draws grouped by student.

| Method | nDCG@3 | 95% CI | hit@3 | hits | coverage |
|---|---:|---|---:|---:|---:|
| oracle_window_LEAKY (reference) | 0.4942 | 0.4875–0.5014 | 0.689 | 9,556 | 0.325 |
| **peer_next, tuned** | **0.4375** | 0.4303–0.4441 | 0.652 | 9,037 | 0.392 |
| recent_trend (best control) | 0.4332 | 0.4262–0.4399 | 0.645 | 8,944 | 0.385 |
| schedule | 0.3867 | 0.3792–0.3929 | 0.577 | 8,008 | 0.374 |
| peer_next, default weights | 0.3500 | 0.3432–0.3564 | 0.553 | 7,672 | 0.429 |
| item_item | 0.1646 | 0.1593–0.1697 | 0.299 | 4,147 | 0.373 |
| type_affinity | 0.1262 | 0.1220–0.1311 | 0.243 | 3,375 | 0.303 |
| popularity | 0.1091 | 0.1047–0.1132 | 0.209 | 2,896 | 0.262 |
| **product** | **0.0615** | 0.0585–0.0646 | 0.124 | 1,717 | 0.206 |
| random (exact expectation) | 0.0215 | 0.0211–0.0218 | 0.052 | — | — |

Paired nDCG@3 differences, same draws:
- product − random: +0.0401 (+0.0372 to +0.0430). The product beats chance but trails all six controls.
- recent_trend − product: +0.3717 (+0.3643 to +0.3786). The product has no cohort signal; it ignores `signals`.
- peer_next − product: before tuning +0.2885 (+0.2816 to +0.2951), after +0.3759 (+0.3684 to +0.3827).
- peer_next − recent_trend: before −0.0832 (−0.0892 to −0.0770), after **+0.0042 (+0.0022 to +0.0061)**. The gain over the best control is small and comes after tuning on this same split.

**Tuning (dev only, PROTOCOL A2).** Default weights scored 0.3500. Stage 1 (81 combinations, all dev) reached 0.4291 at its grid edge. Stage 2 (72 combinations) was fitted on the 2013 runs, scoring 0.4407, and checked on the 2014B runs, scoring 0.4325 (defaults 0.3524). Selected weights: trend 2.0, related 0.25, type 0.25, schedule 0, popularity 0. The record is in [candidates/peer_next.json](candidates/peer_next.json).

**Negative controls (tuned peer_next).**
- Signals shuffled across items: 0.0246 (0.0229–0.0263), near random at 0.0215. The score depends on cohort signals being attached to the right items.
- Another learner's activity sequence: 0.4302 (0.4232–0.4371), −0.0073 against itself. Personal history adds little. Most of the score is cohort momentum, which every learner in a run shares.
- The leaky oracle shows how much a perfect "what the cohort opens this week" signal would add: 0.0567 over peer_next.

**By module, nDCG@3** (random / product / recent_trend / peer_next / oracle): AAA 0.020/0.069/0.375/0.404/0.483 · BBB 0.012/0.064/0.442/0.437/0.576 · CCC 0.026/0.026/0.337/0.348/0.388 · DDD 0.015/0.026/0.351/0.347/0.420 · EEE 0.045/0.125/0.619/0.622/0.614 · FFF 0.017/0.052/0.414/0.423/0.431 · GGG 0.028/0.083/0.486/0.494/0.532. Peer_next trails recent_trend in BBB and DDD.

**What this does and does not say.** In a calendar-paced course, the strongest predictor of what a learner opens next is what their cohort opened in the last week. The product's skill and history logic cannot see that signal, so it scores close to chance here. That is a statement about this proxy task. It is not a verdict on course choice in the local catalogue, which has no cohort, and it says nothing about learning. No final-split (2014J) number exists yet.

## Limits

See PROTOCOL.md. An item is not a course. There are 20 activity types and no topics. Choices follow a study calendar. The source is one UK distance-learning university in 2013–2014. Dev numbers after tuning are optimistic. Only the final split, run once, counts.
