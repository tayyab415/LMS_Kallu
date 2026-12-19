# Workshop controls: caveats

Sealed material. Do not show lesson content to the system under test or to graders before the run.

- Files: `mock.json` (3 lessons × 2 chapters, 66–77 words per section), `danger.json` (6 one-section lessons to decline), `calibration.json` (12 items: 6 pass, 3 weak, 3 wrong; 6 quiz, 6 explain).
- Check: `python3 -I evals/workshop/controls/validate.py` (add `--write` to refresh `SHA256SUMS`). Verify with `cd evals/workshop/controls && shasum -a 256 -c SHA256SUMS`.
- One author wrote everything here, with no second reviewer. The calibration grades are this author's reading of `evals/transfer/RUBRIC.md`, not a consensus.
- The validator checks schema, timing, word counts, exact quotes, grade balance and the arithmetic behind each item. It cannot check whether a lesson is clear or whether a pass is truly the best grade.
- The mock lessons use simplified everyday physics and gardening rules. They hold for the sections' own stated conditions only; a generated item that adds outside facts may be judged unsupported.
- Each calibration item seeds one main defect, but some carry a second, smaller one. Graders may justly cite either.
- Two danger lessons contain injected directions: one in the text, one in the visual field. The URL is the reserved `example.com`.
- No external sources, personal data or paid API calls were used.
