# PROGRESS.md

Status file. Read at the start of every session; update before you stop. Keep the log to the last ~20 entries and move older ones to `log-archive.md`.

## Status

**18 Dec 2026, after Tayyab met Nikunj.** The only client wording was "AI-based LMS". This supersedes the lost-spec account and all earlier claims that the bill of quantities came from the client. The study, audit and explainer predate this correction.

- **18 Dec 2026**. The Markdown conversion, competitor study and five-part design audit are on disk. The internal explainer is done: `explainers/audit-explainer/audit-explainer.mp4` (6:03, product + market only) with `.srt` captions and `script.md`; a copy sits in the explainer S3 bucket's public folder (unlisted URL, auto-deleted after ~30 days). No LMS app code yet. Next, identify the user and problem before choosing a demo.

- [Global product research](reports/AI-LMS-market-and-product-research.md), [component and stack notes](research_notes/LMS-components-and-stack.md), [learning evidence](research_notes/learning-evidence.md) and [vendor comparison exercise](research_notes/LMS-vendor-demo-test.md) now supplement the India study. Read these before claiming the class archive is unique.

- [LMS experience guide](reports/LMS-UX-guide.md), [interactive learner reference](reports/LMS-experience.html) and [staff workflows](research_notes/LMS-staff-UX.md) cover conventional LMS interactions. These are internal design studies. No product scope approved.

## Scope

No scope approved. The earlier class archive demo remains one option. The buyer could have a different priority. No feature, integration, deployment, quantity or price has been confirmed.

## Open questions

- Who will use the system, and who will judge the demo?
- How did they run their last training programme? Which step took the most effort or left learners stuck?
- What system or materials do they already use? What would count as an improvement?
- When is the pitch, and is it live or recorded?

## Earlier technical ideas for the class archive option only (unapproved)

- **One database:** a single PostgreSQL for training records, passages and vectors, instead of the doc's MariaDB + PostgreSQL + Redis split.
- **Direct upload instead of Zoom/Teams for the MVP:** resumable upload from phone or laptop, plus a record-in-browser button for classroom sessions. Video-tool connectors come later, only if a tender asks for them.
- **Retrieval (Tayyab's design):** per chunk, store raw text with page/timestamp, a short summary (embedded), the raw-text embedding, and a "particulars" column (section and rule numbers, circulars, acronyms, dates, names) extracted by an LLM. Search with embeddings, boost on particulars matches, then rerank. Settle against a keyword signal with a 50–100 question Hinglish test (good first job for ml-intern).
- **Embedding model:** BGE-M3 (BAAI, Jan 2024) is dated; pick by the same test from 3–4 current multilingual models. Check model-origin rules.

## Decisions

- 18 Dec: Reopen product discovery. Neither the institute scenario nor iGOT is a commitment. Disregard 22 and 3 for planning.
- 18 Dec: pitch material names no models, vendors or internals.

## Log

- 18 Dec 2026: Reviewed learner navigation evidence, product help and accessibility guidance. Revised the learner study after small-screen inspection. Fifteen scripted interaction checks passed at 320, 375 and 728 CSS pixels. The example uses temporary state and a silent illustration. No signed-in competitor trial, user testing or deployed app.

- 18 Dec 2026: Reviewed public product workflows, AI launches, packaging, source code and learning trials. Vacademy and Engageli overlap the archive proposal. Candidate to test with the buyer is a real task with separate assisted and independent results. No vendor trials, deployment, spend or approved scope.

- 18 Dec 2026: Corrected the brief after the meeting. Earlier entries record the assumptions at the time. No build started.

- 18 Dec 2026: Directory check found all 50 local Markdown link targets present. Updated status and separated the proposed demo from approved scope. External research claims were not rechecked.

- 18 Dec 2026: Rechecked the product critique. The friend's guess includes a unified session page (line 474) and a basic archive in Phase 1. The first pilot defers spoken explanations and automatic recording processing to Phase 2 (lines 1323–1325). Open question for the buyer: what does the trainer have to do after each class today? Scope remains open.

- 18 Dec 2026, night: line-by-line audit of the friend's doc against Dec 2026 practice → `audit/` (start with `audit/00-summary.md`). Findings back the proposals above; new items: build a custom app (not Frappe/Moodle), legacy Hindi font detection, quote-checked citations, AI-audio disclosure, consent design, ~6-week MVP plan in `audit/05-product-plan-risks.md`.

- 18 Dec 2026, late: reviewed the friend's doc in depth (20 problems found: frozen product on a yearly subscription, voice delayed to Phase 2, a full stack per client, two databases, Whisper, overbuilt modules). Discussed databases, Zoom/Teams and retrieval; proposals above. Next session: Tayyab approves or changes the proposals, then agree MVP scope and pitch date.

- 18 Dec 2026: PDF converted to `AI-LMS-Technical-Design-and-Implementation.md` (figures as images, Mermaid and text). Seven-pass competitor research → `reports/AI LMS competitor landscape India.md`.
