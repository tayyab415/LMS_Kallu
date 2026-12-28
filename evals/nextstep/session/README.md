# Next activity, second look: how long the learner has been away

Internal. 28 Dec 2026. Protocol, written before any candidate was fitted: [PROTOCOL.md](PROTOCOL.md).

## Result

Stanford MOOC log, the repo's split, 97 activities ranked for every action. Test period:
41,175 actions by 1,760 learners. Intervals are 95%, from 2,000 resamples of whole learners.

| Ranker | MRR | First | Top three | Top ten |
|---|---|---:|---:|---:|
| First ranker alone (`learning/pace.py`, shipped 21 Dec) | .6350 [.6287, .6411] | 19,204 | 31,640 | 38,290, 92.99% |
| Same trees over the first 24 items, no refit | .6376 [.6313, .6436] | 19,289 | 31,739 | 38,508, 93.52% |
| **With the second look (`learning/session.py`)** | **.6692 [.6634, .6754]** | 21,133 | 32,703 | 38,631, 93.82% |
| Best published result found, CSincere | .630 | | | 91.2% |

Paired against the first ranker on the same actions: MRR +.0342 [+.0322, +.0363], top three
+2.58 points [+2.34, +2.82] (1,063 more actions), top ten +.83 points [+.69, +.96].
Every list is a full ordering of the 97 activities: the second look only reorders the first 24.

The published row is [Sun et al., Table 4](https://arxiv.org/pdf/2401.01243#page=19). The whole
learner interval sits above both of its numbers. It is context, not a paired comparison: there is
no per-learner file for it.

## What changed

The first ranker never reads the time of the action it predicts. The second look reads one coarse
fact a dashboard has when it draws: time since the learner's last action, in five bands (under 10
minutes, under 1 hour, under 8 hours, under 3 days, longer). It also reads 35 more features of past
actions only. A second set of 300 trees reorders the first 24 items of the first ranker's order.

Most of the gain is that one fact. The same second stage without it scored .6395, +.0045
[+.0031, +.0059]; that arm is not shipped.

Learners with no history: 104 of 124 first actions ranked first, against 16 of 124. By the test
period the usual first activity had dropped out of the first ranker's 16-item shortlist.

## How to read the comparison

- **Same** as the published studies: data file, 80/10/10 split in time, 97 candidates, MRR and Recall@10.
- **Less information than they use.** JODIE's public evaluation script projects the learner with the
  exact elapsed time to the predicted action
  ([lines 133 to 151](https://github.com/claws-lab/jodie/blob/master/evaluate_interaction_prediction.py));
  CSincere encodes interaction times
  ([equations 12 and 13](https://arxiv.org/pdf/2401.01243#page=10)). Orbit gets five bands.
- **Not verifiable:** how SINCERE and CSincere batch predictions and break ties. No public code was found.
- **Reused test period.** This is the third model family Orbit has scored on these 41,175 actions.
  Selection never touched them (48 settings were compared on the second half of validation,
  [study/mooc_selection_table.md](study/mooc_selection_table.md)), but the number is a repeat
  measurement. The file has no untouched period left.
- No leaderboard exists for this task. Search on 28 Dec 2026 covered Hugging Face papers, web
  search and the papers citing SINCERE and CSincere. Unindexed work can be missed.

Wording that holds: "above the best published result we found on this public log". Not a record,
and not "state of the art".

## In the app

`learning/nextstep.py` uses the second look when the visits carry a clock and the request time is
known, and says so (`nextCoursesBy: "session"`, with its own sentence under "Why this order?").
Without a request time it ranks as before. The dashboard ranks one next lesson per enrolled course,
so the wider shortlist changes nothing a learner sees; the time away does.

Not measured: accuracy in the app. The demo has one local profile and no cohort counts. The log
has 7,047 learners. The rows up to the middle of validation come from 6,830 of them and feed the visit counts. The second look's trees were fitted on a sample of those rows: 59,140 actions by 6,072 learners. In the log the band comes from the click time; a
dashboard knows the time it was drawn, which differs when a page sits open past a band edge.

## Check it

Needs numpy and the pinned log at `.local/nextstep/mooc.csv`
(`https://snap.stanford.edu/jodie/mooc.csv`, SHA-256 `5e296790…1df15a`; no explicit licence on the
download page, so the file stays out of Git).

```sh
python -m evals.nextstep.session.recount   # test.json from the saved ranks, seconds
python -m evals.nextstep.session.score     # replay the log through learning/session.py, about 2 minutes
python -m evals.nextstep.session.parity    # the app's scorer against the test-run scorer, 412 lists
```

`score` reads the two tree files the app loads and needs no model library. On 28 Dec it reproduced
the study's ranks for all 41,175 actions, for all three rows of the table.

## How the model was made

[study/](study/) holds the scripts as they were run, their logs, every validation score
([study/mooc_validation.json](study/mooc_validation.json)), the freeze written before the test run
([study/mooc_freeze.json](study/mooc_freeze.json)) and the fitted model
(`study/mooc_session.txt`, LightGBM 4.6.0, a development-only dependency). `study/wide.py` is the
feature code that was frozen; `learning/session.py` is the same code inside the app, and the
replay above shows the two give the same ranks. `study/common.py` had one line changed after the
run (a local path), so its hash no longer matches the freeze; the other frozen files do.

`content/pace-session.json` is the model exported to plain JSON. The exported trees matched
LightGBM exactly on 9,600 scores (`study/mooc_session_portable_check.json`). Refitting the chosen
setting from the saved rows gave the same scores to within 2e-13 on 48,000 rows; the model file
differed in its last digits.
