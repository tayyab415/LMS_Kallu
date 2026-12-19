# Arithmetic check for the fixed quizzes

Internal authoring aid, 18 December 2026. [Protocol](PROTOCOL.md) · [All 60 scored rows](results.tsv)

**All 30 originals had one matching option at the stored key.** The check
diagnosed all 30 planned faults. It also accepted six faulty rewrites in a
separate wording test. That last result limits how I would use it.

| Planned input | Exact result |
|---|---:|
| Unchanged study questions | 14/14 |
| Unchanged recheck questions | 16/16 |
| Key moved to a wrong option | 6/6 |
| Input changed, old key left in place | 8/8 |
| No valid option | 8/8 |
| Two valid options | 8/8 |

Nine questions offer only numbers with optional units. Twelve mix digits
and prose in their choices. The other nine require a quantitative decision
expressed in words, such as which exposure gives more blur. The sample
covers scale and trend five times each, baseline four times, bearings,
contours, mirrors and rates three times each, aperture twice, and star
trails and shutter speed once each.

The author chose the questions and designed both the rules and the faults.
Only the solver was blind. It gets a template ID, the stem, shuffled options
and one diagram description where needed. It reads quantities and applies
a hand-written calculation for that template. The runner compares the full
set of matches with the supplied key afterwards. Both indices in the table
of scored rows use zero-based positions after shuffling. No result file
feeds the calculation.

## Where it failed

I tried six more edits after the planned run. All six initially passed as
correct. I revised the rules and replayed these same edits as regression tests.

| Extra change | What the revised check does |
|---|---|
| S scale.2 asks for direct distance instead of walking distance | Finds 5 km and flags the old 7 km key |
| R shutter.1 asks for less blur | Finds photo B at 1/500 s and flags photo A |
| R contours.2 asks for the steeper path | Finds path A and flags path B |
| S trend.1 says the line falls from 7 to 15 | Requests review for contradictory directions |
| S rates.1 says the second team wins more often after stating 60% and 40% | Requests review for extra prose |
| S mirror.1 adds a claim that the reflected ray passes through the mirror | Requests review for extra prose |

The last three remain **unsupported**. The check does not establish the
truth of those sentences. The revision kept every planned diagnosis and
matching position unchanged. All six option orders for each of the 60
records preserved the diagnosis and matching option texts. Those 360
checks reuse the same material.

## Notes for authors

- I found no suspect key among these 30 under the stated readings. R scale.0
  says "this map". The 2 km answer depends on the scale chapter's diagram
  description. Put the scale in the question if it can appear alone.
- R bearing.1 needs "north-up" to describe the starting position. Write
  "The map started north-up. Now its east arrow points to the bottom of
  your desk." In R baseline.1 an exact ratio would make a cleaner distractor
  than "almost equal".
- State what stays fixed. The aperture comparison assumes the same focal
  length. The path comparison uses equal elevation gain, without inferring a
  height from the number of contours crossed.
- Keep the requested quantity, givens, units and answer reasons together.
  After changing a number, recalculate each option including its reason.
  In S rates.0, changing 6/12 to 5/12 keeps A ahead of 8/20, but the option
  still says 6/12. A check of the winning group alone would pass it.
- Check equivalent choices before publishing. For example, 12 km and
  12 kilometres give two matches. Send unfamiliar wording, conditions and
  explanation text to a reviewer. These rules can miss changes outside
  the phrases they read. They cannot certify new questions or explanations.

## Reproduce offline

Run from the repository root with Python 3.11 and the standard library.

```sh
python3 -B -m evals.arithmetic.audit
python3 -B -m evals.arithmetic.audit --rows | diff - evals/arithmetic/results.tsv
python3 -B -m unittest discover -s tests -p test_arithmetic.py -v
```

The command exits with status 1 on a missed diagnosis. It reads the two
quiz banks and the catalogue directly, without loading product overlays
or calling a service. See [calculations](solve.py), [mutations and
scoring](audit.py) and [tests](../../tests/test_arithmetic.py).
