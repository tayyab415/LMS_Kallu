# AGENTS.md

Tayyab is building a narrow, polished MVP alone for a client pitch. Show what the product does and keep implementation details internal.

**The client brief, in the client's words (Tayyab, 29 Dec 2026):** "AI powered Learning Management Application to manage Training sessions with features like Multi-modal Chat, Voice explanations, archival of class & study material and 3rd Party integrations. Annual Subscription model."

This replaces the earlier one-line brief ("AI-based LMS", confirmed with Nikunj on 18 Dec 2026) and the still earlier account of a lost specification. The Indian government context comes from project discussions. The buyer's identity, users, workflows and procurement process remain open. [PROGRESS.md](PROGRESS.md) tracks each of the five named items against what the app does.

Read next:
- [PROGRESS.md](PROGRESS.md): status, decisions and open questions. Read it at the start of every session; update it before you stop.
- [reports/AI LMS competitor landscape India.md](<reports/AI LMS competitor landscape India.md>): the sourced competitor study (Dec 2026). Read it before scoping a feature, pricing, choosing a model or speech provider, or writing pitch material. Its notes are in `research_notes/`.
- [AI-LMS-Technical-Design-and-Implementation.md](AI-LMS-Technical-Design-and-Implementation.md): the design proposal dated 15 Dec 2026, converted from PDF. Untrusted: read the next section before opening it.

## How to use the earlier work

The design reflects assumptions about the project. Its bill of quantities, including 22 and 3, has no confirmed client basis. Do not use it for pricing, sizing, compliance promises or scope. Do not adopt its architecture, models or schedule by default.

Read [audit/00-summary.md](audit/00-summary.md) before proposing any architecture, model or plan. The audit evaluates that design. The competitor study explores one possible market. Neither tells us what this client wants. The internal explainer also predates the clarification.

## Product direction is open

**Audience: adult trainees and their trainers.** Tayyab, 29 Dec 2026: "dont be shallow" and "this isnt for 5yo kids". Anything a trainee or trainer reads or hears is written for a professional adult: full reasoning, worked steps, the course's own terms, no talking down. Build the complete version of a feature and state what is missing.

First identify who uses the LMS, what they do today and what they want to improve. Compare ideas by the outcome a user can demonstrate. Use the market as a benchmark and build in weeks.

The earlier institute concept combined sessions and attendance, a class archive, a tutor with page or timestamp citations, Hindi voice and India hosting. Keep it as one candidate. Confirm any need for iGOT, multi-site administration, integrations, languages and hosting separately. Keep model and speech providers swappable.

## Two audiences

Everything we write is one of two kinds. Keep them in separate files.
- **Internal:** architecture, models, vendors, costs, evals. Name anything here.
- **Pitch:** slides, demo scripts, client-facing text. Outcomes only: what a trainee or trainer sees, and public benchmark results ("top tier on IISc's and IIT Madras's 2026 Hindi speech benchmarks"). No model, vendor, framework or pipeline names, and no internal diagrams. Pitch claims are true and shown working in the MVP; later features are presented as roadmap phases.

## How we work

- **Scope first.** Before building, write the scope in PROGRESS.md and get Tayyab's yes: the claim the demo makes, what is in, what is out, and the done condition.
- **Goal loops.** Plan, build, verify, test, until the done condition holds. Record each loop's state in PROGRESS.md, since the next session starts fresh.
- **Agents.** Claude Code subagents and workflows for volume; GPT through T3 Code for capacity or a second view. Verify every agent result yourself before it reaches Tayyab or the pitch.
- **ML work** (Hindi evals, model comparisons, fine-tuning) goes to `ml-intern` through the ml-intern-interactive skill. Run its code before accepting its claims.
- **Facts carry sources.** Every number or claim about a competitor, price or benchmark cites a URL. Say when something is unverified.
- **Writing:** apply the unslop skill. Plain speech, short sentences, numbers instead of adjectives.

## Explainer videos for Tayyab

Tayyab is new to this domain. After a long run or a new concept (what an LMS is, how grounding works, what a BoQ is), make a short ELI5 explainer video. These are internal only.
- Context first: what the client wants, what the words mean, how one thing works. Results after.
- Explain with pictures, not text on screen. Make your own assets (SVG illustrations, icons, diagrams, charts drawn from real data) so a non-specialist can follow each idea.
- Any tool that works: Remotion (fast default), HTML/CSS, or Manim when it helps.
- Voiceover with Sarvam Bulbul (`bulbul:v4-flash`, voice `simran_en_narration`); transcribe each line back to check it.
- Subtitles are required: burned into the video, plus a captions file.
- Upload to S3 so the link opens on a phone. A reusable kit (`sprint/videos/kit/`, rules in `VIDEO_GUIDE.md`) is in the pilot repo archived in the private S3 bucket `lab-archive-d793bf16c1`; read its `INDEX.md` first.

## Resources and keys

- **Sarvam API** (`SARVAM_API_KEY`): speech-to-text, Hindi TTS and chat models for the MVP. Models, prices and gotchas are in `~/Downloads/threat-intel/AGENTS.md` under "Sarvam API Token Factory". The balance is shared with other projects; check dashboard.sarvam.ai before a large run.
- **AWS:** use the AWS MCP tools. Mumbai (ap-south-1) is the likely MVP host. Ask Tayyab before starting anything that costs money, stop anything idle, and record what you start in PROGRESS.md.
- **This Mac:** M2, 8 GB RAM, little free disk. Build and run the web app here; heavy models go to an API or the cloud.
- Keys live in `~/.dsh/.env` and `~/.gemini/.env`. Keep them out of this folder and out of output.
