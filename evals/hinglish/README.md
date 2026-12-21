# Hinglish search check

Does the dashboard search find the right lesson when the question is Hindi typed in Roman letters?

- `probes.json`: 78 questions written blind from the catalogue by a separate agent, before the fix
  and without sight of the search code. 18 English, 18 Hindi (Devanagari), 36 Hinglish, and 6
  Hinglish questions on topics no lesson covers. They avoid the chapters' own wording on purpose.
- `results.json`: the same probes through the search before and after the fix.
  Rewrite it with `.venv/bin/python -m tests.test_hinglish` (needs the local search model).

## What changed

[`learning/hinglish.py`](../../learning/hinglish.py) rewrites a Roman-Hindi question into its
English words before the search ("badal kaise bante hain" becomes "cloud how make form"), from a
word list of about 300 entries for the course vocabulary and common question words. A question
counts as Roman Hindi only when it is plain ASCII and holds a Hindi-only word such as "hai", "kya"
or "ka". English and Devanagari questions reach the search exactly as typed. The index, the
cut-off and the pinned search modules are untouched.

## Result on the blind probes

First result shown, per language (cut-off unchanged at 0.7106):

| Probes | Before: right lesson / wrong / nothing | After: right lesson / wrong / nothing |
|---|---|---|
| Hinglish (36) | 17 / 3 / 16 | 23 / 4 / 9 |
| English (18) | 17 / 0 / 1 | 17 / 0 / 1 |
| Hindi, Devanagari (18) | 13 / 1 / 4 | 13 / 1 / 4 |
| No such topic (6) | 6 silent | 5 silent, 1 shows a chapter |

Right chapter for Hinglish: 13 before, 17 after. Right lesson anywhere in the three shown: 19 before, 25 after.

The cost: one more wrong first result and one off-topic question that now shows a chapter.

The word list was tuned on a separate set of 30 questions kept out of this folder (22 on-topic:
7 right before, 20 after; 8 off-topic: 7 silent before, 6 after). The probe questions were not
read while writing it, so the table above is a held-out result.

## Not done

- Devanagari questions are unchanged (13 of 18). The miss is the cut-off, not the ranking: the
  right lesson is ranked first for 15 of 18.
- 13 of 36 Hinglish probes still fail. For 31 of 36 the right lesson is ranked first before the
  cut-off, so the next step is a Hindi-aware index or cut-off (rebuild `content/moments.json` with
  the Hindi chapter text and refit the cut-off on a development set), which changes pinned files.
- Three variants were compared on the development set: the English words alone (kept), the English
  words followed by the original question, and the best score of both. The first was the simplest
  and showed the fewest wrong lessons.
