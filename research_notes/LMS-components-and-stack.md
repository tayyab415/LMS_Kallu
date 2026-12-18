# Components and technical choices for an AI-based LMS

Internal engineering note, 18 Dec 2026. [Market report](../reports/AI-LMS-market-and-product-research.md). No implementation choice approved.

## What we can actually inspect

| System | Evidence | Decision it informs |
|---|---|---|
| Vacademy | [Project README](https://github.com/Vacademy-io/vacademy_platform) describes React, Spring Boot services and PostgreSQL. In the pinned source, [FastAPI transcript notes](https://github.com/Vacademy-io/vacademy_platform/blob/93262eb4a16199e7ae6d90909a24d54b015723b7/ai_service/app/routers/transcript_notes.py#L1-L48) take transcript text. [Tutor compilation](https://github.com/Vacademy-io/vacademy_platform/blob/93262eb4a16199e7ae6d90909a24d54b015723b7/ai_service/app/routers/tutor.py#L216-L235) exposes a streamed teaching-plan operation and cost estimate. [Live runtime](https://github.com/Vacademy-io/vacademy_platform/blob/93262eb4a16199e7ae6d90909a24d54b015723b7/ai_service/app/routers/tutor_ws.py#L1-L15) separates REST session control from WebSocket audio, interruption, checks and board events. [Tests](https://github.com/Vacademy-io/vacademy_platform/blob/93262eb4a16199e7ae6d90909a24d54b015723b7/ai_service/tests/test_tutor_revisit_and_insights.py) describe revisiting weak concepts and fallback questions. | Prepare and review expensive material once. Save learner attempts separately. Bidirectional audio has a real purpose when a learner can interrupt. I read the code and did not execute it. The hosted version may differ. |
| Frappe Learning | [Repository](https://github.com/frappe/lms) and [maintainer notes](https://github.com/frappe/lms/blob/develop/AGENTS.md) describe a Frappe backend, Vue 3 UI, courses, batches and live classes. | Try it first if the pitch requires real batch administration. Check how much of the learner UI and attempt history can be adapted without maintaining a fork. |
| Moodle | [AI subsystem](https://moodledev.io/docs/4.5/apis/subsystems/ai) separates placement, action, manager and provider. [Placements](https://docs.moodle.org/502/en/AI_placements) control where actions appear. [Learning plans](https://docs.moodle.org/502/en/learning_plans) and [quiz reports](https://docs.moodle.org/503/en/mod/quiz/statistics) provide useful comparison points. | If the buyer already uses Moodle, check version and plugin privileges. Keep assessment policy independent of the model. |
| Open edX | [Architecture](https://docs.openedx.org/projects/edx-platform/en/latest/references/docs/README.html) describes Python, Django, JavaScript and a modular monolith with separate components. [Extension mechanisms](https://docs.openedx.org/projects/edx-platform/en/latest/concepts/extension_points.html) include plugins. [Aspects](https://docs.openedx.org/projects/openedx-aspects/en/latest/technical_documentation/decisions/0004_clickhouse.html) documents the ClickHouse analytics decision. | Consider extension for an established course operation. Reporting at scale is a separate decision from storing attempts for one pilot. |
| Duolingo | Its [engineering explanation](https://blog.duolingo.com/ai-and-video-call/) describes structured prompts and extracting selected facts from the transcript for subsequent calls. [Earlier partnership](https://openai.com/index/duolingo/) identifies GPT-4 for the initial Max features. | Store a small, inspectable record of mistakes and evidence. A historical model disclosure says little about today's production routing. |

Sana, Coursera and 360Learning documentation establishes visible behaviour. I could not verify their full private model routing, databases or deployment topology. Procurement and engineering decisions should not depend on guesses about them.

## Choose the delivery mode first

| Situation | Candidate | First technical check |
|---|---|---|
| Buyer keeps an existing LMS | External activity with [LTI 1.3 and Advantage](https://www.1edtech.org/standards/lti/suggested-lti-advantage-requirements-rfps) where supported. Deep Linking selects the activity, Names and Role Provisioning supplies roster context, Assignment and Grade Services returns a score. | Can an admin register the tool and approve the needed services? Launch as trainer and learner. Retry returning a score without duplicating it. |
| Buyer needs a new operational LMS | Trial the same class, assignment, retake and export in Frappe Learning and Moodle. Consider Open edX for a buyer already invested in its course workflow. | Retain old results after a revision and export individual attempts. Check upgrade and licensing constraints before forking. |
| Buyer wants to see a new teaching interaction | A small standalone web prototype with a trainer, learner and results view. | Can a trainer publish, a learner submit and the trainer inspect a result after reload? Clearly disclose any simulated integration. |
| Buyer needs portable questions only | Check [QTI](https://www.1edtech.org/standards/qti) versions and item types. For deterministic branching, inspect [H5P Branching Scenario](https://h5p.org/branching-scenario). | Round-trip a real item including partial credit, media and feedback. A package import is a different capability from a live tool launch. |

## Smallest stack I would test for the standalone option

Proposed only. Use a TypeScript web UI, a Python API and a worker from the same codebase, PostgreSQL for durable state, private object storage for originals. Keep the worker optional until a slow job exists. Run locally with synthetic material. Host and provider decisions wait for actual buyer constraints.

| Component | First implementation to test | Failure case that matters |
|---|---|---|
| Identity and access | Store organisation, enrolment, role and source permissions. Filter before retrieval and check again when opening a citation. Use [PostgreSQL row policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) as a second check under a restricted app role. | Access revoked after a chat. Old file links, cached answers and exports must respect it. Table owners usually bypass row policies. |
| Document intake | Save original bytes, hash, edition, effective date and page. Compare plain extraction with [Docling's page and bounding-box provenance](https://docling-project.github.io/docling/reference/docling_document/) on tables and scans. Route unclear text to review. | A table heading is detached from an exception or a Hindi font produces broken text. |
| Search | Start with the exact approved snippet for a small task. For larger libraries compare full-text, embeddings and [hybrid search with pgvector](https://github.com/pgvector/pgvector) against Tayyab's summary and particulars design on identical questions. | Same rule number in two editions, or a mixed-language paraphrase. Measure whether the correct page appears before generation. |
| Tutor | Separate explain, hint and assessment modes. Give the model approved evidence and source IDs. Check quoted text and ask reviewers whether it supports the answer. Withhold the key during independent attempts. | A valid link points to an unrelated clause. A prompt inside a PDF tries to change the assessment. |
| Course authoring | Generate a draft with objective, evidence, decision, distractors, answer key and feedback. Require trainer approval and preserve the approved version. | The question accidentally gives away the answer or the key omits an exception. |
| Practice and grading | Use deterministic rules for fixed answers. Put uncertain free-text judgements in a trainer queue. Save the original attempt, hint requests, retries and fresh check independently. | Fluent wrong answer, correct alternative wording, model outage or double submission. |
| Adaptation | Begin with trainer-defined misconception tags mapped to follow-up cases. Add a delayed check with altered facts. | A wrong answer caused by a defective question gets mislabelled as a weak learner. Allow correction and rescoring. |
| Media and speech | If needed, compare manual transcript upload against [Sarvam batch transcription](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/batch-api) with speaker labels and timestamps. Start with push-to-talk. Reserve WebSockets for interruption and live audio. | Two speakers overlap or switch languages around a number. Verify playback at the evidence, not transcript quality alone. |
| Reporting | Query attempts directly. Show assigned, attempted, assisted, independently passed, unattempted and disputed results by objective. Allow drill-down to source edition and attempt. | A successful retry overwrites an initial failure or a nonparticipant vanishes from the denominator. |
| Operations | Store job status, idempotency key, provider, prompt version, input size, latency, usage and redacted error. Keep text, embedding, transcription and speech adapters separate. | A retried job duplicates cost or republishes an old version. Reject stale results. |

### What to persist

A course version references its approved source editions. An assignment points to a course version and an enrolled learner. Each case has a stable objective, evidence span, rubric version and difficulty tag. Each attempt records the case version, response, hint exposure, time and result. A reviewer correction appends a new decision with a reason. A new edition creates a new assignment where needed. Historical records keep their original context.

### What to measure before choosing models

Use a fixed set of training materials and hold out entire documents or topics. Compare identical questions and permissions. Record source retrieval, supported answers, correct refusals, hint leakage, grader agreement with independent reviewers, latency and cost per completed assignment. Separate questions that require exact identifiers from paraphrases and cross-language queries. Compare against a simple baseline. No model has won this evaluation.

For speech, price actual audio minutes, synthesized characters and retries. For authoring, divide processing spend plus reviewer time valued at an agreed rate by approved lessons. For tutoring, include abandoned sessions in total spend. For outcomes, use the cost per independent pass alongside the pass rate and missing attempts. These are proposed accounting units, not price quotes.

Defer a dedicated vector service, custom conferencing, autonomous certification decisions, broad integrations and separate analytics infrastructure until a specific constraint justifies them. No hosting region, compliance status or vendor accuracy is assumed.
