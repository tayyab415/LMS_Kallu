# Audit 02: AI ingestion, retrieval, tutor and Studio

Scope: the friend's doc, lines 166-229 (How it works), 653-774 (Module 10 ingestion and archive, Module 11 AI tutor) and 832-884 (Module 13 Studio). Audited 18 Dec 2026. Internal document: names models and vendors.

Verdicts: **Wrong**, **Outdated**, **Overbuilt**, **Missing**, **Fine**. "MVP" means the pitch prototype built in weeks. "Prod" means the production path. "Unverified" means I found no primary source.

## 1. Summary of the worst problems

1. **Hindi PDFs are the biggest blind spot.** Many Indian government circulars use legacy fonts such as Kruti Dev. Their text layer extracts as garbage, so Docling's "digital PDF" path gives wrong Hindi text with no error ([Digital Orientalist](https://digitalorientalist.com/2025/12/02/why-extracting-hindi-text-from-pdfs-is-so-much-harder-than-english-and-how-you-can-do-it/)). The doc has no check for this.
2. **Tesseract for scanned Hindi is outdated.** 2026 tests show VLMs beat classical OCR on Devanagari. Gemini 2.5 Flash scored chrF++ 86.3 on real scans, while classical EasyOCR fell to 58.3 ([arXiv 2606.29213](https://arxiv.org/abs/2606.29213)). Sarvam Vision 2.1 reports 87.4% word accuracy on its own Indic OCR bench (vendor figure) ([Sarvam](https://www.sarvam.ai/blogs/sarvam-vision-2-1)).
3. **BGE-M3 is a Feb 2024 model from a Chinese lab (BAAI).** It is dated, and it carries the same origin question the doc ignores for other models ([HF card](https://huggingface.co/BAAI/bge-m3)). Pick the embedding model with a Hinglish test, from models you can run or call inside India.
4. **The citation check only tests that a cited passage exists, not that it supports the claim.** In a 2026 medical RAG study, only 27-41% of citations were supported at sentence level ([VERICITE, BioNLP 2026](https://aclanthology.org/2026.bionlp-1.62/)).
5. **Hinglish is handled as an afterthought.** "Mixed Hindi-English works the same way" (line 761) is asserted, not tested. Code-mixed text sits weakly between Hindi and English in multilingual encoders ([arXiv 2603.19771](https://arxiv.org/html/2603.19771)). Romanised queries against Devanagari text are the main failure to test.
6. **Overbuilt for the MVP:** GPU Celery queues, self-hosted embedding batches, SCORM, a model gateway with hosting modes, 10 Studio outputs and a mind map. The MVP needs in-India APIs, one Postgres, and four Studio outputs.
7. **Slides lose their content.** "Text and speaker notes per slide" drops diagrams, charts and tables. Visual retrievers beat text-only pipelines on visually rich pages ([ViDoRe V3, arXiv 2601.08620](https://arxiv.org/html/2601.08620v2)).

## 2. Line-by-line table

### How it works (lines 166-229)

| Line(s) | What the doc says | Verdict | Dec 2026 best practice (sources) | What we do instead (MVP / Prod) |
|---|---|---|---|---|
| 168 | Index once per course; answer only from that course's material, with page or timestamp citations | Fine | This is the core of every grounded tutor; NotebookLM sets the user's expectation ([competitor report](<../reports/AI LMS competitor landscape India.md>)) | Keep. It is pitch moment one. |
| 172 | Upload PDF, Word, PPT, image, audio, video, link, or a recording from the video tool | Fine (MVP: Overbuilt) | Video-tool pull is out of the MVP per PROGRESS.md | MVP: upload of PDF, PPTX, DOCX, audio, video, plus record-in-browser. Prod: add links and Zoom/Teams pull. |
| 174 | Encrypted object storage plus a background job | Fine | Standard | MVP: S3 Mumbai with SSE, one worker. Prod: same, or the SDC's object store. |
| 176 | Parse to text with page numbers; OCR scans; a vision model describes images | Outdated / Missing | VLM page parsing now leads OCR benchmarks: Granite Docling V2 (Dec 2026, IBM-reported) ([MarkTechPost](https://www.marktechpost.com/2026/12/02/ibm-granite-docling-v2-doclang-document-conversion/)); Sarvam Vision 2.1 for Indic ([Sarvam](https://www.sarvam.ai/blogs/sarvam-vision-2-1)). Legacy-font Hindi PDFs need detection and an OCR fallback ([Digital Orientalist](https://digitalorientalist.com/2025/12/02/why-extracting-hindi-text-from-pdfs-is-so-much-harder-than-english-and-how-you-can-do-it/)) | MVP: digital text layer first; if Devanagari looks broken or the page has little text, send the page image to Sarvam Vision. Prod: same routing, or self-hosted Granite Docling V2 or Qwen3-VL for English pages if Sarvam data location is not confirmed. |
| 178 | Transcribe audio/video with timestamps on every sentence | Fine | Sarvam batch STT gives word-level timestamps, diarization up to 20 speakers, files up to 2 h ([Sarvam docs](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/batch-api)) | MVP: Sarvam Saaras batch. Prod: same or IndicConformer self-hosted (see Module 10 row). |
| 180 | Split into passages, multilingual embeddings, tag with course, batch, version, source | Fine in outline | See Module 10 rows 675-683 | See below. |
| 182 | Source shows Ready, citable from then on | Fine | — | Keep; show progress for long recordings. |
| 186 | Ask by text, voice or image, in English or Hindi | Fine, but Missing Hinglish | Hinglish is how trainees speak; code-mixed retrieval is under-researched ([arXiv 2603.19771](https://arxiv.org/html/2603.19771)) | Say "English, Hindi and Hinglish" and test all three. |
| 188 | Speech is transcribed; an image is described and the description added to the question | Fine (MVP) / Outdated (Prod) | Caption-then-search loses detail. Current VLMs take the image and passages together. Qwen3 VL 235B runs in-region in Bedrock Mumbai ([AWS regions page](https://docs.aws.amazon.com/bedrock/latest/userguide/models-region-compatibility.html), via our [hosting notes](<../research_notes/AI LMS competitor landscape India/india_region_ai_hosting.md>)) | MVP: caption-then-search, or leave image questions out. Prod: send the image to the answering VLM as well as using its caption for search. |
| 190 | Search only passages the learner may see | Fine | Server-side filter before retrieval is the right pattern | Keep. Put the scope filter in the SQL query, not in the prompt. |
| 192 | Model gateway picks self-hosted or frontier API per client hosting mode | Overbuilt (MVP) / Fine (Prod) | Every model must have an in-India endpoint. Only some Bedrock Mumbai models are in-region ([hosting notes](<../research_notes/AI LMS competitor landscape India/india_region_ai_hosting.md>)) | MVP: one in-region model behind a thin interface. Prod: a gateway (LiteLLM or similar) with an allowlist of in-India endpoints. |
| 194 | Numbered citations that open the page or play from the timestamp | Fine | NotebookLM-level standard | Keep. This is pitch-critical. |
| 196 | Says when material does not cover the question | Fine | See line 759 row for how | Keep. |
| 198 | Listen button, English or Hindi | Fine | Sarvam Bulbul, ₹2-3 per 1,000 chars ([Sarvam pricing](https://www.sarvam.ai/api-pricing)) | Keep. |
| 202 | Pick sources and format: short spoken explanation, or two-voice overview | Fine | NotebookLM India region cannot make Audio Overviews ([competitor report](<../reports/AI LMS competitor landscape India.md>)) | Keep. Pitch moment. |
| 204 | LLM writes the script from those sources only | Fine, Missing check | Same support gap as chat citations ([VERICITE](https://aclanthology.org/2026.bionlp-1.62/)) | MVP: keep the script's source list and show it. Prod: run the claim check (line 749 row) on the script before TTS. |
| 206 | TTS reads the script in chosen language and voices | Fine | Sarvam Bulbul has multiple Hindi voices; Indic Parler-TTS is an Apache 2.0 fallback ([HF](https://huggingface.co/ai4bharat/indic-parler-tts)) | MVP: Bulbul two voices. Prod: same or self-hosted. |
| 208 | Save audio with script and sources; trainer can publish to batch | Fine | — | Keep. |
| 212-220 | Schedule session; live online via video-tool API with attendance and auto recording pull; in-person QR attendance and upload | Fine as product; Overbuilt for MVP (live pull) | PROGRESS.md proposes direct upload instead of Zoom/Teams for the MVP | MVP: schedule, QR attendance, upload or record-in-browser. Prod: Zoom/Teams connectors if a tender asks. |
| 222 | Recording goes through ingestion; AI drafts summary with chapters, key points and a quiz | Fine | Chapters need timestamps; Sarvam gives word-level ones ([Sarvam docs](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/batch-api)) | Keep. This is the archive wedge. |
| 224 | Trainer reviews and edits, then publishes | Fine | Human review is still the reference standard for generated quiz items ([Springer review](https://link.springer.com/article/10.1007/s42979-024-02963-6)) | Keep. |
| 226 | Session page becomes a permanent, searchable archive entry | Fine | — | Keep. |
| 228 | Self-paced courses skip scheduling | Fine | — | Prod only. |

### Module 10: Content ingestion and archive (lines 653-715)

| Line(s) | What the doc says | Verdict | Dec 2026 best practice (sources) | What we do instead (MVP / Prod) |
|---|---|---|---|---|
| 655 | Purpose: every file becomes citable passages and a permanent archive | Fine | — | Keep. |
| 661 | Trigger: LMS event with file, version, course, batch, visibility, language | Fine | — | MVP: a DB row plus a job. Prod: same. Detect language; do not trust the uploader's tag. |
| 665 | Checksum skips unchanged files | Fine | Standard idempotency | Keep. Cheap. |
| 667, 689-697 | Extract by type (table) | see rows below | — | — |
| 691 | PDF, Word: Docling for text, headings, tables, pages | Fine for English; Missing for Hindi | Docling is current: it handles PDF, DOCX, PPTX, audio, and has a VLM pipeline with Granite Docling ([Docling formats](https://docling-project.github.io/docling/usage/supported_formats/)). It does not fix legacy-font Hindi text layers | MVP: Docling or PyMuPDF for English text layers; detect broken Devanagari (for example, a high share of Latin-Extended characters on a Hindi page, a heuristic from [this open project](https://www.mintlify.com/itsdivyanshjha/Meta-Data-Tag-Generator/features/ocr-support)) and route those pages to OCR. Prod: Docling with Granite Docling V2 for English layout; Indic pages to Sarvam Vision or a self-hosted VLM. |
| 692 | Scanned pages: Tesseract with English and Hindi data | Outdated | VLMs beat classical OCR on real Devanagari scans; best was Gemini 2.5 Flash 86.3 chrF++, Qwen3-VL-8B 75.2, while strong English OCR models fell (olmOCR-7B 40.5) ([arXiv 2606.29213](https://arxiv.org/abs/2606.29213)). Tesseract was not in that test. Sarvam Vision 2.1 claims 87.4% Indic word accuracy vs 79.4% for Gemini 3.6 Flash (vendor bench) ([Sarvam](https://www.sarvam.ai/blogs/sarvam-vision-2-1)); API caps 10 pages per job ([Analytics Vidhya](https://www.analyticsvidhya.com/blog/2026/09/sarvam-vision-2-1-review/)) | MVP: Sarvam Vision API. Prod: run our own 50-page Hindi scan test (real circulars) across Sarvam Vision, a self-hosted Qwen3-VL, and Tesseract as baseline. Do not trust English OCR leaderboards for Hindi. |
| 693 | PowerPoint: text and speaker notes per slide | Missing | Slides carry meaning in diagrams and charts. ViDoRe V3 finds visual retrievers beat text-based ones on visually rich corpora ([arXiv 2601.08620](https://arxiv.org/html/2601.08620v2)). Nemotron 3.5 Embed 8B embeds page images and text, Hindi evaluated (OpenMDW licence) ([NVIDIA](https://docs.api.nvidia.com/nim/reference/nvidia-nemotron-3_5-embed-8b)) | MVP: text + notes, plus a VLM description of each slide image, stored with the slide number. Prod: test page-image embeddings against text-only on our slide decks. |
| 694 | Images: OCR plus vision-model description | Fine | A single VLM call now does both | MVP: one VLM call per image. |
| 695 | Audio/video: ffmpeg, STT with timestamps and language detection | Fine | Sarvam batch STT ([docs](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/batch-api)); Vaani benchmark top tier is Sarvam, Gemini, IndicConformer ([arXiv 2606.21408](https://arxiv.org/abs/2606.21408)) | MVP: Sarvam batch with diarization. Store transcript in Devanagari and a romanised copy, so Hinglish queries in either script match. |
| 696 | SCORM: text from the package's HTML | Overbuilt (MVP) / Fine (Prod) | Most ATI material is PDFs, slides and recordings | MVP: skip. Prod: add if a buyer has SCORM content. |
| 697 | LMS pages: HTML to text | Fine | — | Prod. |
| 699 | Keep extracted text, transcript as captions, thumbnails | Fine | Captions (WebVTT) help accessibility rules (GIGW) | Keep. |
| 671 | Clean: strip headers/footers, normalise Devanagari, tag language per passage | Fine, Missing pieces | Unicode NFC normalisation and nukta handling are standard; legacy-font conversion is not covered ([Digital Orientalist](https://digitalorientalist.com/2025/12/02/why-extracting-hindi-text-from-pdfs-is-so-much-harder-than-english-and-how-you-can-do-it/)) | Keep; add legacy-font detection (row 691) and store a transliterated copy for search. |
| 675 | Split by structure into 300-500 token passages with small overlap | Fine (needs additions) | A 1,080-configuration study found structure-aware chunking often beats fixed size ([arXiv 2603.06976](https://arxiv.org/html/2603.06976)); another found simple structure-based methods beat LLM-guided chunking for corpus retrieval ([arXiv 2602.16974](https://arxiv.org/abs/2602.16974)). Prepending chunk context cut failed retrievals by 35%, and by 49% with BM25 ([Anthropic](https://www.anthropic.com/news/contextual-retrieval)). Late chunking is cheaper but lost relevance against contextual retrieval in one study ([arXiv 2504.19754](https://arxiv.org/html/2504.19754v1)) | MVP: structure-aware chunks of ~300-500 tokens; transcripts by speaker turn and topic, about 60-120 s windows; prepend a short header (document title, section, rule number, session date) to every chunk before embedding. Prod: tune size on the test set. Skip late chunking. |
| 679 | Embed with BGE-M3 on GPU batches | Outdated / Overbuilt | BGE-M3: paper Feb 2024, MIT, BAAI (China) ([HF](https://huggingface.co/BAAI/bge-m3)). Newer: Qwen3-Embedding (Apache 2.0, Alibaba; 70.58 on multilingual MTEB, mid-2025) ([Qwen](https://qwenlm.github.io/blog/qwen3-embedding)); EmbeddingGemma and EmbeddingGemma 2 (Google, Gemma terms) ([arXiv 2509.20354](https://arxiv.org/html/2509.20354v2), [EG2](https://arxiv.org/pdf/2610.37364)); Nemotron 3.5 Embed 8B (Oct 2026, evaluated on Hindi and Hinglish, OpenMDW-1.1) ([NVIDIA](https://docs.api.nvidia.com/nim/reference/nvidia-nemotron-3_5-embed-8b)); Jina v5 small is CC-BY-NC, so not usable commercially without a licence ([Jina](https://jina.ai/en-US/models/jina-embeddings-v5-text-small/)). In-India APIs: Cohere Embed Multilingual and Titan V2 in-region in Bedrock Mumbai; Cohere Embed v4 is Global only ([hosting notes](<../research_notes/AI LMS competitor landscape India/india_region_ai_hosting.md>)); Sarvam serves EmbeddingGemma 2 at ₹2 per 1M tokens, processing location not stated ([Sarvam docs](https://docs.sarvam.ai/api/token-factory/models/embeddinggemma-2)). No public Hinglish retrieval benchmark found | MVP: an API, no GPUs. Shortlist Cohere Embed Multilingual (Bedrock Mumbai), Sarvam EmbeddingGemma 2, and a self-hosted Qwen3-Embedding-0.6B or Nemotron 3.5 Embed 1B on CPU/one small GPU; pick by the Hinglish test (section 3). Prod: same winner, self-hosted if SDC. Ask the buyer whether Chinese-origin open weights are allowed (applies to BGE-M3 too). |
| 683 | Index: Postgres + pgvector with scope, version, language, anchor, model; full-text index | Fine | One Postgres matches PROGRESS.md. Postgres ships a Snowball `hindi` stemmer ([Postgres docs](https://www.postgresql.org/docs/current/textsearch-dictionaries.html)). True BM25 in Postgres: pg_textsearch 1.0 (Apr 2026, Postgres licence), needs `shared_preload_libraries` ([PostgreSQL news](https://www.postgresql.org/about/news/pg_textsearch-v10-3264)); RDS support unverified | MVP: pgvector + built-in `tsvector` (`simple` + `hindi` configs) on RDS Mumbai. Prod: pg_textsearch or ParadeDB if self-managed. |
| 687 | Status Ready or Failed with reason | Fine | — | Keep. |
| 701 | New version indexed before old removed; unpublish hides; delete removes; re-embed on model change; each passage records its model | Fine (Prod) | Standard; recording the model per vector avoids mixed spaces | MVP: delete-and-reindex is enough. Prod: as written. |
| 703 | Flag files with no text; highlight low-confidence transcript parts; transcript editor; speaker labels | Fine (Prod) | Whether Sarvam returns per-word confidence is unverified | MVP: flag no-text files; speaker labels from diarization. Prod: transcript editor with re-index. |
| 705 | Celery queues: documents (CPU), transcription (GPU), embeddings (GPU); priorities; retries | Overbuilt | With API-based STT and embeddings there is no GPU queue | MVP: one Postgres-backed job queue (for example `SELECT ... FOR UPDATE SKIP LOCKED`, or a library on it) with retries. Prod: separate queues only if self-hosting GPUs. |
| 707 | Archive: versions, transcripts, captions, AI outputs; search jumps to page or moment; retention; open export | Fine | — | MVP: search that jumps to timestamp. Prod: retention and export (DPDP). |
| 709 | All processing inside the installation; external API only if hosting mode allows; extracted text is data, never instructions | Fine | Prompt-injection via documents is a known risk | Keep. Every API must process in India; get Sarvam's processing location in writing (open question in PROGRESS.md). |
| 711 | Reuse: Docling, Tesseract, ffmpeg, LibreOffice, Whisper or IndicConformer, BGE-M3, Postgres, pgvector, Celery, Redis, Open Notebook | Mixed: Whisper Wrong, Tesseract and BGE-M3 Outdated, Celery/Redis Overbuilt, rest Fine | Whisper-large-v3 32.8% WER vs Sarvam 19.5% and IndicConformer 20.0% on Vaani ([arXiv 2606.21408](https://arxiv.org/abs/2606.21408)) | Drop Whisper, Tesseract (except as baseline), Celery, Redis. Keep Docling, ffmpeg, LibreOffice (for .ppt/.doc), Postgres, pgvector. Open Notebook is fine as a UI reference. |
| 713 | Build list | Fine | — | Trim to the MVP rows above. |
| 715 | Open items incl. scanned-Hindi OCR quality test | Fine | — | Make the Hindi OCR test and legacy-font check the first ingestion task. |

### Module 11: AI tutor (lines 717-773)

| Line(s) | What the doc says | Verdict | Dec 2026 best practice (sources) | What we do instead (MVP / Prod) |
|---|---|---|---|---|
| 719 | Text, voice or image; English or Hindi; answers only from course material with clickable citations | Fine; Missing Hinglish | — | Add Hinglish. |
| 725 | Input: question, ticked sources, language, recent conversation | Fine | NotebookLM-style source ticking | Keep. |
| 729 | Scope from token; allowed set ∩ ticked sources; filter on server before any model | Fine | Correct and important | Keep exactly. |
| 733 | Rewrite follow-ups as standalone; VLM reads images; detect language | Fine | Standard query rewriting | MVP: one cheap LLM call that rewrites and also outputs a romanised and a Devanagari form of the query for keyword matching. |
| 737 | Hybrid search (pgvector + full-text), merge, rerank top ~30, keep 6-8 | Fine | Hybrid + rerank is the measured best in Anthropic's test (failures 5.7% to 1.9%) ([Anthropic](https://www.anthropic.com/news/contextual-retrieval)). On MIRACL Hindi, BM25 alone 0.458 nDCG@10, hybrid 0.616 (model card, not the paper) ([miniMiracle](https://huggingface.co/prithivida/miniMiracle_hi_v1)). Rerankers: Qwen3-Reranker (Apache 2.0) and jina-reranker-v3 are close at the top; bge-reranker-v2-m3 still wins some short multilingual queries ([HAKARI-Bench](https://arxiv.org/pdf/2606.22778), [Jina](https://jina.ai/news/jina-reranker-v3-0-6b-listwise-reranker-for-sota-multilingual-retrieval/)). Jina v3 licence not checked | MVP: dense + Postgres full-text merged with RRF, then a reranker if one runs in India (self-hosted 0.6B reranker on CPU is feasible for 30 passages; latency unverified). Prod: choose reranker on the same test set. Section 3 covers the particulars variant. |
| (not in doc) | Long context instead of retrieval | Missing (as a considered option) | Long context beat RAG 73.1% vs 65.4% in one safety-training case study, at 26x input cost ([arXiv 2606.20898](https://arxiv.org/abs/2606.20898)). A course of 10 h recordings plus 500 pages is roughly 0.3-1M tokens (my estimate), beyond the 128k window of in-region open models such as gpt-oss-120b ([OpenAI](https://openai.com/index/introducing-gpt-oss/)). Per-learner scope also favours retrieval | Chat: RAG. Studio: send whole sources when they fit (line 857 row). |
| (not in doc) | Agentic, multi-step retrieval | Fine to omit (MVP) | Agentic RAG is not universally better and costs up to ~3.6x more (secondary citation) ([arXiv 2601.07711](https://arxiv.org/abs/2601.07711v1)); helps multi-hop queries ([arXiv 2604.09666](https://arxiv.org/abs/2604.09666)) | MVP: single-shot. Prod: allow one extra retrieval round for compare-type questions ("difference between circular X and Y") if the test set shows misses. |
| 741 | Input checks: harmful-content filter, injection patterns, topic policy | Fine in intent | Pattern lists catch little; the real defence is that passages are data and the model has no tools (line 765) | MVP: topic policy in the system prompt; no separate guard model. Prod: a guard model (row 769). |
| 745 | Rules: only from passages, cite [n], say when not covered, reply in learner's language; passages marked as data; streamed via gateway | Fine | Standard grounded prompt | Keep. Ask for a short verbatim quote per citation (see 749). |
| 749 | Check: every citation points to a supplied passage; remove invalid; output filter | Outdated (too weak) | Existence is not support: only 27-41% of citations were sentence-level supported in a 2026 study ([VERICITE](https://aclanthology.org/2026.bionlp-1.62/)). Current pattern: split into claims, check each against its cited span with NLI or an LLM judge ([eTracer, arXiv 2601.03669](https://arxiv.org/html/2601.03669); [VeriCite, arXiv 2510.11394](https://arxiv.org/abs/2510.11394v1)) | MVP: require a verbatim quote per citation and check it is a substring of the passage after Unicode normalisation (deterministic, cheap, works in Hindi). Prod: add a claim-support check with a small judge model; log unsupported rates. |
| 753 | Show: streamed answer, citation chips to page or second, Listen, feedback, Send to trainer, make flashcards/quiz | Fine | — | MVP: answer, chips, Listen, Send to trainer. |
| 757 | Log question, passages, answer, model, latency, feedback | Fine | Needed for audit and eval | Keep; set retention per DPDP. |
| 759 | Not covered: below a score threshold, no answer; unanswered-questions report | Fine idea; Missing calibration | Reranker scores are not comparable across models; one threshold alone gives false refusals | MVP: two gates: a reranker floor tuned on the test set's unanswerable questions, plus the model's own "not in material" output. Report both. |
| 761 | Multilingual embeddings handle Hindi↔English; quotes in source language; Hinglish "works the same way" | Wrong as an assumption | Code-mixed representations are weakly aligned to both languages ([arXiv 2603.19771](https://arxiv.org/html/2603.19771)); no Hinglish retrieval benchmark found | Test it (section 3). Index romanised copies of Hindi text and normalise query script. |
| 763 | Threads per course; retention; delete own chats; trainer mode searches drafts | Fine | — | Prod. |
| 765 | No tools or internet; passages cannot act as instructions; rate limits | Fine | — | Keep. |
| 767 | Per-client test set; re-run on every change; retrieval hit rate, citation accuracy, faithfulness (auto + human sample) | Fine; Missing detail | RAGAS-style judges need human calibration per language; decomposed checks align best with humans ([LoResLM 2026](https://aclanthology.org/2026.loreslm-1.15.pdf)); judges can favour their own outputs ([MEMERAG](https://arxiv.org/html/2502.17163v3)) | Build the 100-question set first (section 3). Use a judge from a different model family; hand-label 30 answers to check the judge. |
| 769 | Reuse: vLLM or APIs, reranker, pgvector, LiteLLM, Llama Guard, Open Notebook | Mixed | Llama Guard 4 (12B, Llama 4 licence) lists Hindi ([HF](https://huggingface.co/meta-llama/Llama-Guard-4-12B)). Alternatives: Qwen3Guard, 119 languages, Apache 2.0, streaming variant ([arXiv 2510.14276](https://arxiv.org/abs/2510.14276v1)); GPT OSS Safeguard 120B/20B is in-region in Bedrock Mumbai and takes a written policy ([hosting notes](<../research_notes/AI LMS competitor landscape India/india_region_ai_hosting.md>)). No Hinglish safety benchmark found | MVP: none beyond the LLM's own safety. Prod: GPT OSS Safeguard with a written course-topic policy, tested on 50 Hinglish red-team prompts. |
| 771 | Build list | Fine | — | Trim to MVP rows. |
| 773 | Open items: general-knowledge answers, trainer access to chats, image questions at launch, daily limits | Fine | — | MVP answers: course-only; image questions optional; no chat access for trainers, only the unanswered report. |

### Module 13: Studio (lines 832-884)

| Line(s) | What the doc says | Verdict | Dec 2026 best practice (sources) | What we do instead (MVP / Prod) |
|---|---|---|---|---|
| 834 | One-tap study aids for learners and drafts for trainers | Fine | — | Keep. |
| 838 | Session summary with chapters and key points, auto, reviewed | Fine | Core archive wedge | MVP: yes. |
| 839 | Draft quiz, auto or on request, reviewed before graded use | Fine | Distractor quality is the main weakness of generated MCQs; expert review stays the standard ([arXiv 2506.04851](https://arxiv.org/html/2506.04851v1)) | MVP: yes. |
| 840-841 | Summary/briefing; study guide | Fine (Prod) | — | MVP: summary only. |
| 842 | Flashcards | Fine | Cheap from the same schema | MVP: optional. |
| 843 | Practice quiz, ungraded, learner only, no review | Fine | Low risk because ungraded and cited | Prod. |
| 844 | Glossary | Overbuilt (MVP) | — | Later. Particulars column (section 3) can feed it for free. |
| 845 | Spoken explanation, audio overview | Fine | Pitch moment | MVP: yes. |
| 846 | Mind map (Phase 4) | Overbuilt | — | Drop. |
| 847 | Trainer co-pilot (Phase 3) | Overbuilt (MVP) | — | Later. |
| 853 | Request: type, sources checked against scope, options | Fine | — | Keep. |
| 857 | Gather: small sets whole; large sets summarised per section then combined | Fine, with a caveat | Map-reduce loses detail; whole-context answers were more accurate in one 2026 test ([arXiv 2606.20898](https://arxiv.org/abs/2606.20898)) | Send whole sources up to the model's window (a 90-min transcript is ~15-30k tokens, my estimate); map-reduce only above that. |
| 861 | Fixed schema per output; quiz item has question, options, answer, explanation, topic, difficulty, source anchor | Fine | Use constrained decoding, not prompt-and-pray: Bedrock structured outputs (GA Feb 2026, JSON Schema, select open-weight models) ([AWS](https://aws.amazon.com/about-aws/whats-new/2026/02/structured-outputs-available-amazon-bedrock)) | Keep; enforce with structured outputs. |
| 865 | Checks: schema, real passage, one correct option, no duplicates, second-model support check, language, length, filter; regenerate or drop | Fine; Missing two checks | Distractor plausibility matters most ([D-GEN, arXiv 2504.13439](https://arxiv.org/html/2504.13439v2)) | Keep; add answer-position balance and an "answerable from the cited passage alone" check. MVP can skip the second-model pass and rely on trainer review. |
| 869 | Save type, sources, versions, model, prompt version, creator, status | Fine | — | Keep. Cheap and needed for audit. |
| 873 | Stream short items; background for long ones | Fine | — | Keep. |
| 875 | Review queue, side-by-side with source, approve/reject, AI label, rejection reasons improve prompts | Fine | Strong for a government buyer | MVP: simple review screen with source beside item. |
| 877 | Outputs track source versions; "Source updated, regenerate?" | Fine (Prod) | — | Prod. |
| 879 | Exports: PDF; GIFT or Moodle XML or Frappe REST; daily limits | Wrong target | Frappe and Moodle are discarded (AGENTS.md); iGOT takes completions, not quiz XML | MVP: PDF and CSV. Prod: QTI or whatever the buyer's systems take; iGOT completion export. |
| 881 | Build list incl. Markmap | Overbuilt | — | Drop Markmap. |
| 883 | Open items: outputs at launch, auto vs on-request drafts, trainer visibility, spaced repetition | Fine | — | MVP answers: summary, quiz, audio overview, (flashcards); auto drafts after each session. |

## 3. The summaries + particulars retrieval design

**The design (PROGRESS.md):** per chunk, store raw text with page or timestamp, a short summary (embedded), the raw-text embedding, and an LLM-extracted "particulars" column (section and rule numbers, circulars, acronyms, dates, names). Search by embeddings, boost on particulars matches, rerank.

### Evidence for

- **Adding context to a chunk before embedding works.** Anthropic's contextual retrieval prepends a 50-100 token LLM-written context to each chunk. Failed retrievals fell 35% with embeddings alone ([Anthropic](https://www.anthropic.com/news/contextual-retrieval)). The summary vector is a close cousin of this.
- **Dense retrievers are weak on exact identifiers.** Entity-centric questions trip dense models that do well elsewhere ([Sciavolino et al., arXiv 2109.08535](https://arxiv.org/abs/2109.08535)). Rule 4(1)(b), circular 12/2024 and "DoPT OM dated 3 Jan" are exactly that kind of string. A particulars field targets the right weakness.
- **Particulars beat raw BM25 on Hinglish noise.** Raw keyword search on a Hinglish transcript fails when the query is romanised and the text is Devanagari, or on ASR spelling errors. An LLM can write particulars in a canonical form ("Rule 4(1)(b)", "CCS (Conduct) Rules 1964") plus variants. That is cleaner than BM25 over noisy text. This is the design's strongest point.
- **Index-side expansion has a long record.** Adding generated text to documents (doc2query) improved retrieval ([arXiv 1904.08375](https://arxiv.org/abs/1904.08375)). Summary nodes help long-document questions in RAPTOR ([arXiv 2401.18059](https://arxiv.org/abs/2401.18059)).
- **Cheap.** One LLM call per chunk at ingest. At Sarvam 105B prices (₹10 per 1M input tokens) a 500-page course costs a few rupees ([Sarvam pricing](https://www.sarvam.ai/api-pricing)).

### Evidence against

- **The particulars boost is a keyword signal.** It is lexical matching on a curated field. Disliking keyword search while relying on it is inconsistent. The honest question is not "keywords or not" but "keywords over raw text, over particulars, or both".
- **Most of Anthropic's gain came from adding BM25.** Contextual embeddings alone: 5.7% to 3.7% failures. Adding contextual BM25: 2.9%. Adding a reranker: 1.9% ([Anthropic](https://www.anthropic.com/news/contextual-retrieval)). Critics note the setup cannot separate context gains from plain hybrid gains ([Medium critique](https://medium.com/almond-ai/responding-to-anthropics-contextual-retrieval-for-rag-apps-why-context-is-not-all-you-need-af503985aa55)). On MIRACL Hindi, hybrid beat BM25 alone by a wide margin, 0.616 vs 0.458 nDCG@10 (model-card figure) ([miniMiracle](https://huggingface.co/prithivida/miniMiracle_hi_v1)). Keyword search still pulls weight in Hindi.
- **Summaries drop the detail people ask about.** A two-line summary rarely keeps the rule number or date. The summary vector helps "what is this about" questions and does little for exact lookups.
- **Two vectors per chunk** double storage and add a fusion weight to tune. Anthropic's version uses one vector: context plus chunk text, embedded together.
- **Extraction recall is a hidden failure.** If the LLM misses a circular number, no boost happens and nobody notices. This needs its own check (spot-check 50 chunks against a regex for numbers and dates).
- **No Hinglish evidence either way.** No public benchmark covers Hinglish retrieval ([Hindi-BEIR is monolingual](https://arxiv.org/html/2409.05401v3)). Every claim above is from English or Hindi data.

### My read

The particulars column is a good idea, and better than raw BM25 for Hinglish recordings. The separate summary vector is the weakest part. Prepending a context header to the chunk (one vector) probably gives most of its benefit. Keeping raw-text keyword search as a third signal is cheap in Postgres and likely helps on PDFs, where text is clean. Let the test decide.

### The test that should decide it

1. **Corpus:** one realistic course: 10-20 PDFs (English and Hindi, including at least two legacy-font or scanned circulars), one slide deck, and 3-5 hours of Hinglish class recordings.
2. **Questions:** 100, not 50. With 100 questions and a true hit rate near 80%, the 95% interval is about ±8 points (√(0.8×0.2/100) ≈ 0.04). With 50 it is about ±11, too wide to separate close designs. Mix:
   - 25 exact-identifier questions (rule, section, circular numbers, dates, names);
   - 25 conceptual questions;
   - 20 Hinglish, half romanised;
   - 15 cross-lingual (Hindi question, English source, and the reverse);
   - 15 with no answer in the material.
   Write them as trainees would type or speak them. Label the gold chunk(s) for each.
3. **Arms**, all with the same chunks and the same reranker:
   - A: raw-text dense only;
   - B: A + summary vector;
   - C: B + particulars boost (the proposed design);
   - D: A + Postgres full-text on raw text (Devanagari + romanised copies), merged with RRF;
   - E: contextual chunk (header + text, one vector) + particulars + full-text, RRF.
   Run each arm with 2-3 embedding models from the shortlist (row 679).
4. **Metrics:** recall@20 before rerank, hit@5 after rerank, per question type; false-answer rate on the 15 unanswerable questions; ingest cost and query latency.
5. **Paired comparison:** compare arms on the same questions (McNemar's test or a paired bootstrap), not on overall averages.
6. **Decision rule:** pick the simplest arm within 3 points of the best on hit@5 overall, and not more than 5 points worse on the exact-identifier and Hinglish groups. If C and E tie, take E's one-vector layout. If D ties C, keyword search on raw text stays as a cheap backstop regardless of taste.
7. **Who runs it:** ml-intern via the ml-intern-interactive skill writes the harness; we run it and check the labels by hand.

## 4. Recommended pipeline

### MVP (weeks, all processing in India)

1. Upload or record in browser; store in S3 Mumbai; one Postgres-backed job queue.
2. PDFs and DOCX: read the text layer with Docling. If a Hindi page looks garbled or empty, send the page image to Sarvam Vision. Slides: text, notes, and a VLM description per slide.
3. Recordings: Sarvam batch STT with diarization and word timestamps. Keep Devanagari and romanised copies.
4. Chunk by structure (sections, slides, speaker turns of 60-120 s). Prepend a context header. One LLM call per chunk extracts particulars.
5. One Postgres: pgvector, full-text (`simple` + `hindi`), particulars column, scope columns. Embedding model from an in-India API, picked by the 100-question test.
6. Query: rewrite follow-ups, normalise script, filter by scope in SQL, dense + particulars + full-text, RRF, rerank, keep 6-8.
7. Answer with an in-region LLM. Require a verbatim quote per citation and check it by substring match. Refuse when the reranker floor or the model says the material is silent.
8. Studio: session summary with chapters, draft quiz (structured output), two-voice Hindi audio overview, optional flashcards. All go through a trainer review screen.

### Production

1. Same pipeline; swap APIs for self-hosted models if the buyer picks an SDC (IndicConformer, a self-hosted VLM for OCR, the chosen open-weight embedder and reranker).
2. Add claim-level citation checking, a guard model (GPT OSS Safeguard with a written policy, tested on Hinglish), version-safe re-indexing, transcript editor, retention and export.
3. Test page-image retrieval for slides. Allow one extra retrieval round for compare-type questions if the test shows misses.
4. Re-run the 100-question test, plus a client-specific set, on every model, prompt or retrieval change.
