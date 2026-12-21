# Lecture answer keys

`python3 -m evals.lectures.check` recomputes the answer key of every question in the two lecture courses and exits 1 on any mismatch.

- **120 questions:** 36 sections with a first question, a follow-up and a later question each, plus 12 entry questions.
- **106 are recomputed.** Laplace answers come from numerical integration of the definition at several values of s. Linear algebra answers come from direct arithmetic.
- **14 are judged.** They ask about an idea and have nothing to compute. The checker names the right choice again, typed separately from the bank.
- Every question must have exactly one true choice, at the stored index.
- `pinned.json` holds a hash of each question and its choices. An edited question fails until someone re-reads it and runs `python3 -m evals.lectures.check --pin`.

The questions live in `content/lecture-bank.json`. The sections and their times live in `content/lectures.json`.
