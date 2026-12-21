# MVP upgrade, 20 December 2026

This branch adds a teacher view, a second student and English/Hindi/Hinglish to Orbit, plus live classes and a test of the pause-to-study idea on real 33–48 minute lectures. Everything runs offline, as before. The default flow makes no paid model calls.

## Try it

```sh
python3 -m pip install -r requirements.txt   # Flask is now >= 3.1
python3 -m learning.server --port 8765 --teacher-code 246810
```

- Learner view: <http://127.0.0.1:8765/>
- Teacher view: <http://127.0.0.1:8765/teacher>, with code `246810`. Without `--teacher-code`, the server prints a random code at startup.
- Lecture library (optional): `python3 scripts/lectures.py fetch` then `python3 scripts/lectures.py build`. Restart the server and the lecture courses appear beside the short ones.

## What was asked and what was decided

| Request | Decision | What was built |
|---|---|---|
| Teacher side | Build it | `/teacher`, behind a staff code |
| Two student profiles | Asha (English) and Ravi (Hindi) | A switcher in the avatar menu and a restore button |
| Multilingual | English + Hindi + Hinglish | A full Hindi interface and course; search accepts Hinglish |
| Explainers that aren't videos | Step cards | A still, three cards and the lesson evidence, beside the paused video |
| Side-by-side | "Whichever looks better; all of them is fine." Captions never in two languages at once | Four side-by-side layouts, listed below |
| Integrations | Live classes on Zoom, Google Meet and Microsoft Teams | Simulated, labelled links; real invites, attendance import and recording links |
| More real videos | Test on real 30–60 minute lectures, with eval loops | MIT OpenCourseWare and NPTEL lectures, plus a pre-registered eval |

## Features

### Teacher view

Files: `learning/teacher.py`, `web/teacher.html`, `web/teacher.js`, `web/teacher.css`, `web/strings/teacher.*.js`.

- **Overview.** Who is behind, who has reviews due, and the topics each student missed.
- **Student detail.** Results earned with help and results earned on their own, shown side by side.
- **Compare.** Asha and Ravi next to each other: the same number of passed checks, but different gaps, so different next steps.
- **Question review.** Every practice question appears beside the lesson moment it came from. The teacher can approve it, edit the wording or reject it. Learners only receive approved items. Each item stores a fingerprint, so an edited source puts it back in review.
- **Access.** A 6-digit code (`--teacher-code`, or a random one printed at startup). Sessions last 8 hours. After 5 wrong codes, sign-in locks for 60 seconds. **Sign out** ends the session (`POST /api/teacher/leave`).

### Two students

Files: `learning/storage.py`, `learning/learner.py`, `web/app.js`, `web/views.js`.

- Each browser holds a record for each student (keys `base` and `base~ravi`), chosen by a cookie.
- The client sends `X-Orbit-Persona` with each request. If another tab has switched student, the server answers 409 `persona_changed`, so one student's answers can't land on the other's record.
- **Restore the sample students** brings both back after **Start fresh**.

### English, Hindi and Hinglish

Files: `web/i18n.js`, `web/strings/{en,hi,teacher.en,teacher.hi}.js`, `content/*.hi.json`, `media/*.hi.vtt`, `learning/hinglish.py`, `web/fonts/NotoSansDevanagari.woff2`.

- **Language switch.** **English | हिन्दी** in the header switches the interface, course text, questions, feedback and captions together. Captions are only ever shown in one language.
- **Coverage.** The learner interface has 406 strings with matching English and Hindi keys, checked by a test. The teacher view has its own string files.
- **Errors.** Server errors carry a `code`, and the client shows the translated message for that code.
- **Hinglish.** Romanised Hindi is matched against Hindi and English lesson text.
- **Font.** Noto Sans Devanagari is bundled with its OFL licence, so the page needs no CDN and the strict CSP is unchanged.
- **Review.** The Hindi has had a second machine pass but **no fluent human review yet**.

### Explanations beside the paused lesson

Files: `learning/materials.py`, `web/player.js`, `web/review.js`, `web/learning.css`.

**Explain a topic** opens a panel beside the paused video. It holds a still from that section, three step cards and the lesson evidence, with **Replay this part**. A short silent captioned clip is rendered only if the learner asks for it. The cards need no video encoder.

### Side-by-side layouts

1. The study panel beside the paused video, in the learner view.
2. A question under review beside its source moment, in the teacher view.
3. Asha beside Ravi, in the teacher view.
4. Results with help beside results on their own, in the teacher view.

### Live classes

Files: `learning/live.py`, `web/teacher.js`, `web/views.js`.

- A teacher schedules a Zoom, Google Meet or Microsoft Teams class. **The meeting link is simulated and labelled as such**, because real links need each provider's OAuth.
- These parts are real:
  - A standards-compliant `.ics` calendar invite.
  - Import of each provider's attendance export, including Teams' UTF-16 CSV. Fixtures are in `tests/fixtures/attendance/`.
  - A recording link attached after the class.
- A scheduled class appears on the learner dashboard.
- Classes are scoped to the browser that made them, by a hash of the base token.

### Lecture library

Files: `learning/lectures.py`, `scripts/lectures.py`, `web/player.js`.

- `scripts/lectures.py fetch` downloads the originals into the gitignored `.local/lectures/`. `build` then writes the pack.
- Lecture practice items start as drafts, and a learner sees one only after a teacher approves it.
- **Search so far** searches the captions only up to the current pause, so it can't give away material the learner hasn't watched yet.
- Start the server with `--no-lectures` to leave the library out.

### UI

Files: `web/tokens.css`, `web/base.css`, `web/responsive.css`, `web/player.css`, `web/art/mark.svg`.

- One token set: monochrome, one type scale, one spacing scale.
- The tablet and phone layouts were rebuilt. No width from 320 to 1440 px scrolls horizontally, including long student names at 768–778 px.

## Evaluation on real long lectures

Details: [`evals/longform/README.md`](../evals/longform/README.md), with the protocol in [`PROTOCOL.md`](../evals/longform/PROTOCOL.md).

**Method**
- Seven real 33–48 minute lectures from MIT OpenCourseWare and NPTEL.
- The protocol and every scored file were frozen before the final run (SHA-256 hashes are in `results.json`).
- Annotators labelled the lectures blind, and their labels were adjudicated.
- One development round, then one held-out run.

**Held-out results**

| Check | Result |
|---|---|
| Questions or search results that reveal material the learner hasn't reached | **0 of 498** |
| Drafted practice items that passed blind judging (six checks each) | 25 of 25 |
| Copies with one planted defect that the judges caught | 25 of 25 |
| Search: right moment in the top 3 | 31 of 48 (65%) |
| Search: right moment first | 22 of 48 |
| Top-3 by question language | English 75%, Hinglish 63%, Hindi 56% |
| Median search latency, on a heavily loaded laptop | 655 ms |
| Lecture sectioning, boundary F1 within 30 s | 0.34, against 0.24 for fixed-length cuts |

**What failed**
- Search missed the targets set before the run.
- It suggests a moment even when the answer hasn't been covered yet: 47 of 48 such questions got a suggestion, when it should have said "not covered yet".
- The adjudicators saw the first annotator's summary, which inflates the boundary agreement. This is disclosed in the README.

**Hinglish check** ([`evals/hinglish/README.md`](../evals/hinglish/README.md)): the right short lesson comes first for 23 of 36 Hinglish questions, up from 17.

## Review and tests

**Reviews**
- Two independent code reviews were deduplicated into 42 fix items.
- 41 are fixed and covered by tests in `tests/test_fixes.py`. Hinglish search is only partly fixed.
- Ranking and eval modules whose hashes are frozen (`recommend.py`, `segments.py`, `retrieval.py`, `recordings.py`, `encoding.py`, `lookup.py`, `lectures.py`) were deliberately left unchanged. Recommendation reasons are translated in the dashboard instead.

**Tests**
- `python3 -m unittest discover -s tests` (or pytest): 492 passed and 32 skipped. The skips need optional local models or builds.
- Browser suites, with axe accessibility scans:
  - `python3 tests/run_ui.py`: learner, 23 steps.
  - `python3 tests/run_teacher_ui.py`: teacher, 23 steps.
  - `python3 tests/run_lecture_ui.py`: lecture, 8 steps.
  - All pass with no violations at `ORBIT_TIMEOUT=20000`. The default 6.5 s timeout can fail at the on-demand clip render on a busy machine.

**New test files**
- Python: `test_personas`, `test_language`, `test_explain_cards`, `test_teacher`, `test_live`, `test_lectures`, `test_lecture_app`, `test_fixes` and `test_hinglish`.
- Browser: `teacher_ui.cjs` and `lecture_ui.cjs`, each with a Python runner.

## Licences

- MIT OpenCourseWare and NPTEL lectures are licensed CC BY-NC-SA 4.0.
- Videos, captions and transcripts are never committed: they stay in the gitignored `.local/lectures/`.
- `evals/longform/drafts.json` holds practice items derived from those lectures. It stores timestamps, not quoted transcript text. As derived material it carries the same licence, so keep it out of anything commercial or pitch-facing.

## Not done yet

- Fluent human review of the Hindi.
- Real meeting creation through each provider's OAuth.
- Better long-lecture search, including saying "not covered yet". A new held-out claim needs fresh lectures, because the current set has been used.
- Freely licensed (CC BY) or client recordings, for any pitch demo built on long lectures.
- Accounts and SSO, and deployment. These were out of scope.
