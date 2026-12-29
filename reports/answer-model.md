# The next-answer estimate in the app

Internal. 29 Dec 2026. Numbers and method: [evals/answers/README.md](../evals/answers/README.md).

## What was built

- **Time taken per answer.** The server times each practice and review answer from serving the
  question to receiving the answer. It is kept with the answer, only while the learner's activity
  switch is on. Switching it off clears the times. An answer after more than an hour has no time.
- **A model the app can run.** 300 trees in plain Python, no new dependency. It reads a learner's
  past right and wrong, when each question was shown and how long each answer took.
- **Learner view.** When two or more reviews are due, a missed topic still comes first. Within
  that, the one the model thinks is most likely to be missed comes first, and the list says so.
  With the activity switch off the order is the old one.
- **Teacher view.** A student's page lists each topic they have answered with "About N in 10",
  how many answers that rests on, and a line saying it is an estimate that has not been checked on
  this class. No estimate is made for a student who switched activity off.

## What it scored

Public benchmark, 551,527 test answers by 4,518 learners (ASSISTments 2012-13).

| Setting | AUC |
|---|---|
| As the app runs today: no class data | .717 |
| A learner's own running share right, no model | .646 |
| The published method, rerun, which knows every question's history | .771 |
| Same model once 18,071 learners have answered the same questions | .785 |

## Wording

Holds:

- "Orbit estimates how likely a learner is to get the next question right, from their earlier
  answers, the gaps between them and how long each took."
- "On a public benchmark of 551,527 answers, that estimate ranked right and wrong answers better
  than a learner's own running average: AUC .72 against .65."
- "It is an estimate. It has not been checked on Orbit's own learners, and the app says so."

Does not hold:

- "State of the art", "beats published methods" or the .79 research figure, for the model in the
  app. With no class data it is 5.5 points below the published method.
- Any claim that the estimate is accurate for Orbit's learners or improves learning.
- "Learns from the class." The app uses no class data yet.

## Limits

- The model was fitted on US school maths answers. Orbit's learners and questions differ.
- With five answers the estimate barely moves: Ravi's page shows "About 7 in 10" on every topic.
- The time is the server's: it includes network delay and reading time, and a page reload restarts it.
- Entry questions are answered as a batch and carry no time.
- The data's terms ask for a citation and state no licence. Shipping fitted trees commercially has
  not been checked with its owners.
