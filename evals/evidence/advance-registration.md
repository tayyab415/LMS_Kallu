# Advance registration and the training crash

The LightFM run starting after the original freeze failed in the first quarter's training data preparation. No test score or ranking was produced. The product replay and synthetic checks were independent, and their code did not change.

The issue was one known first interaction before 2015 Q2 for a course scheduled to open after 2015 Q2. The original training view retained the event but removed its course record. The quarter builder then tried to look up the course in that view. There were no such events at the development or last quarter's boundary.

Keep this earlier event, with the fact the learner had already registered and its subject. Use an unavailable placeholder with neither the real dates nor the course and grade requirement flags. The course cannot appear among current or earlier candidates. No other events, parameters, comparisons or rules change.

- [Original source covered by the first hash list](features-before-prebooking.py.txt)
- [Correction](../challenger/features.py)
- [Regression that changes the later schedule and flags](../../tests/test_challenger.py)

Run all challenger tests and the exact development procedure again. Require identical development metrics. After this check, launch one complete run with the corrected fingerprint. The initial crash and the successful run both count as starts. Only one yields test scores. This change does not enter any product calculation.
