# Editing the original 36 activities

Internal diagnostic. The [original opportunity set](../transfer/README.md) was already known. Three agents edited the questions and worked examples, one subject per agent. The edits are teaching text only. An additional [set of edits](patches.json) shortened captions, made assumptions explicit and changed the distribution of answer positions. [Method](PROTOCOL.md) · [Examples](NOTES.md)

The first reader classified 9/12 calibration controls correctly, below the required 10. Both other readers met the threshold and caught all three serious planted errors. We kept every reading.

| Blind readers | Original passed | Edited passed |
|---|---:|---:|
| [First two](reviews/repair-r1-r2.json) | 3/36 | 34/36 |
| [All three](reviews/repair-r1-r2-r3.json) | 3/36 | 34/36 |
| [Both who cleared calibration](reviews/repair-r2-r3.json) | 13/36 | 35/36 |

The calibrated pair passed 18 of 18 edited quizzes and 17 explanations. Both found the remaining map explanation implied the picture showed a contour crossing it did not show. The paired difference was 22 activities, with a 95% lesson-bootstrap interval of 17 to 27. This tells us what a deliberate edit can recover. It is unsuitable as a benchmark for automatic generation, a new curriculum or student learning.

Run `python3 -m evals.clinic.review --score --readers r2 r3` to check the calibrated pair. The [combined verifier](../verify.py) also checks the other two readings. None of this material feeds the learner application.
