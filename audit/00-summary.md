# Audit of the friend's design doc (18 Dec 2026)

> Brief correction, 18 Dec 2026. Tayyab confirmed that the client only said "AI-based LMS". References below to a client specification, quantities, buyer profile or required features reflect earlier assumptions.

Five line-by-line audits of `AI-LMS-Technical-Design-and-Implementation.md` against December 2026 practice. Each file has a table: line, what the doc says, verdict (Wrong / Outdated / Overbuilt / Missing / Fine), current best practice with sources, and what we do instead.

| File | Covers (doc lines) |
|---|---|
| [01-architecture-infra.md](01-architecture-infra.md) | Purpose, architecture, stack, Module 1, Module 14, Module 16, security, cloud and deployment (1–28, 85–165, 253–317, 885–943, 981–1115) |
| [02-ai-ingestion-retrieval.md](02-ai-ingestion-retrieval.md) | How it works, Module 10 ingestion, Module 11 tutor, Module 13 Studio (166–229, 653–774, 832–884) |
| [03-voice-ux.md](03-voice-ux.md) | Module 12 voice, user experience (775–831, 1116–1245) |
| [04-lms-modules-integrations.md](04-lms-modules-integrations.md) | Modules 2–9, Module 15, Frappe vs Moodle (230–652, 944–980, 1265–1300) |
| [05-product-plan-risks.md](05-product-plan-risks.md) | What an LMS is, product overview, differentiators, plan, risks, open items, sources (29–84, 1246–1264, 1301–1400) |

## The worst findings

1. **Wrong framing.** The spec leads with "manage training sessions". The doc treats sessions, attendance and the archive as "LMS basics" to borrow, and sells an LMS plus a NotebookLM copy. Sessions and the recording archive are the product; the tutor is one feature of it.
2. **A full stack per client.** Kubernetes, Keycloak, Vault, monitoring and GPUs for every client, in staging and production. The likely buyer is one client with 22 sites: one deployment with a `site_id` on every row is enough.
3. **A frozen product on an annual subscription.** "Deployed once, then fixes only."
4. **A mode that breaks the core rule.** "API-only" lets data leave India with sign-off. Its claim that whole files are never sent is false: transcription sends whole recordings.
5. **Weak or dated model picks.**
   - Whisper large-v3 came last of ten systems on real Hindi speech.
   - Indic Parler-TTS has been superseded by Indic-Speak.
   - BGE-M3 dates from early 2024 and comes from a Chinese lab.
   - Tesseract is weak on Hindi scans.
6. **The tooling is dated or risky.**
   - MinIO's community edition was archived in 2026.
   - LiteLLM had poisoned PyPI releases in March and October 2026.
   - The doc has no rules for pinning versions or securing its supply chain.
7. **Gaps no one noticed.**
   - Legacy-font Hindi PDFs (Kruti Dev) extract as garbage, with no error.
   - The citation check only confirms a citation exists, not that it supports the claim.
   - AI-generated audio has no spoken disclosure (the IT Rules amendment in force from Feb 2026 may require one).
   - There is no consent design for recordings or voice.
8. **The plan is backwards.** Voice, the archive and integrations come in Phases 2–3, after 10–12 weeks of infrastructure no evaluator sees. The 30–32 weeks are sized for a team, and there is no pitch milestone.
9. **The risk register misses the bid itself.** L1 vs QCBS scoring, eligibility, free rivals (iGOT, Zoho), model-origin rules and data-residency proof are all absent.

## What the doc got right

- The server-side enrolment filter before any model sees data.
- Hybrid search with reranking.
- Citations to a page or timestamp.
- Trainer review before AI content is published.
- Quizzes generated in a fixed structure.
- Signed file links.
- Version tracking.
- The CERT-In, DPDP and GIGW items.
- Deleting learner voice after transcription.

## The replacement in one paragraph

**MVP (about 6 weeks, one person with agents):**
- **App:** a lean custom app on one managed PostgreSQL with pgvector, plus S3, in AWS Mumbai, with one web app and one worker. No Frappe or Moodle, no Kubernetes, no GPUs.
- **AI providers:** called through a small provider module in our own code. Sarvam for speech in and out. In-India models on Bedrock for answers, preferring non-Chinese-origin models for anything the buyer sees.
- **Features:** direct upload and record-in-browser; a cited Hindi/Hinglish tutor; a two-voice audio overview; sessions with QR attendance; a 22-site dashboard; an iGOT completions export.

**Production after a win:** the same shape, hardened, with three environments and portable to an Indian cloud or a State Data Centre.

**Open choices**, with the tests or checks that decide them:
- **Retrieval design:** the 100-question test in 02.
- **Embedding model:** the same test.
- **Data residency:** written confirmation from Sarvam and AWS.
