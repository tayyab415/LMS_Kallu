# AI-based LMS: technical design, implementation and user experience

*Dec 15, 2026 · Nikunj*

## Purpose and scope

We will build the platform by pairing an open-source LMS core with our own AI service, hosted on a MeitY-empanelled cloud or State Data Centre (SDC), and deliver it in five phases. This document explains how it will be built, how it works and what each user experiences.

It covers both lines of the requirement:

| Line item | What is asked | Billing |
|---|---|---|
| AI-based LMS application | Manage training sessions, with multi-modal chat, voice explanations, archive of class and study material, and third-party integrations | Annual subscription |
| Cloud infrastructure for the LMS and its data | MeitY-approved cloud or SDC | Per year |

Decisions taken so far:

| Topic | Decision |
|---|---|
| Build approach | Open-source LMS core plus a separate AI service, joined by single sign-on and APIs |
| LMS core | Frappe Learning or Moodle 5.x, chosen by a proof of concept in Phase 0 |
| Deployment | One separate installation per client on a MeitY-empanelled cloud or SDC; deployed once, then security and bug fixes only |
| AI hosting | Chosen per client: self-hosted models, hybrid, or frontier model APIs with no GPUs in the installation |
| Launch languages | English and Hindi, for chat and voice |
| Session types | Live online classes, in-person classroom sessions and self-paced courses, each handled separately |

Points not yet confirmed, such as what the quantities 22 and 3 count, are listed under Risks and open items.

## What an LMS is

A learning management system (LMS) is software that plans, delivers, tracks and records training. Trainers use it to publish courses and run sessions. Learners use it to study, attend and take assessments. Administrators use it to manage users and report on results.

### Standard components

Almost every LMS has these building blocks. Modules 2 to 9 of this design reuse them from an existing LMS core.

| Component | What it does |
|---|---|
| Users and roles | Accounts, roles (learner, trainer, admin), groups, login |
| Courses and content | Courses split into sections and lessons; files, video, SCORM packages, pages |
| Enrolment and batches | Who takes which course, alone or as a group with dates |
| Scheduling and live classes | Calendar, links to video-meeting tools |
| Attendance | Who attended which session |
| Assessments | Quizzes, assignments, question bank, grading, gradebook |
| Progress and completion | Lesson and course completion rules, progress tracking |
| Certificates and badges | Proof of completion, often with verification |
| Communication | Announcements, forums, messages, notifications |
| Reports | Enrolment, completion, attendance and results reports |
| Administration and integrations | Settings, branding, plugins, APIs, single sign-on |

### Popular examples

| LMS | Type | Typical use |
|---|---|---|
| Moodle | Open source (GPL) | Universities, schools, government training; the most widely used open-source LMS |
| Canvas LMS | Open-source core (AGPL), mostly used as a hosted service | Universities |
| Open edX | Open source (AGPL) | Large online course platforms (MOOCs) |
| Frappe Learning | Open source (AGPL) | Lighter course and batch-based training; Indian developer |
| Sakai, Chamilo, ILIAS | Open source | Universities and organisations with in-house IT teams |
| Blackboard Learn, D2L Brightspace | Commercial | Universities |
| Docebo, Cornerstone, TalentLMS, SAP SuccessFactors Learning | Commercial, cloud | Corporate training |
| Google Classroom | Free with Google Workspace | Schools; simple assignments and classes |
| SWAYAM, DIKSHA | Indian government platforms | National online courses (SWAYAM) and school-education content (DIKSHA) |

These platforms manage training well but treat material as files to download. Google's [NotebookLM](https://blog.google/technology/google-labs/notebooklm-video-overviews-studio-upgrades/) shows the other half: an AI that answers from a set of sources with citations and turns them into audio and study aids. This product combines the two.

## Product overview

The platform turns every course's material and class recordings into an AI study assistant that learners can question, listen to and revise from, in English or Hindi. It has two halves:

- **Training management (the LMS core).** Organisations, users, courses, batches, session schedules, attendance, quizzes, grading, certificates and reports. This is a solved problem, so we take it from a proven open-source LMS rather than writing it.

- **AI study assistant (the AI service we build).** Modelled on Google's NotebookLM: each course or batch gets a workspace of sources. Learners chat with those sources and get answers with citations, by text, voice or image. They can also generate audio explanations, summaries, quizzes and flashcards from the same material.

The platform handles three kinds of training session, each with its own flow:

| Session type | What the platform does | What goes into the archive |
|---|---|---|
| Live online class | Schedules the class, creates the meeting link, takes attendance from the video tool, pulls the recording afterwards | Recording, transcript, AI summary with chapters, draft quiz |
| In-person classroom session | Schedules venue and trainer, takes attendance by QR code or the trainer's roll call, collects the trainer's slides and notes | Slides, notes, optional audio recording with transcript and summary |
| Self-paced course | Delivers modules of video, documents, SCORM packages and quizzes, and tracks progress to completion | All course material, indexed for the AI assistant |

In all three, the archived material feeds the same AI workspace. A learner who missed a live class can ask what was covered and get an answer that cites the recording's timestamps.

## System architecture

The LMS core and the AI service run side by side behind one login, and both keep their data inside the MeitY-empanelled cloud.

![Figure 1: System architecture. Each client gets its own installation inside the MeitY cloud](assets/fig1-system-architecture.png)

*Figure 1: System architecture. LMS core, AI service and models inside the MeitY cloud.*

Figure title: **Each client gets its own installation inside the MeitY cloud.** Highlighted: the AI service we build. Dashed: external AI APIs, used only in hybrid or API-only mode.

```mermaid
flowchart TB
    Users["<b>Users</b><br/>Learners, trainers, admins<br/>Web and PWA, English and Hindi"]
    ThirdParty["<b>3rd-party integrations</b><br/>Video tool, directory, HRMS<br/>Email, SMS, WhatsApp"]
    ExtAI["<b>External AI APIs</b><br/>Frontier and Indian APIs<br/>Hybrid or API-only mode"]

    subgraph Install["One client installation: MeitY-empanelled cloud or SDC"]
        Edge["<b>Edge: WAF, load balancer, Keycloak SSO</b><br/>One login, shared by the LMS and the AI service"]
        LMS["<b>LMS core</b><br/>Frappe Learning or Moodle<br/>Courses, batches, sessions<br/>Attendance, quizzes, grades"]
        AI["<b>AI service</b><br/>Python, FastAPI<br/>Grounded chat with citations<br/>Audio, quizzes, summaries"]
        GW["<b>Model gateway</b><br/>LiteLLM<br/>Routes each call by the<br/>client's AI hosting mode"]
        LMSDB["<b>LMS database</b><br/>One per installation<br/>Users, courses, grades<br/>Attendance, certificates"]
        AIDS["<b>AI data stores</b><br/>PostgreSQL + pgvector<br/>Object storage: files, audio<br/>Redis job queue"]
        Models["<b>Self-hosted models</b><br/>GPU nodes (not in API-only)<br/>LLM and embeddings<br/>Speech-to-text, TTS"]
    end

    Users --> Edge
    ThirdParty <--> Edge
    Edge --> LMS
    Edge --> AI
    LMS <--> AI
    AI --> GW
    LMS --> LMSDB
    AI --> AIDS
    GW --> Models
    GW -. "if mode allows" .-> ExtAI

    style AI fill:#d6e2ee,stroke:#2f7de1,stroke-width:2px
    style ExtAI stroke-dasharray: 5 5
```

<details>
<summary>Text description of Figure 1</summary>

- Outside the installation: **Users** (learners, trainers, admins; web and PWA; English and Hindi), **3rd-party integrations** (video tool, directory, HRMS, email, SMS, WhatsApp) and **External AI APIs** (frontier and Indian APIs; dashed box, hybrid or API-only mode only).
- Inside one client installation (MeitY-empanelled cloud or SDC):
  - **Edge** (WAF, load balancer, Keycloak SSO): one login shared by the LMS and the AI service. Users connect to it; 3rd-party integrations connect to it in both directions.
  - The edge feeds the **LMS core** (Frappe Learning or Moodle: courses, batches, sessions, attendance, quizzes, grades) and the **AI service** (highlighted; Python, FastAPI: grounded chat with citations, audio, quizzes, summaries). LMS core and AI service talk in both directions.
  - The AI service calls the **Model gateway** (LiteLLM), which routes each call by the client's AI hosting mode.
  - LMS core → **LMS database** (one per installation: users, courses, grades, attendance, certificates).
  - AI service → **AI data stores** (PostgreSQL + pgvector, object storage for files and audio, Redis job queue).
  - Model gateway → **Self-hosted models** (GPU nodes, not in API-only mode: LLM and embeddings, speech-to-text, TTS).
  - Model gateway → External AI APIs, dashed, "if mode allows".

</details>

Users and integrations come in through the edge. The LMS core manages training; the AI service handles all AI work and reaches models only through the model gateway, which sends each request to a self-hosted model, or to an external API when the client's AI hosting mode allows it.

## Components and technology stack

Every component is open source and self-hostable, so the whole platform can run inside a MeitY-empanelled cloud with no dependency on a foreign SaaS service. Items marked candidate are confirmed by the Phase 0 tests.

| Layer | Choice | Why |
|---|---|---|
| LMS core | [Frappe Learning](https://frappe.io/learning) (AGPL-3.0) or [Moodle 5.x](https://docs.moodle.org/500/en/AI_subsystem) (GPL-3.0) | Courses, batches, live classes, attendance, quizzes and certificates already exist. Frappe is written in Python, like the AI service. Moodle is the most widely used LMS in Indian institutions. |
| AI service | Python with FastAPI, reusing ideas and code from [Open Notebook](https://github.com/lfnovo/open-notebook) (MIT) | Python has the strongest AI libraries. Open Notebook already does source-grounded chat and multi-speaker audio overviews. |
| User interface | The LMS's own web UI, with an AI workspace and chat panel embedded in course pages; installable as a progressive web app (PWA) | One app for users; no separate login. A PWA works on phones without app-store releases. |
| Identity and login | [Keycloak](https://www.keycloak.org/) (OpenID Connect and SAML) | One login across LMS and AI service. Each client's installation connects its own directory (LDAP, Active Directory, Parichay). |
| Relational database | The LMS's database (MariaDB for Frappe, PostgreSQL for Moodle); PostgreSQL for the AI service | Each half keeps its own database, so either can be upgraded without touching the other. |
| Vector search | pgvector inside the AI service's PostgreSQL | Search over course material without running a separate vector database. |
| File and media storage | S3-compatible object storage from the cloud provider, or MinIO on an SDC | Holds documents, recordings and generated audio; supports versioning and an encryption key per installation. |
| Background jobs | Redis with Celery workers | Parsing, transcription, indexing and voice generation run as queued jobs, so the app stays fast. |
| Model gateway | [LiteLLM](https://github.com/BerriAI/litellm) | One API for every model. It sends each request to a self-hosted model or an approved API, following the client's AI hosting mode, and records usage per feature and user. |
| Language model | Open-weight model served with [vLLM](https://github.com/vllm-project/vllm) on GPU (candidate: Llama, Qwen, Gemma or Sarvam family, chosen by a Hindi test in Phase 0) | Keeps data inside the cloud; vLLM serves many users on one GPU. In API-only mode, frontier model APIs (OpenAI, Anthropic, Google, or through Azure, AWS Bedrock or Google Vertex) take its place. |
| Embeddings | Multilingual embedding model, for example BGE-M3 (candidate) | Matches Hindi and English questions to material in either language. |
| Speech-to-text | Whisper large-v3 and AI4Bharat IndicConformer, self-hosted (candidate); [Bhashini](https://github.com/bhashini-dibd/ulca) or [Sarvam](https://www.sarvam.ai/apis/speech-to-text) as approved fallbacks | Transcribes recordings and spoken questions in English, Hindi and mixed Hindi-English. |
| Text-to-speech | AI4Bharat Indic Parler-TTS, self-hosted (candidate); Bhashini or Sarvam as approved fallbacks | Natural English and Hindi voices for explanations and audio overviews. |
| Document parsing | Docling or Unstructured, with Tesseract OCR | Reads PDF, Word, PowerPoint and scanned pages, keeping page numbers for citations. |
| Live video | The client's video tool (Zoom, Microsoft Teams, Google Meet) or self-hosted BigBlueButton or Jitsi (to confirm) | Recordings must come back to our archive; a self-hosted tool keeps them inside the MeitY cloud. |
| Operations | Kubernetes with Helm, Prometheus, Grafana and Loki | Standard deployment, scaling, monitoring and logs on any empanelled cloud. |

## How it works

Every AI feature runs on the same base: material is indexed once per course, and every answer is built only from that course's indexed material, with citations back to the page or timestamp.

### Material ingestion

1. A trainer uploads a file (PDF, Word, PowerPoint, image, audio, video) or adds a link, or a class recording arrives from the video tool.

2. The file is stored in object storage in the installation's encrypted storage, and a background job starts.

3. Documents are parsed to text, with page numbers kept. Scanned pages go through OCR. Images and diagrams are given a text description by a vision-capable model.

4. Audio and video are transcribed, with timestamps on every sentence.

5. The text is split into passages and turned into multilingual embeddings. Each passage is tagged with course, batch, file version and source.

6. The source shows as Ready in the course workspace and can be cited from then on.

### Grounded chat (multi-modal)

1. A learner asks in the course workspace by typing, speaking or attaching an image, in English or Hindi.

2. Speech is transcribed. An image is described, and the description is added to the question.

3. The AI service searches only the passages this learner is allowed to see: the courses and batches they are enrolled in.

4. The model gateway sends the question and the best passages to the language model set by the client's AI hosting mode: self-hosted, or a frontier model API.

5. The answer comes back with numbered citations. Each one opens the page of the document, or plays the recording from that timestamp.

6. If the material does not cover the question, the assistant says so instead of guessing.

7. The learner can tap Listen to hear the answer read in English or Hindi.

### Voice explanations and audio overviews

1. A trainer or learner picks sources and a format: a short spoken explanation of one topic, or a two-voice audio overview (podcast style) of a module.

2. The language model writes a script from those sources only.

3. Text-to-speech reads the script in the chosen language and voices.

4. The audio file is saved to the course archive with its script and source list. A trainer-made audio overview can be published to the whole batch.

### From session to archive

1. The trainer schedules a session in the LMS and marks it as live online or in person.

2.

**Live online:** the LMS creates the meeting through the video tool's API. Attendance (join time, leave time, minutes) comes back from the tool. After the class, the recording is pulled automatically.

3.

**In person:** learners check in by scanning the session's QR code, or the trainer marks attendance. The trainer uploads slides and notes, and can upload an audio recording.

4. The recording or material goes through ingestion. The AI drafts a summary with chapters, key points and a quiz.

5. The trainer reviews and edits the drafts, then publishes them to the batch.

6. The session page becomes a permanent archive entry: recording, transcript, summary, material and quiz, all searchable and all usable by the chat.

Self-paced courses skip the scheduling steps: the trainer builds modules, the material is ingested, and progress and quiz results are tracked per learner.

## Module-by-module design

The product is built as 16 modules in three layers. Modules 2 to 9 are standard LMS functions reused from the LMS core. Modules 10 to 14 are the AI layer we build. Modules 1, 15 and 16 make each installation deployable, connected and secure.

| # | Module | Layer | Source |
|---|---|---|---|
| 1 | Deployment and environment | Platform | We build (installer, configuration) |
| 2 | Login, users and roles | LMS basics | LMS core + Keycloak |
| 3 | Courses and content | LMS basics | LMS core |
| 4 | Batches and enrolment | LMS basics | LMS core |
| 5 | Sessions and scheduling | LMS basics | LMS core + we extend |
| 6 | Attendance | LMS basics | LMS core + we extend |
| 7 | Assessments and grading | LMS basics | LMS core |
| 8 | Progress, certificates and reports | LMS basics | LMS core + we extend |
| 9 | Notifications and communication | LMS basics | LMS core + we extend |
| 10 | Content ingestion and archive | AI layer | We build |
| 11 | AI tutor | AI layer | We build |
| 12 | Voice | AI layer | We build |
| 13 | Studio | AI layer | We build |
| 14 | Model serving and AI gateway | AI layer | We set up (open source) |
| 15 | Third-party integrations | Platform | We build connectors |
| 16 | Infrastructure, security and compliance | Platform | We set up |

### Module 1: Deployment and environment

**Purpose.** Build, configure and run a complete, isolated installation of the product for each client on a MeitY-empanelled cloud or SDC, the same way every time. Deployment happens once; afterwards only security and bug fixes are applied.

**Each client gets** a staging and a production environment, each containing:

| Part | Technology |
|---|---|
| Network | Private network, load balancer, web application firewall, TLS, DNS for the client's address |
| Compute | Kubernetes cluster: CPU nodes for apps; GPU nodes for models (not in API-only mode) |
| Apps | LMS core, AI service API, background workers, Keycloak |
| Models | vLLM, embedding model, speech-to-text, text-to-speech (self-hosted and hybrid modes) |
| Data | LMS database, PostgreSQL with pgvector, Redis, S3-compatible object storage |
| Operations | Prometheus, Grafana, Loki, backups |

#### Components we build

1.

**Infrastructure as code (Terraform):** creates network, cluster, GPU pool, databases, storage, DNS and backups; repeatable, and reversible for teardown.

2.

**Application package (Helm chart):** installs all services with pinned versions; runs database migrations and creates the first admin account.

3.

**Client configuration file:** domain, branding, languages, AI hosting mode and per-job model routes, model sizes, integration endpoints, usage limits.

4.

**Secrets:** generated per installation and kept in a vault or sealed secrets, never in code or configuration.

5.

**Private image registry:** container images and model files mirrored into the installation, so installs and recovery work without public internet access; an offline bundle for restricted SDCs.

6.

**Deployment pipeline:** provision, install, migrate and seed, automatic smoke tests (login, upload, chat, voice), client acceptance on staging, then the same versions to production.

7.

**Fixes and rollback:** a fix is a new image version, applied to staging then production; Helm rolls back in one step.

8.

**Backup and recovery:** point-in-time database backups, versioned object storage, a tested restore script, full rebuild from Terraform and Helm.

9.

**Monitoring:** health, errors, GPU load, disk and backup status, with alerts to the client admin and our support team where permitted.

10.

**Usage counters:** AI requests, transcription minutes, audio generated and storage, recorded by the gateway and job logs; limits enforced at the gateway.

11.

**Lifecycle switches:** read-only mode, full data export in open formats, teardown script.

**Deployment steps:** write the configuration file; run the pipeline for staging; client tests and signs off; run the pipeline for production; hand over runbooks for restart, backup, restore, fix and rollback.

**Open items:** whether installations can reach the internet or must install fully offline; whether health alerts may be sent to our support team.

### Module 2: Login, users and roles

**Purpose.** Decide who can sign in, how, and what each person can see and do, with one login across the LMS core and the AI service.

**Core choice:** Keycloak is the single login system in each installation. Neither the LMS nor the AI service checks passwords; both trust Keycloak, which provides single sign-on, MFA, password rules, lockout and directory connections.

| Login method | For whom | How it works |
|---|---|---|
| Client directory (LDAP or Active Directory) | Client staff | Keycloak checks the password against the directory; no new password |
| External single sign-on (SAML or OpenID Connect) | Clients on Microsoft Entra, Google Workspace, or a government SSO such as Parichay | Keycloak hands login to that system and trusts its answer |
| Local accounts | External trainees, guest trainers | Email and password in Keycloak, with password rules |
| One-time code (optional) | Low-tech users | Code by email or SMS |

| Role | Can do |
|---|---|
| Learner | Join sessions, study enrolled courses, use the AI on those courses only |
| Trainer | Create and run their batches and sessions, upload material, review and publish AI drafts |
| Evaluator (optional) | Grade assignments and evaluations |
| Client admin | Manage users, roles, batches, branding, integrations, AI limits |
| Support (our team) | Emergency access only: off by default, MFA, every action logged |

**Two layers of access:** the role decides what kind of action a person can take; the scope (courses and batches they are enrolled in or teach) decides which data it applies to. The AI service enforces the same scope.

#### Login flow

1. User opens the LMS and is redirected to Keycloak (OpenID Connect, authorization code with PKCE).

2. They sign in; admins also give an MFA code.

3. Keycloak issues a short-lived signed token with user ID, roles and preferred language.

4. The LMS creates the user on first login, or updates name, department and role.

5. The AI panel calls the AI service with the same token; the AI service verifies it and fetches the user's enrolments from the LMS, cached briefly.

6. Sign-out ends the session in both.

**Provisioning:** automatic on first login for directory and SSO users; bulk CSV import; scheduled directory sync so leavers are disabled; directory groups mapped to roles in the configuration file.

**Security settings:** access tokens of 5 to 15 minutes with refresh tokens; configurable idle timeout; lockout and brute-force detection; MFA required for admins and support; login and admin events to the audit log; minimal profile data (name, email, employee ID, department, preferred language).

**Build:** a login page in client branding (English and Hindi); a hook in our Frappe app, or role sync in our Moodle plugin, to create users and map roles; token verification plus enrolment lookup in the AI service.

**Open items:** login method per client; whether outside learners self-register; MFA for all users or admins only; whether Parichay supports standard SAML or OpenID Connect.

### Module 3: Courses and content

**Purpose.** Let trainers build courses and upload material, store and deliver it safely to enrolled learners, and hand every published file to the AI pipeline (Module 10).

**Structure:** Frappe Learning uses Course, Chapter, Lesson; Moodle uses Course, Section, Activity or resource. Lessons carry completion rules (Module 8).

| Type | Examples | How learners see it | Sent to the AI pipeline |
|---|---|---|---|
| Documents | PDF, Word, PowerPoint | In-browser viewer; Office files converted to PDF on upload (LibreOffice worker) | Yes, with page numbers |
| Video | MP4 | Streamed from object storage; optional adaptive streaming (HLS) for slow connections | Yes, via transcript |
| Audio | MP3, recordings | In-page player | Yes, via transcript |
| Text pages | Written in the LMS editor | Rendered page | Yes |
| Images | Diagrams, photos | Inline | Yes: OCR and description |
| SCORM | Existing e-learning packages | SCORM player | Partly: extractable text |
| Interactive (Moodle) | H5P | H5P player | Not at first |
| External links | YouTube, websites | Embedded or linked | Only if the client allows external content |

**Storage and delivery:** files in S3-compatible object storage (Moodle object-storage plugin; Frappe S3 add-on to verify in Phase 0); served through short-lived signed links only to enrolled users; view-only or downloadable per file.

**Upload checks (trust boundary):** allowed types only, size limit per type, ClamAV virus scan before storing, real file type checked (not just the extension), rejections reported with a reason.

**Versions:** replacing a file keeps the old version; the AI index swaps old passages for new; unpublishing or deleting removes them from the index; drafts are indexed but visible only to trainers.

**Link to the AI pipeline:** on upload or publish, the LMS raises an event (a document event in our Frappe app, or an event observer in our Moodle plugin) carrying file ID, course, batch, visibility and language. The AI service queues ingestion and reports Processing, Ready or Failed, shown next to the file. Each file carries a language tag: English, Hindi or mixed.

**Build:** upload-to-AI event hook and status display; virus and type checks where the core falls short; Office-to-PDF worker; optional video conversion.

**Open items:** file sizes and video volume per client; a shared content library or per-course material; whether external links are allowed; existing content to migrate.

### Module 4: Batches and enrolment

**Purpose.** Group learners, link them to courses and trainers, and record who belongs where. This record is the scope every other module uses, including the AI.

| Term | Meaning | Frappe Learning | Moodle |
|---|---|---|---|
| Course | The content (Module 3) | Course | Course |
| Batch | Learners taking courses together, with dates, trainers and a schedule | Batch, built in | A group inside the course, or a course copy per batch (decide in Phase 0) |
| Program | Courses in order; the next unlocks when the previous is done | Program, built in | Completion conditions and restrictions |
| Self-paced enrolment | One learner, no batch schedule | Course enrolment | Course enrolment |

**Records:** Batch (name, courses, start and end dates, trainers, evaluators, capacity, type: scheduled or self-paced). Enrolment (user, batch or course, status, dates). Status is one of Invited, Active, Completed, Suspended or dropped, Expired.

**Enrolment methods:** manual by admin or trainer; bulk CSV; directory group sync (a directory group mapped to a batch, so joiners and leavers update automatically); self-enrolment, open or with approval, if allowed; invite link with expiry.

**Rules:** capacity per batch; program order locks later courses; one active batch per course per learner unless the client allows more.

#### AI scope (main technical piece)

1. Every passage in the AI index carries a course ID; batch-specific items (recordings, batch notes, published overviews) also carry a batch ID.

2. A learner's allowed set = courses and batch IDs from their active enrolments; a trainer's = the batches they teach plus draft content.

3. The AI service fetches the allowed set from the LMS API and caches it for a few minutes.

4. Any enrolment change raises an event that clears the cache immediately, so a dropped learner loses access at once.

| Event | Used by |
|---|---|
| Learner enrolled | Welcome notification (Module 9), calendar invites (Module 5) |
| Status changed | AI scope refresh, progress and reports (Module 8) |
| Batch dates or trainers changed | Schedule (Module 5), notifications (Module 9) |

**Build:** enrolment-change events and the scope API; directory group to batch sync where the core's falls short; the access rule after a batch ends.

**Open items:** access to material, recordings and AI after a batch ends; more than one batch of the same course per learner; whether self-enrolment is allowed; direct mapping of directory groups to batches.

### Module 5: Sessions and scheduling

**Purpose.** Schedule and run three kinds of training session, each with its own flow; every finished session becomes an archive entry that feeds the AI.

| Type | What it is | Example |
|---|---|---|
| Live online class | Trainer and learners at the same time, over video | A 2-hour lecture on Zoom or BigBlueButton, recorded |
| In-person classroom session | Trainer and learners at the same time, in one room | A workshop with QR check-in and slides uploaded after |
| Self-paced course | No live class; learners work through material in their own time | A compliance course of videos, PDFs and quizzes, due in 4 weeks |

**Session record:** batch, type, title, date and time (IST), duration, trainers, meeting link or venue, linked material, recording on or off, status (Scheduled, Live, Ended, Archived, Cancelled, Rescheduled).

**Scheduling:** one-off and repeating sessions; clash checks for trainer, room and batch; in-app calendar plus .ics email invites; rescheduling updates invites and notifies.

#### Live online class

| Video tool | Where recordings first land | Support |
|---|---|---|
| BigBlueButton or Jitsi (self-hosted) | Inside the installation | Moodle: BigBlueButton in core; Frappe: we build the connector |
| Zoom | Zoom cloud | Frappe built in; Moodle plugin |
| Google Meet | Google Drive | Frappe built in |
| Microsoft Teams | Microsoft cloud | We build the connector |

1. Creating the session calls the video tool's API to create the meeting; the link is stored.

2. Reminders go out (Module 9); users join from the session page, signed in.

3. After the class, the tool's webhook (or our polling worker) reports the recording ready.

4. Our worker copies the recording into object storage and, if configured, deletes the vendor copy (recordings on Zoom, Meet or Teams first sit outside the MeitY cloud).

5. Attendance (Module 6), ingestion (Module 10) and AI drafts (Module 13) are triggered.

#### In-person session

1. Session created with venue and room (venue list per client for clash checks).

2. A QR code whose token changes every few minutes and only works during the session.

3. Learners scan to check in, or the trainer marks attendance on a phone.

4. The trainer uploads slides and notes; optional audio recorded in the browser or uploaded later, then ingested like an online recording.

**Self-paced course:** an availability window and optional chapter deadlines; progress-driven (Module 8); optional live doubt-clearing sessions attached as live online classes.

**After a session:** one session page holds details, attendance, recording, transcript, AI summary with chapters, material and quiz, all searchable and citable by the AI tutor.

**Build:** in-person type with venues and QR check-in, recording copy into storage, repeating sessions and .ics if missing, BigBlueButton or Jitsi connector for Frappe, the session archive page, lifecycle events, browser audio recorder.

**Open items:** video tool per client; hybrid sessions (classroom plus online at once); managed venues or free-text location; recording default and consent; whether recordings may stay in vendor clouds.

### Module 6: Attendance

**Purpose.** Record who attended each live online and in-person session from different sources as one consistent record, which feeds reports, alerts, completion rules and certificates. Self-paced courses use progress instead.

**Record per learner per session:** status (Present, Late, Partial, Absent, Excused), source (video tool, QR check-in, trainer roll call), join time, leave time, minutes, and who marked or edited it with a reason.

**Status rules (per client configuration):** Present if attended at least X% of the session; Late if joined more than Y minutes after the start; Partial below the threshold; Excused set by the trainer with a reason.

#### Live online (automatic)

1. When the session ends, a worker fetches the participant report from the video tool (Zoom participant API, BigBlueButton analytics, Google Meet attendance report).

2. Participants are matched to LMS users by email, which works because they joined signed in through the LMS.

3. Unmatched entries (guests, renamed users, dial-ins) go to a list for the trainer to resolve.

4. Rejoins are merged into one record with minutes counted once.

5. Status rules apply; the draft appears on the session page.

#### In person (QR, with roll call as fallback)

1. The trainer's screen shows a QR code that changes every 30 to 60 seconds.

2. Learners scan while signed in; the server accepts only a current token, during the session, for an enrolled learner, once.

3. Optional checkout scan for partial attendance.

4. A roll-call screen on the trainer's phone covers learners without smartphones.

5. Optional anti-proxy measures: trainer confirms the list at the end; location check only if the client wants it.

**Corrections and locking:** trainers can edit any entry, with old value, new value and reason in the audit log; attendance locks after a set time (for example 48 hours) and only a client admin can reopen it; optional learner correction requests.

**Outputs:** session sheet, learner history, batch view, CSV or Excel export, low-attendance alerts (Module 9), minimum attendance for certificates (Module 8).

**Build:** on Frappe: QR check-in, roll call, status rules, unmatched resolution, corrections with audit, locking, exports (live-class attendance from Zoom and Meet is built in). On Moodle: automatic import from the video tool into the attendance plugin, rotating QR if the plugin's check-in falls short.

**Open items:** thresholds per client or fixed; location check; checkout scan; who may edit attendance; hybrid sessions with two sources.

### Module 7: Assessments and grading

**Purpose.** Test what learners have learned, grade it and keep the results, which feed completion, certificates and reports.

| Type | Graded by | Frappe Learning | Moodle |
|---|---|---|---|
| Quiz | Automatic | Built in | Built in (deep) |
| Assignment | Trainer or evaluator, optional rubric | Built in | Built in |
| Practical evaluation or viva | Evaluator in a booked slot | Built in | Plugins, or assignment with offline grading |
| Pre-test and post-test | Automatic | Quiz pair | Quiz pair |
| Practice quiz | Ungraded, made by the AI (Module 13) | We build | We build |
| Coding exercise | Automatic, by test cases | Built in | Plugins |
| Feedback form | Ungraded | To check | Built in |

**Question types:** single choice, multiple choice, true/false, short answer, numeric, matching, open-ended. Frappe supports single, multiple, open-ended and coding; Moodle supports all and more.

**Question bank:** questions per course, tagged by topic, difficulty and language; random draws per attempt; English and Hindi versions of a question; each question records its origin (trainer, imported, or AI-drafted with a link to its source passage).

**Quiz settings:** time limit, attempts, pass mark, shuffling, open and close dates, when answers are revealed. Integrity options: shuffling, random draws, time limit, one attempt at a time, optional camera proctoring.

#### Grading flow

1. Answers autosave every few seconds, so a dropped connection loses nothing.

2. Objective questions are graded on submission.

3. Open answers and assignments go to the trainer's grading queue, with a rubric if set.

4. Regrades keep a history of who changed what and why.

5. Final grades go to the gradebook, triggering completion (Module 8) and a result notification (Module 9).

**Gradebook:** Moodle has a full weighted gradebook in core. Frappe describes none; if clients need weighted totals, we build a simple one.

**AI-drafted questions:** they land in the question bank marked Draft, AI-generated with the source passage; only trainer-approved questions can be used in graded quizzes; practice quizzes can use them directly.

**Accessibility:** screen-reader and keyboard friendly; extra time per learner.

**Build:** bilingual question versions; question tags where missing; a simple weighted gradebook on Frappe if required; AI question import with source links; practice quizzes; results export.

**Open items:** which assessment types clients need; camera proctoring; weighted gradebook or pass/fail; whether every question must exist in both languages.

### Module 8: Progress, certificates and reports

**Purpose.** Track how far each learner has got, decide completion, issue certificates, and give trainers and admins the reports they need.

**Tracked per learner:** lessons opened, time spent, % of each video watched, required items done; quiz and assignment results; attendance %; last active date.

| Level | Completed when (example rule) |
|---|---|
| Lesson | Viewed, or video watched to at least 90%, or required item done |
| Course | All required lessons done and final quiz passed |
| Batch | Courses completed, attendance at least X%, final evaluation passed |
| Program | All courses completed in order |

**Dashboards:** learner (progress, next steps, deadlines); trainer (batch progress, who is behind, grading queue, weak topics); client admin (organisation-wide, filterable by department).

**At-risk flags (simple rules, no machine learning):** inactive for N days, behind expected pace, attendance below threshold, failed the same quiz twice. **Weak topics per batch** combine quiz scores per topic tag (Module 7) with topics learners ask the AI tutor about (Module 11).

#### Certificates

1. Template with client logo, signatures and fields (name, course, date, score, certificate ID).

2. Automatic issue when the completion rule is met; bulk issue for a batch.

3. Unique ID and QR code linking to a verification page showing Valid, Expired or Revoked.

4. Optional expiry with a renewal reminder; revocation with a reason in the audit log.

5. PDF stored in object storage; badges for milestones; DigiLocker issue only if required (Module 15).

Frappe has certificates built in (templates, expiry, bulk issue); Moodle uses Moodle HQ's certificate plugin.

| Report | Shows |
|---|---|
| Enrolment | Who is in which batch and course, by status |
| Completion | Completion % per course and batch over time |
| Attendance | Per session, learner and batch |
| Assessment results | Scores, pass rates, question difficulty |
| Content usage | Most-used material, where learners stop watching videos |
| Trainer activity | Sessions run, grading turnaround, AI drafts reviewed |
| AI usage | Questions asked, top topics, questions the AI could not answer from the material |
| Certificate register | Issued, expiring, revoked |

**Technical approach:** reports use the LMS's own tools (Frappe reports and dashboards, Moodle custom report builder); AI numbers come from the AI service API; heavy reports run on nightly summary tables or a read-only database copy. Filters by batch, course, trainer, department and dates; CSV, Excel and PDF export; optional scheduled email reports.

**Build:** at-risk rules, weak-topic view, AI usage and unanswered-question reports, certificate verification page if needed, batch completion rule combining attendance and assessments, nightly summary tables.

**Open items:** standard batch completion rule or per client; public or signed-in certificate verification; DigiLocker; mandatory report formats.

### Module 9: Notifications and communication

**Purpose.** Tell the right people about the right events on the right channel in their language, and let trainers and learners communicate.

| Channel | How it is sent | Technical notes |
|---|---|---|
| In-app | Bell icon and inbox | Always on |
| Push | Browser and PWA push | After the user allows it |
| Email | Client mail server or a relay in the MeitY environment | SPF and DKIM set up on the client's domain |
| SMS | Indian SMS gateway | Sender ID and templates registered under TRAI DLT rules before use |
| WhatsApp (optional) | WhatsApp Business API through a provider | Templates approved by Meta; content passes through Meta's systems |

| Event | Who | Default channels |
|---|---|---|
| Enrolled in a batch | Learner | In-app, email |
| Session scheduled, changed or cancelled | Learners, trainer | In-app, email with calendar update |
| Session reminder (24 hours, 15 minutes) | Learners, trainer | Push, SMS optional |
| Recording and summary ready | Batch | In-app, push |
| New material published | Batch | In-app |
| Assignment due or graded; quiz result | Learner | In-app, email |
| Low attendance or at-risk | Trainer (and learner if set) | In-app, email |
| Certificate issued or expiring | Learner | Email, in-app |
| AI drafts waiting for review | Trainer | In-app, daily digest |
| System alerts | Client admin, support | Email |

#### How it is built

1. Reuse the LMS's notification system (Frappe notification rules and email queue; Moodle messaging with pluggable channels, including SMS from 5.0).

2. AI service events reach users through the LMS API, so all notifications use one route.

3. Templates per event, channel and language (English, Hindi), with client branding.

4. Queue with retries and a delivery log (sent, failed, bounced); rate limits and digests for bursts.

5. User preferences per category and channel (essential messages cannot be switched off), quiet hours, preferred language.

**Communication:** announcements (trainer to batch, admin to all); questions and discussion (Frappe lesson questions and Raven chat; Moodle forums); direct messages.

**AI first, then trainer:** if the tutor cannot answer, the learner sends the conversation to the trainer in one tap. Moderation: report and hide posts, logged.

**Open items:** channels per client; whose mail server and SMS sender ID; WhatsApp acceptable given data passes through Meta; whether both discussions and direct messages are needed. DLT registration takes calendar time and should start early.

### Module 10: Content ingestion and archive

**Purpose.** Turn every published file and recording into searchable, citable passages tagged with the right scope, and keep everything as a permanent, searchable archive. Modules 11 to 13 depend on it.

#### Pipeline for one file

1.

**Trigger:** LMS event with file ID, version, course, batch, visibility, language.

2.

**Fetch and fingerprint:** read from object storage; checksum skips unchanged files, so repeated events are harmless.

3. **Extract by type** (table below).

4.

**Clean:** remove repeated headers and footers, normalise Devanagari text, tag each passage's language.

5.

**Split:** by the document's structure into passages of about 300 to 500 tokens with small overlap, each keeping its citation anchor.

6.

**Embed:** multilingual embedding model (candidate BGE-M3) in GPU batches, so Hindi questions find English passages and the reverse.

7.

**Index:** PostgreSQL with pgvector stores text, embedding, scope (course, batch, visibility), file ID and version, language, anchor and embedding model; a full-text index supports exact-word search.

8.

**Status:** Ready or Failed with a reason, sent back to the LMS.

| Type | Extraction | Citation anchor |
|---|---|---|
| PDF, Word | Docling: text, headings, tables, page numbers | Page |
| Scanned pages | Tesseract OCR with English and Hindi data | Page |
| PowerPoint | Text and speaker notes per slide | Slide |
| Images | OCR plus a vision-model description | Image |
| Audio, video | ffmpeg, then speech-to-text (Module 12) with timestamps and language detection | Timestamp range |
| SCORM | Text from the package's HTML | Page in package |
| LMS pages | HTML to text | Section |

Kept per file: extracted text, transcript (also saved as captions), thumbnails.

**Changes:** a new version is indexed before old passages are removed (no gap, no duplicate); unpublish hides passages at once; delete removes passages and derived files; a changed embedding model triggers a background re-embed, and each passage records its model so models never mix in one search.

**Quality:** files that yield no text are flagged; low-confidence transcript sections highlighted; a transcript editor lets trainers correct text, which is re-indexed; optional speaker labels.

**Job system:** separate Celery queues for documents (CPU), transcription (GPU) and embeddings (GPU); short documents first, long recordings off-peak if allowed; retries with backoff and a failed-jobs list; progress shown for long jobs.

**Archive:** original files with versions, text, transcripts and captions, AI outputs and session pages; search per course or batch that jumps to the page or moment; retention set per client with deletion carried into the index; open formats for full export.

**Data handling:** all processing inside the installation; files go to an external API only if the client's AI hosting mode allows; extracted text is always treated as data, never instructions.

**Reuse:** Docling, Tesseract, ffmpeg, LibreOffice, Whisper or IndicConformer, BGE-M3, PostgreSQL, pgvector, Celery, Redis, Open Notebook as reference.

**Build:** orchestration and routing, scope and version metadata, idempotent runs, atomic version swaps, status reporting, transcript editor, archive search, retention jobs.

**Open items:** recording hours per day (transcription sizing); transcript correction; speaker labels; scanned Hindi documents (OCR quality test); retention periods.

### Module 11: AI tutor (grounded, multi-modal chat)

**Purpose.** Learners ask by text, voice or image, in English or Hindi, and get answers built only from their own course material, with citations they can click to check.

#### How one question is answered

1.

**Input:** question (typed, spoken via Module 12, or with an image), ticked sources, language, recent conversation.

2.

**Scope:** the token gives the learner's allowed set; search covers allowed set ∩ ticked sources. This filter runs on the server before any model sees data, so access never depends on the prompt.

3.

**Understand:** follow-ups are rewritten as standalone questions; images are described and their text read by a vision model; language detected.

4.

**Retrieve:** hybrid search (pgvector plus full-text) within scope, merged; top ~30 reranked by a multilingual reranker; best ~6 to 8 kept.

5.

**Input checks:** harmful-content filter, prompt-injection patterns, the client's topic policy.

6.

**Generate:** fixed rules (answer only from passages, cite as [1] [2], say when not covered, reply in the learner's language), passages marked as reference data, the question; sent through the model gateway (Module 14); streamed back.

7.

**Check:** every citation must point to a supplied passage; invalid ones removed and flagged; output content filter.

8.

**Show:** streamed answer (tables, steps, formulas), citation chips that open the page or play the recording at the right second, Listen, thumbs up or down, Send to trainer, Make flashcards or a quiz from this.

9.

**Log:** question, passages, answer, model, latency, feedback, for reports and audit.

**Not covered:** if the best passages score below a threshold, no answer is invented; the learner sees that the material does not cover it, with Send to trainer, and the question appears in the unanswered-questions report.

**Language:** multilingual embeddings let Hindi questions find English passages and the reverse; answers come in the chosen language, with short quotes in the source language; mixed Hindi-English works the same way.

**Conversations:** threads per course; retention per client; learners can delete their own chats; trainer mode also searches drafts.

**Safety and limits:** the model has no tools or internet beyond the supplied passages; passages cannot act as instructions; rate limits per user and concurrency caps protect capacity during class hours.

**Quality testing:** a per-client test set of real questions with expected passages, re-run on every change of model, prompt or search setting, measuring retrieval hit rate, citation accuracy and faithfulness (automatic check plus human sample).

**Reuse:** language and vision models (vLLM or provider APIs), reranker, pgvector, LiteLLM, a safety model (candidate Llama Guard), Open Notebook as reference.

**Build:** scope-filtered hybrid search and reranking, prompt rules, citation checks, not-covered threshold, workspace panel in the LMS, conversation storage, logging, quality test set.

**Open items:** course-only answers or labelled general-knowledge answers; trainer access to learner chats or summaries only; image questions at launch; daily question limit per learner.

### Module 12: Voice

**Purpose.** Speak questions and listen to answers, produce spoken explanations and podcast-style audio overviews in English and Hindi, and provide the transcription engine for Module 10.

#### Speech-to-text

| Use | How it runs |
|---|---|
| Spoken question (seconds) | Push-to-talk in the browser; silence trimmed; transcribed; the text is shown for the learner to check or edit before sending to Module 11 |
| Recordings (minutes to hours) | Split at pauses into ~30-second segments; batch-processed on GPU; timestamps and language tag per segment (handles mixed Hindi-English); optional speaker labels |

Models (candidates): Whisper large-v3 and AI4Bharat IndicConformer; Bhashini, Sarvam or frontier provider speech APIs where the AI hosting mode allows. A per-course glossary of terms, names and acronyms is fed as hints and used to correct transcripts.

#### Text-to-speech

- **Listen:** generated sentence by sentence so playback starts quickly; cached by text and voice.

- **Text preparation:** remove citation marks, turn tables and bullets into sentences, expand abbreviations, read numbers and dates correctly in Hindi, pronounce English terms in English inside Hindi.

- **Models (candidates):** AI4Bharat Indic Parler-TTS for Hindi plus an open English voice model; provider voices in hybrid or API-only mode.

- **Output:** compact audio for low bandwidth; player speed control 0.75x to 1.5x.

#### Spoken explanation (one voice)

1. Learner or trainer picks a topic or passage and a language.

2. The language model writes a short script only from in-scope sources, with a source list.

3. Text-to-speech reads it; saved to the archive with script and sources (private, or published to the batch by a trainer).

#### Audio overview (two voices, podcast style)

1. Select sources, length and language.

2. The language model writes a two-host dialogue from those sources only.

3. The script is checked: every claim traces to a source, length is right.

4. Each turn is spoken in one of two distinct voices.

5. Turns are joined with pauses, loudness evened out and chapter markers added (ffmpeg).

6. Saved with a transcript; a ready notification is sent; trainer overviews go through review before publishing (Module 13).

**Hands-free mode:** speak, get the answer read aloud; push-to-talk with a few seconds' wait, not a live duplex call.

**Privacy and accessibility:** generated audio carries the same scope as text; learner voice recordings are deleted after transcription by default; every audio item has a transcript and recordings get captions.

**Quality testing:** word error rate per language on each client's audio, including mixed speech and glossary terms; listening tests for clarity and pronunciation.

**Reuse:** Whisper, IndicConformer, Indic Parler-TTS, ffmpeg, voice-activity detection, pyannote (optional), Open Notebook's podcast pipeline as reference.

**Build:** push-to-talk with confirm step, text preparation, script generation with source checks, audio assembly and chapters, cache, player, glossary support.

**Open items:** keep or delete learner voice recordings; voices per client; overview lengths; downloadable audio for offline listening.

### Module 13: Studio

**Purpose.** Turn selected material into ready-made study and teaching outputs with one tap: private study aids for learners, and drafts trainers review and publish.

| Output | Triggered by | Who sees it | Review needed |
|---|---|---|---|
| Session summary with chapters and key points | Automatically after a session | Batch, once published | Yes |
| Draft quiz from a session or module | Automatically after a session, or on request | Question bank after approval | Yes, before graded use |
| Summary or briefing of chosen sources | Learner or trainer | Learner only, or batch if published | When published |
| Study guide | Learner or trainer | Same | When published |
| Flashcards | Learner or trainer | Same | When published |
| Practice quiz (ungraded, with explanations and sources) | Learner | Learner only | No |
| Glossary | Trainer | Batch | Yes |
| Spoken explanation, audio overview | Studio buttons (Module 12) | Private or batch | When published |
| Mind map (Phase 4) | Learner or trainer | Same | When published |
| Trainer co-pilot: lesson plan, pre-read, slide outline (Phase 3) | Trainer | Trainer only | — |

#### Shared pipeline

1.

**Request:** output type, sources (checked against scope), options (language, length, difficulty, item count).

2.

**Gather:** small source sets go whole to the model; large sets are summarised per section, then combined.

3.

**Generate in a fixed structure:** a prompt and schema per output type; a quiz item must have question, options, correct answer, explanation, topic, difficulty and source anchor.

4.

**Check:** schema valid; every item points to a real passage; single-choice items have exactly one correct option; no duplicates; the cited passage supports the answer (second model pass); language, length and content filter. Failing items are regenerated or dropped.

5.

**Save:** type, sources and versions, model, prompt version, creator, status (Private, Draft, Published).

6.

**Show:** short items stream in; long ones run in the background with a ready notification.

**Trainer review:** drafts appear in a review queue; the review screen shows each item beside its source; the trainer edits, approves or rejects (with an optional reason); approved summaries are published to the batch and approved questions go to the question bank; approvals are logged; published AI content is labelled "AI-generated, reviewed by [trainer]". Rejection reasons are used to improve prompts.

**Staying current:** outputs record their source versions; when a source is replaced, outputs built on it are marked "Source updated, regenerate?".

**Exports:** study guides and summaries as PDF; quizzes as GIFT or Moodle XML, or through Frappe's REST API. Daily generation limits per user protect chat capacity during class hours.

**Build:** prompts and schemas per output, checks, review queue and side-by-side review screen, publish to batch, AI label, source-version tracking, exports; Markmap or similar for mind maps.

**Open items:** which outputs at launch; automatic drafts after every session or on request; trainer visibility of learners' private aids; spaced repetition for flashcards.

### Module 14: Model serving and AI gateway

**Purpose.** Run the AI models (or reach the chosen model APIs) and give the AI service one controlled route to them, which also enforces the client's AI hosting mode, limits and logging.

#### AI hosting modes (per client)

| Mode | Language and vision model | Embeddings and reranker | Speech | GPUs |
|---|---|---|---|---|
| Self-hosted | Open model on our GPUs | Self-hosted | Self-hosted | Yes |
| Hybrid | Self-hosted, with approved APIs for chosen jobs or as fallback | Usually self-hosted | Mixed per language | Yes, fewer |
| API-only | Frontier model APIs: OpenAI, Anthropic, Google Gemini, or the same through Azure, AWS Bedrock, Google Vertex | Provider embeddings, or a small self-hosted model on CPU | Provider speech APIs (e.g. Azure or Google speech, Sarvam, Bhashini) | None |

#### Self-hosted models

| Role | Candidate (confirmed in Phase 0) | Serving |
|---|---|---|
| Language model | Open-weight model chosen by the Hindi test (Llama, Qwen, Gemma or Sarvam family) | vLLM (OpenAI-compatible API, continuous batching) |
| Vision model | Open-weight vision model (e.g. Qwen-VL, multimodal Gemma) | vLLM |
| Embeddings, reranker | BGE-M3, BGE multilingual reranker | Embedding server (e.g. Hugging Face Text Embeddings Inference) |
| Speech-to-text | Whisper large-v3 (optimised), IndicConformer | Small speech service |
| Text-to-speech | Indic Parler-TTS, English voice model | Small speech service |
| Safety filter | Llama Guard or similar | vLLM |

**Gateway (LiteLLM)** — the AI service never calls a model directly.

1.

**Routing by job name:** jobs such as tutor-chat, embed or speech-to-text-hindi map to a local model or a named provider; the three modes are presets of these routes and can be mixed per job.

2.

**Mode enforcement:** external routes exist only in hybrid and API-only configurations; the firewall also blocks outbound traffic except to the chosen providers.

3. **Load balancing and failover** across model copies, with retries and policy-allowed fallbacks.

4.

**Priorities and limits:** live chat and spoken questions before background jobs; rate limits per user and feature; usage limits from Module 1.

5.

**Usage logging:** feature, user, model, tokens or audio seconds, latency, errors.

6.

**Secrets:** external API keys held only in the gateway.

**API-only mode specifics:** no GPU nodes or model files (the installer skips them); India-region endpoints where the provider offers them, otherwise the client signs off data leaving India; zero data retention and no training on data where offered; optional masking of names, phone numbers and emails before sending; only the question and selected passages are sent, never whole files; embedding provider chosen at deployment because switching means re-indexing; a second provider or a clear unavailable message on outages; the Module 11 and 12 test sets run on the chosen provider before go-live; a record of what was sent to which provider and when.

**GPU layout (self-hosted and hybrid):** GPU nodes in Kubernetes with NVIDIA's GPU operator; small installations share one or two GPUs with a quantised language model; larger ones dedicate GPUs to live chat and separate GPUs to speech and background jobs; sizing measured in Phase 0 against each client's expected peak, not assumed.

**Model files and licences:** stored inside the installation with checksums; each model's licence reviewed for government and commercial use; a model register (name, version, licence, checksum, test scores).

**Changing a model:** deploy alongside, run the answer and speech test sets, switch the gateway route (optionally for a share of traffic first), roll back by switching back.

**Monitoring and security:** GPU use, queue lengths, time to first word, throughput, errors; models on the private network with no internet access; prompts and answers logged with retention per client; no training on client data.

**Open items:** peak simultaneous AI users per client; which clients allow external APIs; frontier providers to support at launch; India-region requirement for API-only clients; GPU types offered by the chosen provider; restrictions on model origin; whether LiteLLM handles speech calls or a thin route of our own is needed.

### Module 15: Third-party integrations

**Purpose.** Connect each installation to the client's existing systems and give clients a clean API of their own, using one standard way to build any connector.

**Where connectors live:** training-data connectors in our Frappe app or Moodle plugin; AI providers in the model gateway; login sources in Keycloak. No separate integration platform.

| Pattern | Used for | How it is built |
|---|---|---|
| Incoming webhook | Recording ready, employee joined | Signature checked, event queued, processed once even if repeated |
| Outgoing push | Completions and certificates to HR | Queued, retried with backoff, failures parked |
| Scheduled sync | Employees, departments, directory groups | Hourly or nightly, changes only |
| Launch or embed | External tools in courses; our AI workspace in other LMSs | LTI 1.3, single sign-on links |
| File exchange | Older systems without APIs | CSV over SFTP, format checks, rejected-rows report |

| Category | Systems | Direction | Feeds |
|---|---|---|---|
| Identity | LDAP, Active Directory, Microsoft Entra ID, Google Workspace, Parichay | In | Module 2 |
| Video | Zoom, Google Meet, Microsoft Teams, BigBlueButton, Jitsi | Both | Modules 5, 6, 10 |
| Calendar | Outlook or Exchange (Microsoft Graph), Google Calendar | Out (.ics), two-way optional | Module 5 |
| HR system or ERP | SAP SuccessFactors, Oracle HCM, Darwinbox, Keka, in-house | In: employees. Out: training records | Modules 2, 4, 8 |
| Messaging | SMTP, SMS gateway (DLT), WhatsApp provider, Telegram bot | Out, plus incoming chat | Modules 9, 11 |
| Certificates | DigiLocker issuer API | Out | Module 8 |
| Content import | SCORM, SharePoint, Google Drive, YouTube | In | Module 3 |
| Learning standards | LTI 1.3, SCORM | Both | Modules 3, 11 |
| Government learning platforms | iGOT Karmayogi (to explore) | Out | Module 8 |
| AI providers | Frontier and Indian model APIs | Out | Module 14 |

**Our API:** REST API for users, batches, enrolments, sessions, attendance, grades, completions and certificates (LMS core API plus AI service endpoints), documented as OpenAPI; OAuth 2 machine accounts with limited scopes and rate limits; outgoing webhooks for enrolled, session completed, quiz graded, course completed and certificate issued (built into Frappe; added by our plugin on Moodle).

**Reliability:** an ID on every event to prevent duplicates; retries with backoff; a failed list in the admin screen with Retry and Replay; health per connector; field mapping (e.g. emp_code to Employee ID) in configuration, not code.

**Security:** connector secrets in the vault; signed and allowlisted incoming webhooks; outbound allowlist; log of what data went to which system; least privilege per connector.

**Testing:** vendor sandboxes; recorded sample payloads kept as tests.

**Open items:** the integration list per client (the largest effort unknown); HR systems and whether they offer APIs; iGOT Karmayogi API availability; DigiLocker.

### Module 16: Infrastructure, security and compliance

**Purpose.** Keep each installation secure, private and auditable, and meet Indian government requirements: MeitY-empanelled cloud, CERT-In directions, the DPDP Act and GIGW/WCAG accessibility.

| Area | Controls |
|---|---|
| Network | Only the edge load balancer is public; private subnets for everything else; web application firewall (OWASP rules) and provider DDoS protection; TLS 1.2 or higher; Kubernetes network policies deny by default; outbound allowlist (AI gateway to approved providers, connectors, patch mirror); admin access only via VPN or bastion with MFA |
| Engineer access | Least privilege; time-limited access per support task; every admin command logged; break-glass accounts off by default, MFA, alert on use |
| Data protection | Encryption at rest with per-installation keys from the provider's key service, rotated; encryption in transit; secrets in a vault; data, backups and logs in India in self-hosted and hybrid modes; external data flows recorded and signed off in API-only mode; data classified using MeitY's Cloud Selection Framework |
| Application security | Code review; Semgrep code analysis; Trivy dependency and image scanning; software bill of materials; signed images; OWASP ZAP scan on staging before release; design against OWASP Top 10 and OWASP Top 10 for LLM applications; upload scanning; rate limits, security headers, content security policy |
| AI controls | Server-side scope filter before any model call; prompt-injection defences and output filters; logging of prompts, sources and answers; a red-team test set before go-live and after model changes; no training on client data |
| Logging and incidents | Central logs (application, logins, admin actions, grade and attendance edits, AI requests); append-only audit log in write-once storage; logs kept 180 days in India; clocks synced to NIC or NPL time servers; alerts on security events and backup failures; incident runbook: detect, contain, report to CERT-In within 6 hours, inform the client, fix, review |
| Backup and recovery | Point-in-time database backups, versioned object storage, restores tested before go-live and on a schedule, disaster-recovery copy in a second region or SDC, RPO and RTO agreed per client |
| Privacy (DPDP Act, 2023) | Client is data fiduciary, we are data processor under a data processing agreement; notice and consent at first login; minimal data; learners can export, correct and erase data (except records the client must keep by law); retention schedules with automatic deletion; breach notification to the Data Protection Board and affected users |
| Accessibility | WCAG 2.1 AA and GIGW 3.0; English and Hindi interface; captions on recordings; axe automated checks and NVDA screen-reader testing before each release |
| Audits and documents | MeitY-empanelled provider or SDC; security audit and VAPT by a CERT-In-empanelled auditor (or STQC if required) before go-live and yearly, with fixes and re-test; architecture and data-flow diagram, risk register, SOPs and audit closure evidence per installation |
| Patching | Monthly OS, container and dependency patches; critical vulnerabilities fixed within a set number of days; staging first, then production, with rollback |

**Reuse:** provider firewall, DDoS protection, key service and secret manager; Vault, Semgrep, Trivy, OWASP ZAP, axe, Loki, Prometheus; the LMS core's privacy tools (Moodle privacy API, Frappe data export and deletion).

**Build:** network policies, egress allowlists and VPN access as code; pipeline security gates, SBOMs and signed images; consent screen and data export and erasure across the LMS and AI service; retention jobs; append-only audit log; red-team test set; incident runbook and CERT-In reporting procedure; audit documentation.

**Open items:** each client's data classification; audit body (CERT-In-empanelled auditor or STQC); RPO and RTO per client; admin access through VPN and bastion or the provider's own tools.

## Isolation, data protection and security

Each client runs in its own installation, with a separate network, servers, databases, storage, login system and AI configuration, so one client's data cannot reach another's. Inside an installation, access is limited by role and by enrolment.

### Isolation and access

| Layer | How access is controlled |
|---|---|
| Installation | A separate cloud network, Kubernetes cluster, databases, object storage and Keycloak per client |
| AI search | Every search is filtered on the server by the learner's enrolments, before any model sees the material |
| Files | Served through short-lived signed links, only to enrolled users |
| Login | Keycloak, connected to the client's directory or single sign-on, with MFA for admins |
| External AI | Used only in hybrid or API-only mode; the firewall lets traffic out only to the providers the client chose |

### Data protection

- In self-hosted and hybrid modes, all data, backups and logs stay in India on the chosen cloud or SDC.

- In API-only mode, questions and the selected passages go to the chosen provider. India-region endpoints are used where available, and the client signs off this data flow.

- Client content is never used to train models. External providers are set to no retention and no training where they offer it.

- Under the Digital Personal Data Protection Act, 2023, the client is the data fiduciary and we are the data processor. The design gives consent at first login, minimal profile data, and learners' rights to export, correct and erase their data.

- Retention periods for recordings, chats and logs are set per client, with automatic deletion.

### Security controls

- TLS for all traffic, encryption at rest with a key per installation, and secrets held in a vault.

- Only the edge load balancer is public; everything else sits in private subnets, with default-deny network policies and an outbound allowlist.

- Role-based access (learner, trainer, client admin, support), with MFA for admins. Our engineers get time-limited access, and every admin command is logged.

- A secure build pipeline: code review, code and dependency scanning, container image scanning, a software bill of materials, signed images, and an attack scan on staging before each release.

- An append-only audit log of logins, admin actions, grade and attendance changes, and every AI request.

- Logs kept for 180 days inside India, clocks synced to NIC or NPL time servers, and incidents reported to CERT-In within 6 hours, as CERT-In's 2022 directions require.

- AI safeguards: answers only from course sources, uploaded text treated as data so it cannot act as instructions (prompt injection), content filters, and a red-team test set run before go-live.

- An independent security audit (CERT-In-empanelled auditor, or STQC if required) before go-live, then once a year.

## Cloud infrastructure and deployment

Each client gets its own installation on a MeitY-empanelled cloud or State Data Centre, built by the same installer and deployed once. After go-live it receives only security and bug fixes; new features are a separate upgrade, on request.

### Environments per client

| Environment | Purpose | Data |
|---|---|---|
| Staging | Client acceptance testing, then checking each fix before production | Test data |
| Production | Live service for the client | Real data, backed up and replicated for disaster recovery |

A development environment on our side builds and tests the product, with synthetic data only. Whether the BoQ's cloud quantity of 3 counts environments is to be confirmed.

### What one installation contains

- **Network:** private network, load balancer, web application firewall, TLS certificates and DNS for the client's web address.

- **Kubernetes cluster:** CPU nodes for the LMS core, AI service, background workers and Keycloak; GPU nodes for the models, except in API-only mode.

- **Data:** the LMS database, PostgreSQL with pgvector, Redis, and S3-compatible object storage.

- **Operations:** Prometheus, Grafana and Loki for metrics, dashboards and logs, plus backups.

### AI hosting modes

| Mode | Language and vision model | Embeddings and speech | GPUs in the installation |
|---|---|---|---|
| Self-hosted | Open-weight model served with vLLM | Self-hosted | Yes |
| Hybrid | Self-hosted, with approved external APIs for chosen jobs or as a fallback | Mostly self-hosted | Yes |
| API-only | Frontier model APIs: OpenAI, Anthropic, Google, or the same models through Azure, AWS Bedrock or Google Vertex | Provider APIs, or small self-hosted models on CPU | No |

The model gateway routes each AI job (tutor chat, embeddings, Hindi speech-to-text and so on) to a local model or a named provider. The three modes are presets of those routes, so the AI service code is the same in all of them. Switching embedding provider later means re-indexing the archive, so it is chosen at deployment.

### How a client is deployed

1. Write the client's configuration file: web address, branding, languages, AI hosting mode, models or providers, sizing and integrations.

2. Terraform creates the cloud resources. A Helm chart installs every service with pinned versions, and runs database migrations and creates the first admin account.

3. Container images and model files come from a private registry inside the installation, so installs also work where internet access is restricted.

4. Automatic smoke tests (login, upload, chat, voice) run on staging; the client then tests and signs off.

5. The same versions go to production, and runbooks for restart, backup, restore, patching and rollback are handed over.

### Patching, backup and recovery

- Security and bug fixes ship as new image versions, applied to staging and then production, with one-step rollback.

- Point-in-time database backups and versioned object storage, with restores tested before go-live.

- A disaster-recovery copy in a second region or SDC; recovery targets (RPO and RTO) are agreed per client.

### Choosing the cloud provider

About [30 providers are MeitY-empanelled](https://www.drishtiias.com/daily-updates/daily-news-analysis/cloud-ecosystem-in-india), including Indian (Yotta, ESDS, E2E Networks, CtrlS, Jio, TCS, RailTel) and global providers' India regions. Phase 0 scores shortlisted providers on:

1. Empanelment status for the deployment model needed (public, virtual private or government community cloud).

2. GPU types available in an India region.

3. Managed Kubernetes, managed databases and S3-compatible storage.

4. A second region for disaster recovery.

5. Support terms and uptime commitment.

## User experience

Every user signs in once with their organisation's login and lands on a home page built for their role. The AI is part of each course page, not a separate app.

| Role | Home page shows | Main things they do |
|---|---|---|
| Learner | Today's and upcoming sessions, assigned courses with progress, recent AI answers | Join or check in to sessions, study in the course workspace, take quizzes, download certificates |
| Trainer | Their batches and sessions, items waiting for review (AI-drafted summaries and quizzes), attendance alerts | Schedule sessions, upload material, review and publish AI drafts, run sessions, track learners |
| Client admin | Organisation dashboard: active learners, completion, attendance, AI usage against quota | Manage users, roles, batches and branding; connect the directory and video tool; set AI limits and language defaults; export reports |
| Support team (us) | System health, GPU or API load, backups, errors, fix status | Deploy the installation, apply security and bug fixes, handle support requests |

### The course workspace

The course workspace is the centre of the learner experience, laid out like NotebookLM in three panels:

- **Sources (left):** everything for this course or batch: documents, session recordings and transcripts, trainer notes. Learners can tick which sources the AI should use.

- **Chat (centre):** ask by typing, by the microphone button or by attaching an image. Answers carry numbered citations that open the page or play the recording at that moment. A Listen button reads any answer aloud. An English / हिन्दी switch sets the language for both text and voice.

- **Studio (right):** one-tap outputs from the selected sources: audio overview, spoken explanation of a topic, summary, study guide, flashcards and practice quiz. Trainer-published outputs appear here for the whole batch.

![Figure 2: Wireframe of the learner course workspace](assets/fig2-course-workspace-wireframe.png)

*Figure 2: Wireframe of the learner course workspace.*

Figure title: **Learners study with sources, chat and studio side by side.**

```mermaid
flowchart TB
    subgraph WS["Course workspace, Batch A  ·  Language: English | हिन्दी"]
        direction LR
        subgraph SRC["Sources"]
            direction TB
            S1["☐ Module 1 slides, PDF"]
            S2["☐ Session 4 recording"]
            S3["☐ Session 4 transcript"]
            S4["☐ Trainer notes"]
            S5["Tick sources the AI uses"]
            S1 ~~~ S2 ~~~ S3 ~~~ S4 ~~~ S5
        end
        subgraph CHAT["Chat"]
            direction TB
            Q["What did Session 4 cover?"]
            A["Answer built only from your sources,<br/>with numbered citations.<br/>[1] Slides, p. 12 · [2] Recording 23:10<br/>(Listen)"]
            IN["Ask a question · Mic · Image"]
            Q --> A ~~~ IN
        end
        subgraph STUDIO["Studio"]
            direction TB
            T1["Audio overview"] ~~~ T2["Explain a topic"] ~~~ T3["Summary"] ~~~ T4["Study guide"] ~~~ T5["Flashcards"] ~~~ T6["Practice quiz"]
        end
        SRC ~~~ CHAT ~~~ STUDIO
    end
```

```text
+------------------------------------------------------------------------------+
| Course workspace, Batch A                               [ English | हिन्दी ] |
+------------------------------------------------------------------------------+
| +-----------------------+ +--------------------------------+ +-------------+ |
| | Sources               | | Chat                           | | Studio      | |
| |                       | |       [ What did Session 4     | |             | |
| | [ ] Module 1 slides,  | |         cover? ]               | | Audio       | |
| |     PDF               | |                                | |  overview   | |
| | [ ] Session 4         | | +----------------------------+ | | Explain a   | |
| |     recording         | | | Answer built only from     | | |  topic      | |
| | [ ] Session 4         | | | your sources, with         | | | Summary     | |
| |     transcript        | | | numbered citations.        | | | Study guide | |
| | [ ] Trainer notes     | | | ([1] Slides, p. 12)        | | | Flashcards  | |
| |                       | | | ([2] Recording 23:10)      | | | Practice    | |
| |                       | | | (Listen)                   | | |  quiz       | |
| |                       | | +----------------------------+ | |             | |
| | Tick sources the AI   | | ( Ask a question   Mic Image ) | |             | |
| | uses                  | |                                | |             | |
| +-----------------------+ +--------------------------------+ +-------------+ |
+------------------------------------------------------------------------------+
```

<details>
<summary>Text description of Figure 2</summary>

- Header: "Course workspace, Batch A" with an English / हिन्दी language toggle (English selected).
- **Sources** panel (left): checkboxes for Module 1 slides, PDF; Session 4 recording; Session 4 transcript; Trainer notes. Footer: "Tick sources the AI uses".
- **Chat** panel (centre): a user bubble "What did Session 4 cover?"; an answer card "Answer built only from your sources, with numbered citations." with two highlighted citation chips, **[1] Slides, p. 12** and **[2] Recording 23:10**, and a **Listen** button; an input bar "Ask a question" with **Mic** and **Image** buttons.
- **Studio** panel (right): buttons for Audio overview, Explain a topic, Summary, Study guide, Flashcards, Practice quiz.

</details>

Citations are the highlighted chips: a tap opens the slide page or plays the recording at that moment.

### Key journeys

#### Learner who missed a live class

1. Opens the notification: "Recording and summary ready for Session 4".

2. Reads the five-point summary and jumps to the chapter they need.

3. Asks in Hindi, "what was the second step of the procedure?" The answer cites the recording at 23:10.

4. Takes the five-question practice quiz before the next session.

#### Trainer preparing and running a session

1. Creates the session in the batch, as live online or in person; invites and calendar entries go out automatically.

2. Uploads slides; the AI drafts a pre-read summary and a quiz, which the trainer edits and publishes.

3. Runs the session. Attendance is recorded from the video tool, or by QR check-in in the room.

4. Next morning, reviews the AI summary of the recording and publishes it with one click.

#### Client admin setting up the installation

1. Receives the installed system from us, signs in and connects the organisation's directory, so users need no new password.

2. Bulk-imports or syncs users, creates batches, assigns trainers.

3. Checks the AI hosting mode and language defaults, and connects the video tool.

4. Watches the dashboard for attendance, completion and AI usage.

### Accessibility and reach

- Built to WCAG 2.1 AA and the government's GIGW guidelines: keyboard use, screen readers, captions on all recordings (from the transcripts).

- Full interface in English and Hindi.

- Works on low-cost phones and slow connections: an installable web app, audio-only mode for sessions and overviews, downloads for offline study.

## Differentiating features

The main differences from a standard LMS are a tutor grounded in the organisation's own material, voice in Indian languages, and every class turned into searchable, citable study material automatically. The phase column refers to the plan below.

| Feature | What the user gets | Phase |
|---|---|---|
| Grounded course tutor | Answers only from the course's own material, with clickable citations to page or timestamp; says so when the material does not cover a question | 1 |
| Class-to-archive automation | Every recording becomes transcript, chaptered summary, key points and draft quiz with no trainer effort beyond review | 2 |
| Voice in, voice out in English and Hindi | Ask by speaking, hear answers and explanations read aloud, including mixed Hindi-English speech | 2 |
| Audio overviews | Podcast-style two-voice overview of a module, for listening on the move | 2 |
| AI-drafted assessments with trainer review | Quizzes, flashcards and question banks generated from material; nothing reaches learners until a trainer approves it | 2 |
| Trainer co-pilot | Draft lesson plans, pre-reads and slide outlines from uploaded material | 3 |
| Learner insights | Topics a batch keeps asking about, learners at risk of not completing, quiz weak spots per topic | 3 |
| Data sovereignty by design | A separate installation per client on a MeitY-empanelled cloud; AI self-hosted, hybrid or through frontier model APIs as each client chooses, with an audit trail of every AI request | 1 |
| More Indian languages | Chat and voice in further scheduled languages through Bhashini, Sarvam or AI4Bharat models | 4 |
| Mind maps and video overviews | Visual map of a module's topics; narrated slide-style video summaries | 4 |
| Chat-app access | The course tutor on WhatsApp or Telegram for learners who rarely open a browser | 4 |
| Offline and low-bandwidth mode | Audio-only lessons and downloadable packs for poor connectivity | 4 |

## LMS modules: Frappe Learning and Moodle compared

Both candidates already cover the standard LMS modules, so we build only the AI layer and the gaps. Frappe Learning is stronger on live-class attendance and a Python stack. Moodle is stronger on assessment depth, its offline mobile app and its plugin ecosystem.

| Module | Frappe Learning (built in) | Moodle 5.x (core or plugin) | What we add |
|---|---|---|---|
| Users and roles | Moderator, instructor, evaluator, student; one person can hold several | Fine-grained roles and permissions in core | Role mapping from the installation's Keycloak |
| Login and SSO | LDAP settings, plus social login with a Keycloak preset, in the Frappe Framework | LDAP and OAuth 2 in core; SAML through a plugin | Keycloak as the single login for LMS and AI service |
| Courses and content | Course, chapter, lesson; video, PDF, slides, audio, Google Docs, SCORM, quizzes inside videos, coding exercises | Files, pages, books, SCORM, H5P and many activity types in core | Every upload is sent to our AI ingestion pipeline and indexed for chat |
| Batches and learning paths | Batches with dates; programs that unlock courses in order; at-risk view per batch | Cohorts, groups, enrolment methods; ordered learning paths need plugins or the paid Workplace edition | AI answers limited to the learner's own batches |
| Live classes | Zoom (several accounts) and Google Meet, scheduled from a batch | BigBlueButton in core since 4.0 (needs a BigBlueButton server); Zoom through a plugin | Recording pulled automatically into the archive pipeline |
| Attendance | Automatic for live classes: join time, leave time, minutes | Attendance plugin with manual marking and student self-marking | QR check-in for in-person sessions; one attendance view for all three session types |
| Class archive | Stores files and recordings | Stores files and recordings | Transcript, chaptered summary, key points and draft quiz per session (neither has this) |
| Quizzes and assignments | Single-choice, multiple-choice and open-ended questions, assignments, coding tests, camera proctoring, evaluations | Deep quiz engine, question bank, many question types, assignments, workshops | AI-drafted questions placed in the LMS question bank after trainer approval |
| Gradebook | Not described in Frappe's pages | Full gradebook in core | Nothing on Moodle; may need building on Frappe if required |
| Progress and completion | Course and batch dashboards, completion rules, video watch time | Activity and course completion, reports | Weak-topic and at-risk insights from quiz results and AI chat questions |
| Certificates and badges | Built in, with custom templates, expiry dates and bulk issue; badges | Badges in core; certificates through Moodle HQ's certificate plugin | DigiLocker issue only if it is required |
| Communication | In-app notifications, questions under lessons, team chat channel per cohort | Forums, messaging, notifications including SMS (new in 5.0) | WhatsApp or Telegram tutor; "recording ready" alerts |
| Reports | Site statistics; course, batch, video and quiz reports | Logs, standard reports, custom report builder | AI usage, topics asked and unanswered questions |
| APIs and extension | REST API and webhooks on every record (Frappe Framework); our code goes in a separate Frappe app | REST web services, event hooks for plugins, LTI 1.3 for external tools | AI service connects through these; on Moodle it can also plug in as an LTI tool |
| Built-in AI | Frappe Flow agent in the framework | AI subsystem with providers (incl. Ollama) and placements (editor, course assistant) | On Moodle, our model gateway is added as a provider so Moodle's own AI features also use our models |
| Multi-tenancy | One site per tenant, each with its own database, on one install (Frappe Framework) | Only in the paid Workplace edition; otherwise one instance per tenant | Not needed: each client gets its own installation |
| Mobile | Installable PWA; offline use not described | Official Moodle app with offline course download | Audio-only and download packs for low bandwidth |
| Hindi interface | Translated into many languages; Hindi coverage to check | Hindi language pack; coverage to check | Hindi strings completed for the screens we use |
| Stack and licence | Python and Vue; AGPL-3.0 | PHP; GPL-3.0 | AI service in Python, kept as a separate program |

### How we plug in

**On Frappe Learning:** we install our own Frappe app beside the LMS, so the LMS code stays unchanged and AGPL obligations stay small. Document events on lessons, uploads and live-class records send files to the AI ingestion queue. A Vue component adds the AI workspace (sources, chat, studio) to course, lesson and batch pages. Zoom and Meet recording events trigger the archive pipeline.

**On Moodle:** we write a local plugin whose event observers send uploads and recordings to the AI service, and a block or course page that embeds the AI workspace. We also register our model gateway as an OpenAI-compatible AI provider, so Moodle's built-in AI tools run on our self-hosted models. The AI workspace can also be offered as an LTI 1.3 tool, which would let it run inside other LMSs too.

**Phase 0 test:** both are set up as a sample client installation and run through the module list above. The deciding checks are install and patching effort, Hindi interface coverage, gradebook needs, and how much plugin code each needs.

Sources: Frappe [introduction](https://docs.frappe.io/learning/introduction.md), [README](https://raw.githubusercontent.com/frappe/lms/develop/README.md), [Frappe vs Moodle](https://frappe.io/learning/comparisons/frappe-learning-vs-moodle), [integrations](https://frappe.io/learning/integrations), [customisation](https://frappe.io/learning/customization), [mobile](https://frappe.io/learning/mobile-access), [LDAP](https://docs.frappe.io/framework/user/en/integration/ldap-integration), [social login](https://docs.frappe.io/framework/user/en/guides/integration/social_login_key.md); Moodle [5.0 new features](https://docs.moodle.org/500/en/New_features), [BigBlueButton](https://docs.moodle.org/503/en/BigBlueButton), [certificate manager](https://moodle.org/plugins/tool_certificate), [AI providers](https://docs.moodle.org/500/en/AI_providers), [Workplace release notes](https://docs.moodle.org/500/en/Moodle_Workplace_release_notes).

## Phase-wise implementation plan

A working pilot with grounded chat is planned for the end of Phase 1, about 14 to 16 weeks from the start, and general availability after Phase 3, about 30 to 32 weeks from the start.

![Figure 3: Implementation roadmap, 5 phases and 4 gates](assets/fig3-implementation-roadmap.png)

*Figure 3: Implementation roadmap. 5 phases, 4 gates.*

Figure title: **Five phases, each ending at a sign-off gate.** Diamonds mark the gate. Durations are indicative and are re-set once team size and go-live date are known.

```mermaid
flowchart TB
    P0["<b>Phase 0</b><br/>Discovery and PoC<br/>4 weeks"] --> G0{{"Gate: stack, provider and scope signed off"}}
    G0 --> P1["<b>Phase 1</b><br/>Foundation and MVP<br/>10 to 12 weeks"] --> G1{{"Gate: pilot client live with real users"}}
    G1 --> P2["<b>Phase 2</b><br/>Voice and multi-modal AI<br/>8 weeks"] --> G2{{"Gate: pilot users accept answer quality and speed"}}
    G2 --> P3["<b>Phase 3</b><br/>Integrations and scale<br/>8 weeks"] --> G3{{"Gate: security audit passed; general availability"}}
    G3 --> P4["<b>Phase 4</b><br/>Expansion<br/>Ongoing, quarterly releases"]
```

| Phase | Name | Duration | Deliverables | Gate |
|---|---|---|---|---|
| 0 | Discovery and PoC | 4 weeks | Confirm requirements, quantities, integrations and compliance. Trial Frappe Learning and Moodle against the must-haves; pick one. Test candidate models on real Hindi and English course questions. Pick the MeitY-empanelled provider; size GPUs from expected load. | Stack, provider and scope signed off |
| 1 | Foundation and MVP | 10 to 12 weeks | LMS core, Keycloak SSO, roles; installer scripts (Terraform, Helm). Courses, batches and all three session types, with attendance. Material upload, archive and ingestion pipeline. Grounded chat with citations, in English and Hindi text. Dev, staging and production environments on the MeitY cloud. | Pilot client live with real users |
| 2 | Voice and multi-modal AI | 8 weeks | Voice questions and spoken answers in English and Hindi. Audio overviews, spoken topic explanations, questions with images. Class recordings turned into transcript, summary and draft quiz. Trainer review-and-publish flow for every AI draft. | Pilot users accept answer quality and speed |
| 3 | Integrations and scale | 8 weeks | Confirmed integrations: video tool, directory, HRMS, notifications. SCORM import, reports, learner insights and trainer co-pilot. Usage limits and metering; API-only AI mode tested end to end. Security audit, load test and disaster-recovery drill. | Security audit passed; general availability |
| 4 | Expansion | Ongoing, quarterly releases | More Indian languages, mind maps and video overviews. WhatsApp or Telegram tutor, offline packs, native apps if required. | — |

Each phase ends only when its gate is signed off, so the Phase 0 findings on the LMS core, models and cloud provider can change later phases before money is spent on them. Phases 2 and 3 build on the Phase 1 pilot client, whose users test each release first.

## Risks and open items

The largest risks are Hindi answer quality from self-hosted models and GPU capacity; Phase 0 tests both before any build commitment.

| Risk | Effect | Mitigation |
|---|---|---|
| Self-hosted models answer Hindi poorly | Weak chat and voice in Hindi | Phase 0 test set of real course questions in Hindi; hybrid or API-only mode for clients who choose an external model |
| GPU capacity or cost on the chosen cloud | Slow answers at peak, or high running cost | Size from measured load; smaller quantised models; queue non-urgent jobs (overviews, transcripts) off-peak |
| AI gives a wrong answer | Learners trust incorrect content | Answers only from sources, with citations; trainer review before anything is published to a batch; feedback button on every answer |
| Many separate installations to deploy and fix | Support effort grows with every client | One installer and one configuration file per client; the same version for every client where possible; scripted fixes and rollback |
| AGPL licence of Frappe Learning | Our changes to the LMS core must be offered as source to its users | Keep our AI service as a separate program; keep LMS changes small and publish them |
| Video tool does not release recordings or attendance by API | Live-class archive cannot be automatic | Confirm tool early; self-hosted BigBlueButton as fallback |
| Integration scope is unknown | Plan and effort may change | Integrations are in Phase 3, after the scope is confirmed |

### Open items to confirm

- [ ] What the BoQ quantity 22 (LMS application) and 3 (cloud) count

- [ ] Expected learners, trainers and peak concurrent users per client

- [ ] Required third-party integrations (SSO directory, HRMS, video tool, email, SMS, others)

- [ ] Video tool for live classes

- [ ] Whether Bhashini use is required, preferred or optional

- [ ] Compliance needs: security audit body (CERT-In auditor or STQC), GIGW, data-retention rules

- [ ] AI hosting mode per client and, for API-only mode, the allowed providers and regions

- [ ] Native mobile apps, or web app only

- [ ] Existing content to migrate (SCORM, video, documents) and its volume

- [ ] Team size, go-live date and any demo deadline, which set the phase durations

## Sources

- [Google: NotebookLM Video Overviews and Studio](https://blog.google/technology/google-labs/notebooklm-video-overviews-studio-upgrades/)

- [Open Notebook on GitHub](https://github.com/lfnovo/open-notebook) and [SurfSense on GitHub](https://github.com/MODSetter/SurfSense)

- [Frappe Learning](https://frappe.io/learning)

- [Moodle 5.0 AI subsystem](https://docs.moodle.org/500/en/AI_subsystem) and [AI providers](https://docs.moodle.org/500/en/AI_providers)

- [Drishti IAS: India's cloud ecosystem](https://www.drishtiias.com/daily-updates/daily-news-analysis/cloud-ecosystem-in-india) and [The Policy Edge on government cloud](https://www.policyedge.in/p/government-cloud-reaches-2330-departments-as-india-expands-data-centres-and-ai-computing)

- [Sarvam speech-to-text](https://www.sarvam.ai/apis/speech-to-text) and [Bhashini ULCA](https://github.com/bhashini-dibd/ulca)

- [Keycloak](https://www.keycloak.org/), [LiteLLM](https://github.com/BerriAI/litellm), [vLLM](https://github.com/vllm-project/vllm)

