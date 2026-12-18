# Audit 01: architecture and infrastructure

Scope: the friend's design doc (`AI-LMS-Technical-Design-and-Implementation.md`), lines 1-28, 85-165, 253-317, 885-943 and 981-1115. Audited 18 Dec 2026 against what a strong team would pick now. Internal document.

Sources: web checks made on 18 Dec 2026, plus the existing study (`reports/AI LMS competitor landscape India.md`) and its notes (`research_notes/.../india_region_ai_hosting.md`, `hindi_voice_ai_stack.md`). Where a fact comes from a search summary and not a page I read, it says "unverified".

## Summary of the worst problems

1. **A full stack per client.** Each client gets its own network, Kubernetes cluster, databases, Keycloak, Grafana and GPU pool, in two copies (staging and production). The likely buyer is one client with 22 sites. For that you need one app with per-site isolation in one database, not 22 or 44 clusters. Even across several buyers, one person cannot run that many clusters.
2. **"Deployed once, then only fixes" on an annual subscription.** The buyer pays every year for a product that never gets new features. That is a bad commercial choice, and it is also the reason behind the per-client silos.
3. **Three AI hosting modes, including self-hosted GPUs.** This is the most expensive part of the design. It is not needed: strong open-weight models already run pay-per-token inside India on Bedrock Mumbai, and Sarvam covers Hindi speech. The "API-only" mode also lets data leave India "with client sign-off", which breaks the one hard requirement (data in India).
4. **Wrong or dated picks.** Whisper large-v3 scores worst of ten systems on real Hindi speech. BGE-M3 and Indic Parler-TTS have newer successors. MinIO's community edition was archived in 2026. Sarvam is listed as a "fallback" when it should be the main speech provider.
5. **LiteLLM as the single holder of every API key.** It had two malicious PyPI releases in 2026 (March and October). Trivy, which the doc names as its scanner, was itself compromised in March 2026. The doc has no supply-chain rules (pin by digest, pin CI actions by commit SHA).
6. **Split databases plus Redis plus Celery plus MinIO plus Vault plus a Prometheus/Grafana/Loki stack.** That is seven stateful systems for a product with a few thousand users. One managed PostgreSQL, S3 and the cloud's secret and log services cover it.
7. **Missing:** whether the actual services (Bedrock, RDS, ECS) are in the MeitY-audited scope; written data-residency terms from Sarvam; and what the SDC option really offers (VMs only? Internet access?). These decide the hosting more than any tool choice does.

## Line-by-line table

Verdicts: **Wrong** (bad judgment or factually wrong), **Outdated** (better options now), **Overbuilt** (too much for this scale), **Missing** (ignored), **Fine**.

### Purpose, scope and decisions (lines 1-28)

| Line(s) | What the doc says | Verdict | Dec 2026 best practice (with source links) | What we do instead (MVP / production) |
|---|---|---|---|---|
| 7, 20 | Build = an open-source LMS core plus a separate AI service, joined by SSO and APIs | Wrong | The wedge is sessions + archive + grounded tutor + Hindi voice in one flow (report, "Every rival misses at least two of the five pieces"). Two apps joined by SSO give two UIs, two data models and sync work between them. | MVP: one web app with one data model. Production: same app; export to iGOT and LMS standards (xAPI/SCORM) only if the tender asks. |
| 7 | Deliver in five phases | Overbuilt | AGENTS.md: a narrow prototype in weeks. | MVP: one build loop to a demo. Production: phases set by the contract, not ahead of it. |
| 11-14 | The two BoQ lines | Fine | These are the only lines traced to the real spec. | Keep as the requirement. |
| 21 | LMS core: Frappe Learning or Moodle 5.x, chosen by a Phase 0 test | Wrong | Neither covers classroom attendance by QR, recording archive or Hindi voice. Moodle's UI is hard to make polished. A Phase 0 bake-off spends weeks before any demo. | MVP: build the few training records we need (batches, sessions, attendance, enrolment) in our own app. Production: same; add SCORM import only if asked. |
| 22 | One separate installation per client; deployed once, then security and bug fixes only | Wrong | Silo-per-tenant gives "the strongest isolation but... the most cost and complexity" ([AWS SaaS tenant isolation whitepaper](https://docs.aws.amazon.com/whitepapers/latest/saas-tenant-isolation-strategies/saas-tenant-isolation-strategies.html)). A pooled database with PostgreSQL row-level security is the standard pattern ([AWS Prescriptive Guidance, RLS](https://docs.aws.amazon.com/prescriptive-guidance/latest/saas-multitenant-managed-postgresql/rls.html)). A yearly subscription that never adds features is a poor offer. | MVP: one deployment, multi-site, `site_id` on every row with RLS. Production: one shared deployment per hosting boundary; a dedicated silo only for a buyer who demands it (e.g. SDC). Ship features to all customers on a release cadence. |
| 23 | AI hosting chosen per client: self-hosted, hybrid or frontier APIs | Overbuilt | In-region pay-per-token open models exist in Mumbai (gpt-oss-120b, Qwen3 235B, DeepSeek V3.2, Mistral Large 3, GLM 5) ([AWS Bedrock regions](https://docs.aws.amazon.com/bedrock/latest/userguide/models-region-compatibility.html), per `india_region_ai_hosting.md`). | MVP: one mode, in-India APIs only, behind a small provider interface. Production: same; self-hosted open models only if an SDC or air-gap rule forces it. |
| 24 | English and Hindi for chat and voice | Fine | Matches the likely tender terms (AGENTS.md). Hinglish matters most for recordings ([Voice of India](https://arxiv.org/abs/2604.19151)). | MVP: English, Hindi and Hinglish. Production: add languages per tender. |
| 25 | Live online, classroom and self-paced sessions, "each handled separately" | Wrong | Government training is mostly blended batches (report: Capacity Building Commission SOP, Jan 2026). Treating the modes as separate flows splits attendance and reporting. | MVP: one session model with a `mode` field, one attendance record per learner per session. Production: same. |
| 27 | 22 and 3 not confirmed | Fine | A comparable GeM LMS bid asked for "3 separate cloud environments i.e. Production, Disaster Recovery and UAT" ([CBoI RFP](https://centralbank.bank.in/sites/default/files/2025-12/CBoI%20RFP%20for%20LMS%20(12_12_2025).pdf), via the report). | Ask at pre-bid. Design for 22 sites in one tenant, and 3 environments (prod, DR, UAT) as the likely reading of "3". |

### System architecture (lines 85-141)

| Line(s) | What the doc says | Verdict | Dec 2026 best practice (with source links) | What we do instead (MVP / production) |
|---|---|---|---|---|
| 87, 93, 101 | Each client gets its own installation inside the MeitY cloud | Overbuilt | See line 22. | MVP: one deployment in AWS Mumbai. Production: one per hosting boundary. |
| 97 | Users on web and PWA, English and Hindi | Fine | A PWA avoids app-store releases. | MVP: responsive web app, installable PWA. Production: same. |
| 98, 112 | Third-party integrations (video tool, directory, HRMS, email, SMS, WhatsApp) go through the edge in both directions | Overbuilt | Six integrations before a demo. The user prefers direct upload over Zoom/Teams for the MVP (PROGRESS.md). | MVP: direct upload and record-in-browser; email only. Production: SSO/HRMS, iGOT export, then Teams/Zoom when a tender asks. |
| 99, 120 | External AI APIs "if mode allows" | Wrong | The cloud BoQ line says data stays in India. Frontier APIs outside India break that. | MVP and production: only endpoints that process in India. |
| 102 | Edge: WAF, load balancer, Keycloak SSO | Overbuilt (MVP) / Fine (prod) | A WAF and load balancer are standard. Keycloak is current (26.8.3, 15 Dec 2026) ([Keycloak](https://www.keycloak.org/2026/12/keycloak-2683-released)) but is a Java server to run and patch. | MVP: managed load balancer + TLS; app's own login. Production: add WAF rules; one shared IdP (Keycloak or the buyer's) for OIDC/SAML. |
| 103 | LMS core box: courses, batches, sessions, attendance, quizzes, grades | Wrong | See line 21. | Our own app. |
| 104 | AI service in Python + FastAPI | Fine | Python has the best AI libraries. | MVP: one codebase; if the web app is TypeScript, keep Python as a worker for parsing and media only. Production: same. |
| 105 | LiteLLM model gateway | Outdated | LiteLLM had two compromised PyPI releases in 2026: 1.82.7/1.82.8 in March ([LiteLLM security update](https://docs.litellm.ai/blog/security-update-march-2026); [Snyk](https://snyk.io/articles/poisoned-security-scanner-backdooring-litellm)) and 1.107.0 plus Docker tags on 21 Oct 2026 ([Mend](https://mend.io/blog/litellm-1-107-0-compromised)). A gateway that holds every key is a high-value target. | MVP: a thin provider module in our code (Bedrock SDK, Sarvam HTTP), with routes in config. Production: keep the thin module; if a gateway is needed, pin by digest and review each upgrade. |
| 106-107 | Two stores: LMS database per installation; PostgreSQL + pgvector + object storage + Redis for AI | Wrong | One PostgreSQL holds training records, passages and vectors (the user's proposal in PROGRESS.md). RDS PostgreSQL 18 ships pgvector ([AWS RDS PG 18](https://aws.amazon.com/about-aws/whats-new/2025/11/amazon-rds-postgresql-major-version-18)). | MVP: one managed PostgreSQL + S3. Production: same, plus read replica and cross-region backup copy. |
| 108 | Self-hosted models on GPU nodes | Overbuilt | See line 23. | MVP: none. Production: only if forced by an SDC rule. |
| 141 | AI reaches models only through the gateway | Fine | One choke point for logging, limits and residency is good. | MVP and production: one provider module that every AI call goes through. |

### Components and technology stack (lines 143-164)

| Line(s) | What the doc says | Verdict | Dec 2026 best practice (with source links) | What we do instead (MVP / production) |
|---|---|---|---|---|
| 145 | Every component open source and self-hostable; no foreign SaaS | Wrong | It contradicts the doc's own API-only mode. MeitY empanels cloud providers' services, so managed services from an empanelled CSP region are acceptable ([AWS MeitY](https://aws.amazon.com/compliance/MeitY/)). Open source matters only where an SDC forces self-hosting. | MVP: managed services in AWS Mumbai. Production: containers + Postgres + S3 API, so we can move to an Indian cloud or SDC. |
| 149 | Frappe Learning or Moodle 5.x | Wrong | See line 21. | Our own app. |
| 150 | Reuse ideas/code from Open Notebook (MIT) | Fine (as reference) | MIT licence allows reuse. Its current state was not checked (unverified). | Read it for the audio-overview flow; don't fork it. |
| 151 | The LMS's own UI with an AI panel embedded | Wrong | The pitch needs a polished end-user experience (AGENTS.md); a chat panel inside Moodle/Frappe pages will not look it. | MVP: our own UI, built around sessions and the archive. Production: same. |
| 152 | Keycloak (OIDC, SAML); each installation connects its own directory (LDAP, AD, Parichay) | Overbuilt (MVP) / Fine (prod) | Keycloak is current and supported ([26.8.0 notes](https://www.keycloak.org/2026/10/keycloak-2680-released)). Government SSO: Jan Parichay supports SAML 2.0 and OAuth 2.0 ([Jan Parichay](https://janparichay.meripehchaan.gov.in/v1/pehchaan/about-us.html)); Parichay is the G2E SSO for government staff (search summary, unverified). Lighter option: an auth library with an SSO plugin, e.g. Better Auth's `@better-auth/sso` (OIDC + SAML) ([Better Auth SSO](https://better-auth.com/docs/plugins/sso)). | MVP: app login (email OTP or password) with roles. Production: OIDC/SAML to the buyer's IdP or Parichay; one shared Keycloak only if we need to broker several IdPs. |
| 153 | MariaDB for Frappe or Postgres for Moodle, plus Postgres for AI, so each half upgrades alone | Wrong | One database avoids sync bugs and joins across stores. | One PostgreSQL. |
| 154 | pgvector in Postgres | Fine | Standard and in RDS. Keep it patched: RDS 18.3-R2 fixed pgvector CVE-2026-3172 (search summary of [RDS release notes](https://docs.aws.amazon.com/AmazonRDS/latest/PostgreSQLReleaseNotes/postgresql-versions.html), unverified). | MVP and production: pgvector with HNSW; retrieval design settled by the Hinglish test (PROGRESS.md). |
| 155 | Cloud S3 storage, or MinIO on an SDC | Outdated (MinIO) | MinIO CE stopped binary releases in Oct 2025, went to maintenance mode in Dec 2025, and the repo was archived in 2026 ([GitHub minio/minio](https://github.com/minio/minio); [InfoQ on alternatives](https://www.infoq.com/news/2025/12/minio-s3-api-alternatives)). | MVP: S3 in Mumbai with versioning and KMS. Production on SDC: the SDC's own S3 service if it has one, else Ceph RGW, Garage or SeaweedFS (test first). |
| 156 | Redis + Celery workers | Overbuilt | Postgres-backed queues give transactional enqueue with no extra service: Procrastinate ([docs](https://procrastinate.readthedocs.io/)), PgQueuer ([docs](https://janbjorge.github.io/pgqueuer/)). Redis 8 is AGPL/RSAL/SSPL; Valkey is the BSD fork ([InfoQ](https://www.infoq.com/news/2025/05/redis-agpl-license)). | MVP: Postgres queue table + one worker. Production: same unless throughput proves it too slow. |
| 157 | LiteLLM gateway, records usage per feature and user | Outdated | See line 105. Usage records are easy to write to our own table. | Thin provider module + `ai_usage` table. |
| 158 | Open-weight LLM on vLLM GPUs; frontier APIs as the API-only option | Overbuilt | vLLM is the right server if self-hosting ([vLLM](https://github.com/vllm-project/vllm)), but self-hosting is not needed. In-India API options: Bedrock Mumbai in-region open models; Claude Opus 5/Sonnet 5 marked "In-Region (bedrock-mantle)" (to confirm with AWS) ([AWS Bedrock regions](https://docs.aws.amazon.com/bedrock/latest/userguide/models-region-compatibility.html)). | MVP: Bedrock Mumbai in-region model, chosen by our Hindi eval. Production: same, with Sarvam 105B/30B as a switchable sovereign option (report). |
| 159 | Embeddings: BGE-M3 | Outdated | BGE-M3 is from Jan 2024 (PROGRESS.md). In-region in Mumbai: Cohere Embed Multilingual, Titan V2 (`india_region_ai_hosting.md`). | MVP and production: pick from 3-4 current multilingual models by the Hinglish retrieval test. |
| 160 | STT: Whisper large-v3 + IndicConformer self-hosted; Bhashini or Sarvam as fallbacks | Wrong | On Vaani (IISc, 2026), Whisper-large-v3 had 32.8% Hindi WER, last of ten; Sarvam Saaras v3 19.5%, IndicConformer 20.0% ([Vaani, arXiv 2606.21408](https://arxiv.org/abs/2606.21408)). Sarvam batch gives word timestamps and diarization ([Sarvam Batch API](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/batch-api)). | MVP: Sarvam primary (if it confirms India processing in writing). Production: Sarvam or self-hosted IndicConformer; Bhashini as a switchable provider. Drop Whisper. |
| 161 | TTS: Indic Parler-TTS self-hosted; Bhashini or Sarvam fallback | Outdated | The Indic Parler-TTS model card now points to a newer model, "Indic-Speak" ([HF](https://huggingface.co/ai4bharat/indic-parler-tts)). Sarvam Bulbul costs ₹2-3 per 1,000 characters ([Sarvam pricing](https://www.sarvam.ai/api-pricing)). | MVP: Sarvam Bulbul primary. Production: Bulbul self-hosted or the AI4Bharat successor, picked by a blind listening test. |
| 162 | Docling or Unstructured, with Tesseract OCR | Fine | Docling keeps page numbers. Tesseract quality on scanned Hindi circulars is unverified. | MVP: Docling; test a vision-LLM OCR on 10 scanned Hindi pages against Tesseract. Production: the winner. |
| 163 | Client's video tool or self-hosted BigBlueButton/Jitsi | Overbuilt | User's proposal: direct upload first (PROGRESS.md). Self-hosting a video platform is a product in itself. | MVP: upload + record-in-browser. Production: Teams/Zoom recording import if the tender asks; no self-hosted video. |
| 164 | Kubernetes with Helm; Prometheus, Grafana, Loki | Overbuilt | Kubernetes 1.36 and Helm 4 are current ([K8s 1.36](https://kubernetes.io/blog/2026/04/22/kubernetes-v1-36-release/); [Helm 4](https://helm.sh/blog/helm-4-released)) but are heavy for one person and a handful of services. ECS Express Mode gives a Fargate service with load balancer, TLS and autoscaling in one step, no extra charge ([AWS ECS Express Mode](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/express-service-overview.html)). App Runner closed to new customers on 30 Apr 2026, so don't pick it ([AWS notice](https://docs.aws.amazon.com/apprunner/latest/dg/apprunner-availability-change.html)). | MVP: containers on ECS Fargate (Express Mode), CloudWatch logs and alarms. Production: same on AWS; on an SDC, Docker Compose or k3s on VMs. Self-hosted Prometheus/Grafana only where there is no cloud log service. |

### Module 1: Deployment and environment (lines 253-317)

| Line(s) | What the doc says | Verdict | Dec 2026 best practice (with source links) | What we do instead (MVP / production) |
|---|---|---|---|---|
| 255 | Complete isolated installation per client; deploy once, then fixes only | Wrong | See line 22. | One deployment; regular releases. |
| 257 | Staging + production per client | Overbuilt (MVP) / Fine (prod) | The comparable bid asked for prod, DR and UAT ([CBoI RFP](https://centralbank.bank.in/sites/default/files/2025-12/CBoI%20RFP%20for%20LMS%20(12_12_2025).pdf)). | MVP: one demo environment. Production: prod + UAT + DR copy, one set for the buyer (not per site). |
| 261 | Private network, LB, WAF, TLS, DNS | Fine (prod) | Standard. | MVP: default VPC, ALB, ACM TLS. Production: private subnets and WAF. |
| 262 | Kubernetes cluster, CPU + GPU nodes | Overbuilt | See line 164. | ECS Fargate; no GPUs. |
| 263 | LMS core, AI API, workers, Keycloak | Overbuilt | Four app services where two do. | One web/API service + one worker. |
| 264 | vLLM, embeddings, STT, TTS self-hosted | Overbuilt | See lines 158-161. | APIs in India. |
| 265 | LMS DB, Postgres+pgvector, Redis, S3 storage | Overbuilt | See lines 153-156. | One Postgres + S3. |
| 266 | Prometheus, Grafana, Loki, backups | Overbuilt (MVP) | CloudWatch covers it on AWS. Grafana Cloud lists an AWS ap-south-1 region, but full in-India residency is not stated ([Grafana regions](https://grafana.com/docs/grafana-cloud/security-and-account-management/regional-availability/)). | MVP: CloudWatch. Production: CloudWatch, or self-hosted Grafana stack on an SDC. |
| 272 | Terraform for network, cluster, GPU pool, DBs, storage, DNS, backups | Outdated (tool) / Overbuilt (MVP) | IaC is right for production. Terraform is BSL-licensed and owned by IBM since Feb 2025; OpenTofu is the MPL-2.0 fork under the Linux Foundation ([Scalr comparison](https://scalr.com/learning-center/opentofu-vs-terraform); [Encore](https://encore.dev/articles/opentofu-vs-terraform)). | MVP: a short CDK or OpenTofu file for the few resources. Production: OpenTofu (portable to an Indian cloud) or CDK if AWS-only. |
| 276 | Helm chart, pinned versions, migrations, first admin | Overbuilt | Pinning and migrations are right; Helm only matters with Kubernetes. Helm 3 security fixes ended 11 Nov 2026 ([helm/helm](https://github.com/helm/helm)). | MVP and production: container images pinned by digest; migrations run at deploy; seed script for first admin. |
| 280 | Client config file: domain, branding, languages, AI mode, model routes, limits, integrations | Fine (idea) | Config over code is right. In a multi-site app it is a `site`/`tenant` settings row, not a file per install. | MVP: per-site settings table + env config for model routes. Production: same. |
| 284 | Secrets in a vault or sealed secrets | Fine (idea) / Overbuilt (tool) | Vault is BSL; OpenBao is the open fork (v2.6+, OpenSSF governance) ([OpenSSF](https://openssf.org/blog/2026/08/06/announcing-openbao-v2-6/)). | MVP: AWS Secrets Manager. Production: same on AWS; OpenBao only on an SDC. |
| 288 | Private image registry and offline bundle | Overbuilt (MVP) / Missing info (prod) | Needed only if the SDC is air-gapped, which is unknown. | MVP: ECR. Production: build the offline bundle only after a buyer confirms an air-gapped SDC. |
| 292 | Pipeline: provision, install, migrate, seed, smoke tests, staging sign-off, same versions to prod | Fine | Standard. Missing: pin CI actions by commit SHA. Trivy's GitHub Action had 75+ tags force-pushed to malware in March 2026 ([Aqua](https://www.aquasec.com/blog/trivy-supply-chain-attack/); [GHSA-69fq-xp46-6x23](https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23)). | MVP: GitHub Actions, actions pinned by SHA, smoke test of login/upload/chat/voice. Production: add UAT sign-off gate. |
| 296 | Fix = new image; staging then prod; Helm rollback | Fine (idea) | Image-based rollback works the same on ECS. | ECS rollback to the previous task definition. |
| 300 | PITR backups, versioned storage, tested restore, rebuild from IaC | Fine | RDS PITR + S3 versioning cover it. | MVP: RDS automated backups on. Production: a restore drill before go-live and each quarter; cross-region copy to Hyderabad. |
| 304 | Monitoring: health, errors, GPU, disk, backups; alerts | Fine (minus GPU) | Standard. | CloudWatch alarms to us; buyer admin gets a status page. |
| 308 | Usage counters; limits enforced at the gateway | Fine | Needed for per-site billing on a 22-unit subscription. | MVP: `ai_usage` table written by the provider module. Production: per-site quotas and a usage report. |
| 312 | Read-only mode, full data export, teardown | Fine | Government exit clauses need data export in open formats. | Production: per-site export (CSV/JSON + files). Not in MVP. |
| 314 | Steps: config → staging → client sign-off → prod → runbooks | Fine (prod) | Standard. | Production only. |
| 316 | Open items: offline install? alerts to us? | Fine | Real unknowns. | Ask at pre-bid, alongside SDC capabilities. |

### Module 14: Model serving and AI gateway (lines 885-943)

| Line(s) | What the doc says | Verdict | Dec 2026 best practice (with source links) | What we do instead (MVP / production) |
|---|---|---|---|---|
| 887 | One controlled route to models, enforcing mode, limits, logging | Fine | Good principle. | Provider module in our code. |
| 889-895 | Three hosting modes per client | Overbuilt | See line 23. | One mode: in-India APIs. Keep providers swappable by config. |
| 895 | API-only: OpenAI, Anthropic, Gemini or via Azure/Bedrock/Vertex | Wrong (as written) | Most of these process outside India. In India: Azure South India Standard gives only gpt-4o/gpt-4.1-mini/whisper; GPT-5 needs reserved PTU ([Microsoft Learn](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability)). Gemini in Mumbai needs Single Zone Provisioned Throughput ([Vertex data residency](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/learn/data-residency)). | Use only India-processing endpoints: Bedrock Mumbai in-region. List the rest as "not allowed". |
| 901 | LLM chosen by a Hindi test from Llama/Qwen/Gemma/Sarvam | Fine (method) | A Hindi eval on the buyer's material is the right way to pick (report). | Run the eval across Bedrock Mumbai in-region models + Sarvam 105B. |
| 902 | Self-hosted vision model (Qwen-VL, Gemma) | Overbuilt | Qwen3 VL 235B and Gemma 3 are in-region on Bedrock Mumbai (`india_region_ai_hosting.md`). | Use the in-region API if we need image input. |
| 903 | BGE-M3 + BGE reranker on TEI | Outdated | See line 159. | Pick by the retrieval test. |
| 904 | Whisper large-v3 + IndicConformer | Wrong (Whisper) | See line 160. | Sarvam; IndicConformer as self-host fallback. |
| 905 | Indic Parler-TTS + English voice | Outdated | See line 161. | Sarvam Bulbul. |
| 906 | Llama Guard safety filter on vLLM | Overbuilt (MVP) | The main risk here is ungrounded answers, handled by retrieval checks and "not in your material" refusals. gpt-oss-safeguard is in-region on Bedrock Mumbai if a classifier is needed (`india_region_ai_hosting.md`). | MVP: grounding check + refusal. Production: add an in-region safety classifier if the audit asks. |
| 912 | Routing by job name; modes as presets | Fine | Clean idea. | A route table: job → provider + model. |
| 916 | Mode enforcement + firewall egress allowlist | Fine (prod) | Egress allowlist is a strong residency control. | Production: egress only to AWS endpoints and Sarvam. |
| 918 | Load balancing and failover across model copies | Overbuilt | Managed APIs handle capacity. | One fallback model per job; clear "try again" message. |
| 922 | Priorities (live before batch), per-user/feature limits | Overbuilt (MVP) / Fine (prod) | Separate worker queue already keeps batch off the chat path. | MVP: batch jobs in the worker, chat inline. Production: per-site and per-user limits. |
| 926 | Usage logging: feature, user, model, tokens/seconds, latency, errors | Fine | Needed for cost and audit. | `ai_usage` table. |
| 930 | API keys held only in the gateway | Fine (idea) | Good. With LiteLLM it also concentrates risk (line 105). | Keys in Secrets Manager, read only by the provider module; Bedrock via IAM role, no key. |
| 932 | API-only specifics: India-region where offered, else client signs off; ZDR; masking; "only question and passages sent, never whole files"; embedding chosen at deploy; second provider; tests before go-live; record of what was sent | Mixed: Wrong / Fine | "Client signs off data leaving India" breaks the requirement: Wrong. "Never whole files" is false: transcription and summaries send whole recordings and documents to the provider: Wrong. On Bedrock, model providers "don't have access to... customer prompts and completions" ([AWS Bedrock data protection](https://docs.aws.amazon.com/bedrock/latest/userguide/data-protection.html)). Re-index on embedding change, tests before go-live, and a send log: Fine. | India-only processing. State plainly that whole files go to in-India speech and LLM services. Keep the send log and pre-go-live tests. |
| 934 | GPU layout with NVIDIA GPU operator, sizing per client | Overbuilt | Not needed without self-hosting. | None. |
| 936 | Model register: name, version, licence, checksum, test scores | Fine | Needed for audits and model-origin rules. | A simple register in the repo: model, provider, region, licence, eval score. |
| 938 | Change a model: run tests, switch route, roll back | Fine | Good practice. | Same, with our eval set. |
| 940 | Monitoring, private network, prompt logs with retention, no training | Fine (prod) | Standard. | Production: prompt logs kept per retention policy, in India. |
| 942 | Open items: peak users, external APIs, India-region rule, GPU types, model origin, LiteLLM speech | Fine (questions) / Missing | Missing the questions that matter most: is Bedrock in the MeitY-audited scope, and where does Sarvam's managed API process data (both open in `india_region_ai_hosting.md`). | Get both answers in writing before the bid. |

### Module 16: Infrastructure, security and compliance (lines 981-1003)

| Line(s) | What the doc says | Verdict | Dec 2026 best practice (with source links) | What we do instead (MVP / production) |
|---|---|---|---|---|
| 983 | Meet MeitY cloud, CERT-In, DPDP, GIGW/WCAG | Fine | These are the recurring constraints (report, "Compliance is a product feature"). | Production checklist. MVP: show India hosting and Hindi UI. |
| 987 | Network: only LB public, private subnets, WAF, DDoS, TLS 1.2+, K8s deny-all policies, egress allowlist, VPN/bastion with MFA | Fine (prod) / Overbuilt (MVP) | Standard. "K8s network policies" drop out without Kubernetes; security groups do the same job. Use SSM Session Manager in place of a bastion. | MVP: TLS, private DB. Production: the rest, using security groups and SSM. |
| 988 | Engineer access: least privilege, time-limited, logged, break-glass | Fine (prod) | Standard; CloudTrail logs admin API calls. | Production. |
| 989 | Per-installation KMS keys, vault, India residency in self-hosted/hybrid, sign-off in API-only, MeitY Cloud Selection Framework | Mixed | KMS: Fine. Vault: Overbuilt on AWS. Residency only in some modes: Wrong. MeitY issued a Cloud Selection Framework in March 2026 ([The Policy Edge](https://www.policyedge.in/p/government-cloud-reaches-2330-departments-as-india-expands-data-centres-and-ai-computing), secondary): Fine to cite. | One KMS key per buyer; all data, logs and AI processing in India in every mode. |
| 990 | Code review, Semgrep, Trivy, SBOM, signed images, ZAP, OWASP Top 10 + LLM Top 10, upload scanning, CSP | Fine (prod) / Missing | Right list. Missing: supply-chain hygiene after 2026's Trivy and LiteLLM incidents (pin actions by SHA, pin images by digest, delay new package versions, rotate CI secrets) ([Aqua](https://www.aquasec.com/blog/trivy-supply-chain-attack/); [Mend](https://mend.io/blog/litellm-1-107-0-compromised)). | MVP: Dependabot, pinned SHAs, upload type checks. Production: full list + pinning policy. |
| 991 | AI controls: scope filter before model call, injection defences, logging, red-team set, no training | Fine | The server-side enrolment filter is the most important control here. | MVP: site/enrolment filter in SQL (RLS) before retrieval. Production: add red-team set. |
| 992 | Central logs, WORM audit log, 180 days in India, NIC/NPL time, 6-hour CERT-In reporting | Fine | Matches the CERT-In April 2022 directions ([Internet Society brief](https://www.internetsociety.org/wp-content/uploads/2022/06/IIB-India-CERT-In-Directions-2022.pdf); [Linklaters](https://www.linklaters.com/en/insights/blogs/digilinks/2022/may/india-new-and-onerous-cyber-security-framework-and-breach-reporting-obligations)). | Production: CloudWatch Logs in Mumbai with 180+ day retention, audit table + S3 Object Lock, chrony to NIC/NPL. |
| 993 | PITR, versioned storage, tested restores, DR in second region/SDC, RPO/RTO per client | Fine | AWS Hyderabad is the second MeitY-empanelled India region ([AWS blog](https://aws.amazon.com/blogs/publicsector/accelerating-indias-digital-future-meity-empanels-aws-asia-pacific-hyderabad-region-government-workloads)). | Production: DR copy in Hyderabad. |
| 994 | DPDP: fiduciary/processor, consent, rights, retention, breach notice | Fine | Most DPDP Rules duties apply from about May 2027 ([PIB explainer](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/nov/doc20251117695301.pdf), via the report). | Production: consent screen, export/erase, retention jobs. MVP: notice text only. |
| 995 | WCAG 2.1 AA, GIGW 3.0, captions, axe, NVDA | Fine | GIGW 3.0 requires WCAG 2.1 AA ([guidelines.india.gov.in](https://guidelines.india.gov.in/)). Captions come free from our transcripts. | MVP: accessible components, captions on recordings. Production: axe in CI + NVDA pass. |
| 996 | Empanelled provider, CERT-In-empanelled VAPT yearly, docs | Fine | Standard for government go-live. | Production. |
| 997 | Monthly patching, staging first, rollback | Fine | Standard. Managed services cut the patch surface. | Production. |
| 999 | Reuse: provider services, Vault, Semgrep, Trivy, ZAP, axe, Loki, Prometheus, LMS privacy tools | Overbuilt | Use the provider's services and drop the self-hosted duplicates (Vault, Loki, Prometheus). | Provider services on AWS. |
| 1001 | Build: policies, gates, SBOMs, consent, export/erase, retention, audit log, red-team, runbook, audit docs | Fine (prod) | Right list for production. | Production backlog, not MVP. |
| 1003 | Open items: data classification, audit body, RPO/RTO, admin access | Fine | Real unknowns. | Ask at pre-bid. |

### Isolation, data protection and security (lines 1005-1047)

| Line(s) | What the doc says | Verdict | Dec 2026 best practice (with source links) | What we do instead (MVP / production) |
|---|---|---|---|---|
| 1007, 1013 | Separate network, cluster, DBs, storage and Keycloak per client | Overbuilt | Pool model with RLS is the standard for this size ([AWS RLS guidance](https://docs.aws.amazon.com/prescriptive-guidance/latest/saas-multitenant-managed-postgresql/rls.html)). Watch the pitfall: table owners bypass RLS unless `FORCE ROW LEVEL SECURITY` is set ([AWS Database Blog](https://aws.amazon.com/blogs/database/multi-tenant-data-isolation-with-postgresql-row-level-security)). | MVP: `site_id` + RLS with FORCE, app connects as a non-owner role, S3 prefix per site. Production: same; silo only on request. |
| 1014 | Every search filtered on the server by enrolment, before any model sees it | Fine | The key control for a grounded tutor. | Filter in SQL inside the retrieval query. |
| 1015 | Files via short-lived signed links, only to enrolled users | Fine | Standard S3 pattern. | Presigned S3 URLs, minutes-long expiry. |
| 1016 | Keycloak + client directory, MFA for admins | Fine (prod) | See line 152. | MVP: app login + admin MFA. Production: buyer IdP/Parichay. |
| 1017 | External AI only in hybrid/API-only; firewall allowlist | Fine (control) / Wrong (premise) | The allowlist is good; the idea that data may leave India is not. | Allowlist to in-India endpoints only. |
| 1021 | Self-hosted and hybrid: all data, backups, logs in India | Fine | Correct, but it must hold in every mode. | All modes. |
| 1023 | API-only: questions and passages go to the provider; India-region where available; client signs off | Wrong | See line 932. | India-only. |
| 1025 | No training on client content; no retention where offered | Fine | Bedrock keeps model providers out of prompts ([AWS](https://docs.aws.amazon.com/bedrock/latest/userguide/data-protection.html)). Sarvam's retention and region terms are not published (`india_region_ai_hosting.md`). | Get Sarvam's terms in writing. |
| 1027 | DPDP roles, consent, rights | Fine | See line 994. | Production. |
| 1029 | Retention per client, auto-delete | Fine | Needed. | Production: per-site retention settings + nightly delete job. |
| 1033 | TLS, per-installation key, vault | Fine / Overbuilt | KMS + Secrets Manager suffice on AWS. | As line 989. |
| 1035 | Only LB public, private subnets, deny-all policies, egress allowlist | Fine (prod) | Standard. | Production. |
| 1037 | RBAC (learner, trainer, client admin, support), admin MFA, time-limited engineer access | Fine / Missing | Missing a **site admin** role and a buyer-level admin that sees all 22 sites (report: "one admin per site, with reporting that rolls up to the buyer"). | Roles: learner, trainer, site admin, buyer admin, support. |
| 1039 | Secure pipeline: review, scanning, SBOM, signing, attack scan | Fine | See line 990 for the missing pinning rules. | As line 990. |
| 1041 | Append-only audit log of logins, admin actions, grade/attendance edits, AI requests | Fine | Attendance edits matter for government training records. | MVP: audit table for attendance edits. Production: full log + Object Lock export. |
| 1043 | 180 days logs in India, NIC/NPL time, 6-hour CERT-In reporting | Fine | Correct per CERT-In 2022 ([Internet Society](https://www.internetsociety.org/wp-content/uploads/2022/06/IIB-India-CERT-In-Directions-2022.pdf)). | Production. |
| 1045 | Answers only from sources, uploaded text as data, filters, red-team set | Fine | Right approach for a grounded tutor. | MVP: grounding + "not in your material". Production: red-team set. |
| 1047 | Independent audit before go-live, then yearly | Fine | Standard. | Production. |

### Cloud infrastructure and deployment (lines 1049-1115)

| Line(s) | What the doc says | Verdict | Dec 2026 best practice (with source links) | What we do instead (MVP / production) |
|---|---|---|---|---|
| 1051 | Own installation per client; deploy once; features as paid upgrades | Wrong | See line 22. | Shared release train. |
| 1053-1058 | Staging (test data) + production (backed up, DR) per client | Fine (prod) | Matches prod/UAT/DR reading of "3" ([CBoI RFP](https://centralbank.bank.in/sites/default/files/2025-12/CBoI%20RFP%20for%20LMS%20(12_12_2025).pdf)). | Production: prod + UAT + DR for the buyer. |
| 1060 | Dev environment with synthetic data; qty 3 may be environments | Fine | Correct caution. | Ask at pre-bid. |
| 1064 | Network: private net, LB, WAF, TLS, DNS | Fine (prod) | Standard. | Production. |
| 1066 | Kubernetes cluster with CPU and GPU nodes | Overbuilt | See line 164. | ECS Fargate; VMs + Compose or k3s on an SDC. |
| 1068 | LMS DB + Postgres/pgvector + Redis + object storage | Overbuilt | See line 153. | One Postgres + S3. |
| 1070 | Prometheus, Grafana, Loki | Overbuilt (on AWS) | See line 266. | CloudWatch. |
| 1074-1078 | Three AI hosting modes | Overbuilt / Wrong | See lines 23 and 895. | One in-India mode. |
| 1080 | Routes by job; same AI code in all modes; embedding chosen at deploy since switching means re-indexing | Fine | True and useful. | Keep: route table + re-index job ready. |
| 1084 | Per-client config file | Fine (idea) | See line 280. | Per-site settings. |
| 1086 | Terraform + Helm | Outdated / Overbuilt | See lines 272, 276. | OpenTofu or CDK; no Helm. |
| 1088 | Private registry inside each installation | Overbuilt | See line 288. | ECR; offline bundle only on confirmed need. |
| 1090 | Smoke tests on staging, client sign-off | Fine | Standard. | Keep. |
| 1092 | Same versions to prod; runbooks handed over | Fine | Standard. | Keep. |
| 1096 | Fixes as image versions, one-step rollback | Fine | Standard. | ECS rollback. |
| 1098 | PITR + versioned storage, restore tests | Fine | Standard. | Keep. |
| 1100 | DR copy in a second region or SDC | Fine | AWS Hyderabad is MeitY-empanelled ([AWS blog](https://aws.amazon.com/blogs/publicsector/accelerating-indias-digital-future-meity-empanels-aws-asia-pacific-hyderabad-region-government-workloads)). Note Bedrock Hyderabad has almost no in-region models, so DR for AI means a degraded mode or a cross-region call back to Mumbai (`india_region_ai_hosting.md`). | Production: DB and S3 copies in Hyderabad; AI DR plan written down. |
| 1104 | ~30 MeitY-empanelled providers, Indian and global | Fine | 30 as of Sept 2026 ([DD News](https://ddnews.gov.in/en/indias-cloud-ecosystem-expands-as-digital-adoption-drives-demand-for-secure-infrastructure/); [The Policy Edge](https://www.policyedge.in/p/government-cloud-reaches-2330-departments-as-india-expands-data-centres-and-ai-computing)). Confirm on MeitY's own list. | Check MeitY's list before the bid. |
| 1106 | Criterion: empanelment for the deployment model | Fine / Missing | Empanelment is per provider **and per audited service**. No source yet confirms Bedrock or SageMaker are in AWS's audited scope; Google's list omits Vertex AI ([Google MeitY](https://cloud.google.com/security/compliance/meity-india?no_redirect=true)). AWS posts its letters on AWS Artifact ([AWS MeitY](https://aws.amazon.com/compliance/MeitY/)). | Pull the AWS Artifact letter and check the service list. |
| 1108 | Criterion: GPU types in an India region | Outdated | The better criterion is "which models run pay-per-token with processing in India". GPUs matter only for self-hosting. | Replace with in-region model and speech availability. |
| 1110 | Criterion: managed K8s, managed DBs, S3 storage | Fine (minus K8s) | Managed Postgres and S3 API matter most. | Managed Postgres with pgvector, S3 API, container service. |
| 1112 | Criterion: second region for DR | Fine | AWS has Mumbai + Hyderabad. | Keep. |
| 1114 | Criterion: support terms and uptime | Fine | Standard. | Keep. |
| (whole section) | No cost estimate for any option | Missing | A per-site yearly price needs a monthly infra cost. | Estimate MVP and production monthly cost in rupees before pricing (AWS pricing calculator). |
| (whole section) | Nothing on what an SDC actually provides | Missing | SDCs may offer only VMs, no managed Postgres, S3 or GPUs, and may restrict internet (unverified; no source found). | Ask the buyer. Keep the app as containers + Postgres + S3 API so it runs on plain VMs. |

## Recommended architecture for this slice

### MVP (pitch, built in weeks by one person)

- **One deployment** in AWS Mumbai (ap-south-1), serving all 22 sites from one app. Every row carries `site_id`, enforced by PostgreSQL row-level security.
- **One web app** (our own UI) plus **one background worker**, both as containers on ECS Fargate (Express Mode). No Kubernetes, no Helm.
- **One managed PostgreSQL** (RDS 18) for training records, passages, vectors (pgvector), the job queue and usage counters. No Redis, no Celery, no second database.
- **S3** for files, recordings and generated audio, with versioning and a KMS key. Presigned links for downloads.
- **AI through a small provider module in our own code**, with a route table (job → provider + model). LLM and embeddings from Bedrock Mumbai in-region models, picked by our Hindi eval. Speech from Sarvam, once Sarvam confirms India processing in writing. No LiteLLM, no GPUs.
- **Login:** app accounts with roles (learner, trainer, site admin, buyer admin), MFA for admins. SSO later.
- **Ops:** CloudWatch logs and alarms, Secrets Manager, RDS automated backups, GitHub Actions with actions pinned by commit SHA. A short CDK or OpenTofu file for the handful of resources.
- **Rule:** no data and no AI call leaves India.

### Production (if the contract is won)

- **Same shape**, hardened: private subnets, WAF, egress allowlist to AWS endpoints and Sarvam only, CloudTrail, 180-day logs in Mumbai, NIC/NPL time sync, audit log with S3 Object Lock, CERT-In 6-hour runbook.
- **Three environments** for the buyer (prod, UAT, DR in Hyderabad), if that is what "qty 3" means. Not a stack per site.
- **SSO** to the buyer's IdP or Parichay over SAML/OIDC; add a shared Keycloak only if several IdPs must be brokered.
- **AI:** Bedrock Mumbai in-region models, with Sarvam 105B/30B and Bhashini as switchable providers. Self-hosted open models (vLLM, IndicConformer) only if a State Data Centre or air-gap rule forces it, and then on that site only.
- **Portability:** containers + PostgreSQL + S3 API + OpenTofu, so the same app can move to an Indian empanelled cloud or an SDC on plain VMs (Docker Compose or k3s; Ceph RGW, Garage or SeaweedFS in place of MinIO; OpenBao in place of Vault).
- **Releases** go to every customer on a regular cadence. Features are part of the subscription.
- **Before the bid:** confirm Bedrock and RDS are in AWS's MeitY-audited scope (AWS Artifact), get Sarvam's data-residency terms in writing, and ask what the SDC option provides.
