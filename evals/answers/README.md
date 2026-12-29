# The answer model the app runs

Internal. 29 Dec 2026. Conclusions and wording: [reports/answer-model.md](../../reports/answer-model.md).
The research it comes from: [reports/learner-profile-research.md](../../reports/learner-profile-research.md).

## Why a second model

The research model (AUC .7947) cannot score Orbit's questions. Its most used inputs are the
benchmark's own question and skill numbers and tables of how 18,071 learners did on each question.
Orbit's questions are not in that data. So one more model was fitted that reads only what Orbit has.

Fixed before any score was read: 300 trees, 63 leaves, learning rate 0.1, the research "app row"
settings, no tuning, one fit, one test run. Dropped from the 88 research columns:

| Dropped | Why |
|---|---|
| Question and skill numbers | They name benchmark questions |
| Hour and weekday | A US school timetable |
| Attempt counts, bottom hints, first action, overlap | Orbit has no such records |
| Hints (six columns) | In the benchmark an answer after a hint is marked wrong by rule. In Orbit it is not |

66 columns remain: past right and wrong, when each question was shown, how long each answer took,
and class tables (share right, answers seen and usual time per question; share right and answers
seen per skill). Every fit learner is used twice, once with class tables and once with none, so one
model serves a new class and an established one.

## Result

ASSISTments 2012-13, the file and learner split of
[Gervet et al. 2020](https://jedm.educationaldatamining.org/index.php/JEDM/article/view/451):
1,703,566 answers to fit, 551,527 test answers by 4,518 learners who are in no fit row.
Intervals are 95%, from 2,000 resamples of whole learners. Numbers: [test.json](test.json).

| What the model is given | Test AUC | Right-or-wrong calls correct |
|---|---|---:|
| **No class data. This is how the app runs today** | **.7166 [.7124, .7209]** | 401,245 |
| Class tables from 30 learners (three draws) | .7121, .7131, .7126 | 399,515 to 400,509 |
| Class tables from 300 learners (three draws) | .7330, .7329, .7299 | 404,629 to 405,392 |
| Class tables from 3,000 learners (one draw) | .7667 [.7635, .7701] | 413,623 |
| Class tables from all 18,071 fit learners | .7852 [.7824, .7884] | 418,548 |

For scale, on the same test answers:

| Reference | Test AUC |
|---|---|
| The learner's own running share right, no model | .6458 [.6402, .6515] |
| Their running share right on the skill, no model | .6629 [.6587, .6674] |
| Published DKT, the paper's code, rerun (paper: .771) | .7714 [.7685, .7746] |
| Research model at the same size, with question numbers and hints | .7922 [.7894, .7953] |

Paired, same answers:

| Comparison | AUC difference |
|---|---|
| No class data, against the learner's running share right | +.0708 [+.0679, +.0735] |
| No class data, against rerun DKT | -.0549 [-.0572, -.0526] |
| All fit learners' tables, against rerun DKT | +.0138 [+.0129, +.0147] |
| All fit learners' tables, against the research model at the same size | -.0070 [-.0073, -.0066] |
| Tables from 30 learners, against none | -.0044 [-.0051, -.0038] |
| Leaving hints out, with tables / without | -.0017 [-.0020, -.0015] / -.0028 [-.0032, -.0025] |

## How to read it

- **The app runs the first row.** Orbit has no real class. With no class data the model scores
  .717: 7 points above a running average, 5.5 points below the published method, which knows every
  question's history.
- **Tables from 30 learners did not help** (-.004). The benchmark has 52,850 questions, so 30
  learners leave nearly every question unseen. Orbit has about 10 questions a lesson, so a class of
  30 would cover them. That case could not be measured here.
- **The .785 row is not Orbit.** It needs 18,071 learners' answers on the same questions.
- **Reused test learners.** The research already scored 19 models on these 4,518 learners. This is
  one more measurement, with nothing chosen on it.
- **Different learners and questions.** The benchmark is US school maths. Orbit's learners are
  adults answering three-choice questions about short films. No number here was measured on them.

## In the app

- [learning/answers.py](../../learning/answers.py) scores with the Python standard library. The
  trees are [learning/answers-model.json](../../learning/answers-model.json), 1.4 MB.
- [tests/test_answers.py](../../tests/test_answers.py) replays 30 made-up learners (792 answers,
  with and without class tables) and matches the fitted model's own library to nine decimals. The
  made-up learners come from the fitting script, so no benchmark row is in this repository.
- The app passes no class tables. The only classmates it has are simulated, and made-up answers
  are not evidence of how hard a question is. Class tables are built and tested for later.
- An estimate for one learner takes about 2 ms.

## Run it again

1. [kernel/prep.py](kernel/prep.py) rebuilds the published preprocessing from the raw file and
   checks it against the shipped split. Output: `rows.parquet`.
2. [kernel/features.py](kernel/features.py) followed by [kernel/fit.py](kernel/fit.py), as one
   script, fits the model and writes the trees, the test scores and the made-up learners.
   Free Kaggle CPU, 386 s, 29 Dec 2026, LightGBM 4.6.0.
3. `python -m evals.answers.score PREDICTIONS.npz` writes the table above.

Data terms: the benchmark page carries no licence text and asks for a citation
([Feng, Heffernan and Koedinger 2009](https://sites.google.com/site/assistmentsdata/datasets/2012-13-school-data-with-affect)).
The repository holds fitted trees and the fitting code, not the data. Whether a commercial product
may ship trees fitted on it has not been checked with the dataset's owners.
