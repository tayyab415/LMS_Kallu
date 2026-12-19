# Discovery query set: authorship and limits

Internal test material. Sealed for a first-run search comparison. Do not edit `queries.json` after the first run; add a new file instead.

## Who wrote it and from what

- Written on 18 Dec 2026 by one Claude Code test sub-agent (Opus 5.5). No other agent, model or external service took part.
- Only source: `content/catalog.json` (6 courses, 18 lessons, 54 sections; the section text and the `visual` description of each section).
- Not read: evaluators, other probe sets, search indexes, embeddings, models, `PROTOCOL.md` in this folder. No media frames were sampled; the catalog `visual` lines were enough.
- No search system was run against the queries while writing them. Labels do not depend on any retrieval mode.

## Format

`queries.json` is a JSON array of 138 rows in a seeded shuffle (seed 20261218). Each row:

- `id`: opaque string (`q` + 10 hex characters)
- `kind`: `en`, `hi` (Devanagari), `hinglish` (Hindi in Latin script), `visual`, or `unknown`
- `query`: what a learner might type or say
- `targets`: section ids as `<lessonid>.<chapter index>`. The first is the primary answer. Later ones are other sections that also answer the query, mostly where pictures or explanations look alike. Empty for `unknown`.
- `why`: the catalog evidence behind the label, or for `unknown`, why no section answers it

## Composition

| Kind | Rows | Notes |
|---|---|---|
| en | 18 | concept query, spoken style |
| hi | 18 | concept query, Devanagari |
| hinglish | 18 | concept query, Latin script, varied spelling (kyu/kyun, chaand) |
| visual | 54 | describes the diagram or situation in that section; a few in Hinglish |
| unknown | 30 | 5 per course; 11 English, 9 Hindi, 10 Hinglish |
| **Total** | **138** | |

- Every section is the primary target of exactly 1 concept query and 1 visual query (checked by script).
- Each course has 3 English, 3 Hindi and 3 Hinglish concept queries.
- 22 rows list more than one acceptable section.
- Query length is 4 to 14 words (mean 9.8); 61 rows are 9 words or fewer.
- A few gentle typos are deliberate ("waxng", "invisable", "tho").
- No query equals a course, lesson or section title (checked by script).

## Checks run

A local script asserted: 108 positives and 30 negatives; every target exists in the catalog; no duplicate targets in a row; one concept and one visual primary per section; kind counts 18/18/18/54/30; Devanagari appears only in `hi` rows (and Hindi negatives); 138 unique queries and ids.

SHA-256 of `queries.json` at sealing: `1a5a9beee01bebe48395b82f7e417cff5072080b4d9caa513941d05c55ed73da`

## Limitations

- One author wrote every query and every label. There was no second annotator and no agreement score.
- The author is not a native Hindi speaker. Hindi and Hinglish phrasing has not been checked by a native speaker, and real learners may write differently.
- The queries are written, not spoken. No ASR errors are simulated beyond spelling variation.
- Visual queries come from the catalog's one-line `visual` descriptions, not from watching the videos. A query may describe something the frame shows differently.
- Alternative targets are a judgement call. A strict grader may reject some secondary sections, and a lenient one may accept sections not listed. Score primary-only and any-target separately.
- Negatives are "not answered by the catalog as written". Some sit close to a real section on purpose (for example, a depth-of-field question near the aperture lesson). A system that returns that nearby section with a caveat is not wrong in the way a confident answer would be.
- 138 rows is small. One row is about 0.7 percentage points. Treat differences under about 5 points as noise.
- The set fits the 18 lessons in the catalog on 18 Dec 2026. Any change to section boundaries or ids makes the labels stale.
