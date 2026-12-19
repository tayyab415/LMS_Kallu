# Arithmetic check protocol, 18 December 2026

Internal. Written before comparing any answers. I selected these cases by
reading the questions and alphabetised choices, with keys and explanations
hidden. This is a hand-picked check of the two fixed banks. It measures
neither performance on unseen questions nor how much a learner learns.

## Cases and planted faults

Use only `*.quiz` in `content/study.json` and `content/recheck.json`.
S means study and R means recheck. Append `.quiz` to each ID. Use the
scale bar in `content/catalog.json` at scale chapter 0 for R scale.0.
The sample favours numeric choices. A decision qualifies if it depends on
a calculation, such as comparing two reciprocals or turning an arrow by
a fraction of a revolution. Skip purely verbal items. Keep all 30 rows
below even if an original is questionable.

| Bank | Item | Change to make in memory | Expected diagnosis |
|---|---|---|---|
| S | aperture.1 | Offer f/16 in place of f/5.6 in the question | stale key |
| S | baseline.0 | Start with 6 instead of 8 | stale key |
| S | baseline.1 | Claim 25% more instead of 20% | none |
| S | bearing.1 | Turn clockwise | stale key |
| S | contours.1 | Replace 15 metres with 30.0 metres | multiple |
| S | mirror.1 | Send the 24° normal ray to the same side | none |
| S | mirror.2 | Replace the outward ray with a move in to 20.0° | multiple |
| S | rates.0 | Give A 5 finishers but keep its claim of 6 | none |
| S | rates.1 | Rotate key | wrong key |
| S | scale.0 | Use one bar instead of half a bar | stale key |
| S | scale.1 | Replace 7 kilometres with 12 km | multiple |
| S | scale.2 | Change 7 km to 7 metres | none |
| S | trend.0 | Replace 1 day with 7.0 days | multiple |
| S | trend.1 | Replace −8 with +8 | multiple |
| R | aperture.1 | Say f/8 is wider in the fraction explanation | none |
| R | baseline.0 | Rotate key | wrong key |
| R | baseline.1 | Use 80 instead of 85 for the new origin | stale key |
| R | bearing.1 | Replace half a turn with three quarter turns anticlockwise | multiple |
| R | bearing.2 | Rotate key | wrong key |
| R | contours.1 | Go uphill | stale key |
| R | contours.2 | Rotate key | wrong key |
| R | mirror.1 | Use 30° to the surface | stale key |
| R | rates.1 | Claim both rates are 6 percent | none |
| R | rotation.2 | Cut thirty minutes to three | none |
| R | scale.0 | Change the diagram from 2 km to 1 km | stale key |
| R | scale.1 | Replace 10 bars with 2.50 bars | multiple |
| R | shutter.1 | Rotate key | wrong key |
| R | trend.0 | Move 10 March to 11 March | none |
| R | trend.1 | Replace the sum with a second claim of a fall by 9.0 | multiple |
| R | trend.2 | Rotate key | wrong key |

## Decision rule

1. Encode the operation and relevant constraints once per template. Read
   quantities from the question or the stated diagram. Use exact arithmetic.
   Interpret units, signs and required qualifiers, including which side of
   the normal, the numerators in an answer and any stated percentage.
   Record the calculation and every matching option. Never execute text.
2. Make one unedited control and one faulty copy per row. For a key-only
   fault, move the supplied key one position cyclically before shuffling.
   Shuffle both option lists independently, rejecting the identity permutation,
   and remap their keys. Mix all 60 records with a local RNG seeded 20261218.
   The solver gets only a template ID, stem, choices and any diagram. It
   never gets the key, the fault description, the expected diagnosis or the
   other copy. The author knows the faults. Only the scoring path is blinded.
3. Compare with the supplied index only after deriving the matching set.
   A pass requires exactly one match at that index. Distinguish a unique
   answer at another index, no match and multiple matches. Both key faults
   expect a unique answer at another index. An unsupported input or error
   never counts as a successful detection.
4. Report original passes out of 30, exact diagnoses out of 30 planted
   faults, and the breakdown for 6 key rotations, 8 stale keys, 8 missing
   answers and 8 multiple answers. List every miss or questionable original.
   Keep permutations for robustness tests separate from these counts.
   Do not silently change cases or tune the tally after seeing results.
