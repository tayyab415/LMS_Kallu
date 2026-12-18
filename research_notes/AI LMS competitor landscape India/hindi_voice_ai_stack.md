# Hindi and Indian-language voice and LLM stack for a government AI LMS

Research date: 18 Dec 2026. Every number below has a URL. Vendor-reported numbers are marked as such. Where I could not verify something, it is listed under Gaps.

A note on reading WER numbers. Hindi WER depends heavily on how the reference is written. The Vaani benchmark (IISc/ARTPARK, Sep 2026) found that the same ten systems average 24.8% WER against one reference and 17.8% against three references, and that two human transcript sets disagree with each other by 10.4 to 13.3% WER ([Vaani v2, arXiv 2606.21408](https://arxiv.org/abs/2606.21408)). So a "20% WER" Hindi number is not as bad as it sounds, and numbers from different benchmarks cannot be compared directly.

## Speech-to-text for Hindi, Hinglish and long class recordings

### Takeaway
On the two independent 2026 Hindi/Indic benchmarks I could read in full, Sarvam (Saaras v3 / Sarvam Audio), Gemini Pro and AI4Bharat IndicConformer form the top tier, Google Chirp 3 is close behind, Azure is mid-pack, and OpenAI gpt-4o-transcribe and Deepgram Nova-3 fall off badly on real Indian speech even though they look fine on FLEURS. Sarvam is also the cheapest per hour among the Indic-specialist APIs and offers batch diarization, so it is the default MVP pick; IndicConformer is the open-weights fallback for self-hosting.

### Cited Findings

Independent benchmarks (most useful for the pitch)
- Vaani Benchmark v1.0 (ARTPARK, IISc Bangalore; v2 dated 18 Sep 2026): spontaneous Hindi speech from 102 districts, real-world recording conditions, three independent transcripts per clip. Hindi WER (single-ref / 2-ref / 3-ref): Gemini-3.1-Pro 19.0 / 15.6 / 12.3; Sarvam Saaras v3 19.5 / 16.4 / 13.1; IndicConformer-600M-multilingual (open) 20.0 / 16.8 / 13.1; Gemini-3.5-Flash 22.0 / 18.7 / 15.3; Google Chirp 3 22.5 / 19.2 / 15.6; Shrutam-HindiASR-1.0 (open) 24.5 / 21.5 / 18.1; Gemma4-E2B-IT (open) 26.2 / 23.2 / 19.4; Azure Speech 26.6 / 23.6 / 18.7; OmniASR LLM 1B 32.2 / 29.3 / 25.6; Whisper-large-v3 32.8 / 30.0 / 26.4 — [Vaani, arXiv 2606.21408](https://arxiv.org/abs/2606.21408) (I extracted Table 1 from the PDF)
- Vaani also reports human inter-annotator disagreement of 10.40 to 13.34% WER between transcript sets, and 6.63% when each set is scored against the other two, which is a practical "floor" for Hindi WER — [Vaani](https://arxiv.org/abs/2606.21408)
- Vaani: under noise from >25 dB to <5 dB SNR, IndicConformer degraded by only 3.7 points; with background speech, Chirp 3 did best and Whisper-large-v3 did much worse — [Vaani](https://arxiv.org/abs/2606.21408)
- Voice of India benchmark (IIT Madras + Josh Talks; arXiv v4 dated 3 Jul 2026): closed benchmark of unscripted telephone conversations, 15 languages, 306,230 utterances, 536 hours, 36,691 speakers, scored with orthography-aware WER. Tested 14 systems: Sarvam Audio, Saarika 2.5, Gemini 3 Pro/Flash, GPT-4o Transcribe, GPT-4o mini Transcribe, Amazon Transcribe, Deepgram Nova 3, AssemblyAI Universal, ElevenLabs Scribe v2, Microsoft STT, IndicConformer, Meta OmniASR 1B/7B — [Voice of India, arXiv 2604.19151](https://arxiv.org/abs/2604.19151)
- Voice of India Figure 3 (average WER across languages, six models): on FLEURS the order is Gemini 2.5 Pro 6.9%, Gemini 2.5 Flash 7.0%, ElevenLabs Scribe 7.6%, Sarvam Audio 8.2%, GPT-4o Transcribe 9.1%, Deepgram Nova 3 16.7%. On Voice of India lattice WER the order flips: Sarvam Audio 16.1%, Gemini 2.5 Flash 18.7%, Gemini 2.5 Pro 20.7%, ElevenLabs Scribe 21.7%, Deepgram Nova 3 30.9%, GPT-4o Transcribe 40.3% — [Voice of India](https://arxiv.org/abs/2604.19151)
- Voice of India groups Sarvam Audio, Gemini 3 Pro and IndicConformer as "Tier I"; Gemini 3 Flash and Microsoft STT as "Tier II, competent but fragile" (WER 21 to 30%); Deepgram Nova-3, OmniASR, GPT-4o-mini and AssemblyAI in "Tier III, WER ≥35%", with failures driven by wrong language detection and hallucination. Hindi-belt districts (UP, Delhi, Haryana, Rajasthan, MP) were mostly below 10% WER — [Voice of India](https://arxiv.org/abs/2604.19151)
- Voice of India: ElevenLabs Scribe WER rises from 15.31% to 25.20% and Gemini 3 Pro from 13.42% to 23.44% between best and worst audio-quality quartiles — [Voice of India](https://arxiv.org/abs/2604.19151)
- An agricultural-domain ASR study found Google Speech-to-Text lowest on Hindi at 16.2% WER (domain-specific; I did not verify the full tables) — [arXiv 2602.03868](https://arxiv.org/html/2602.03868v1)

Vendor-reported numbers
- Sarvam Saaras V3 (released 11 Feb 2026): ~19% WER on IndicVoices, 19.31% on the top-10-language subset, down from ~22% for Saaras v2.5. No Hindi-only number. Compared against GPT-4o Transcribe, Gemini 3 Pro, Deepgram Nova-3 and ElevenLabs Scribe v2 in charts but competitor numbers are not stated in text. Supports 22 scheduled languages plus English, code-mixed/Hinglish speech, batch and real-time diarization. Word timestamps are listed under a "coming soon" real-time endpoint — [Sarvam blog](https://www.sarvam.ai/blogs/asr)
- ElevenLabs claims 3.1% Hindi FLEURS WER for "Scribe" (version not named) and 5.5% for Scribe v1 on its Hindi page — [ElevenLabs Hindi STT](https://elevenlabs.io/ja/speech-to-text/hindi). FLEURS is read speech; Voice of India shows FLEURS overstates real-world quality.
- 60dB (a competitor, so not independent) reports Deepgram 20.69% and Sarvam 22.16% average Hindi WER across five datasets — [60db.ai](https://60db.ai/benchmarks/hindi-asr). This conflicts with both academic benchmarks above, which put Deepgram well behind.
- AI4Bharat original Vistaar paper (2023): IndicWhisper averaged about 13.6% WER across Hindi subsets — [Vistaar, arXiv 2305.15386](https://arxiv.org/abs/2305.15386). Older and on cleaner data; useful only as context.

Pricing
- Sarvam STT: ₹0.49/min pay-as-you-go (about ₹29.4/hour), ₹0.38/min on Business tier; batch with diarization ₹0.59/min PAYG (about ₹35.4/hour) to ₹0.47/min; ₹100 free credit on signup — [Sarvam pricing](https://www.sarvam.ai/api-pricing)
- OpenAI gpt-4o-transcribe about $0.006/min ($0.36/hour); token-billed so it varies — third-party figures from [AssemblyAI pricing guide](https://www.assemblyai.com/blog/speech-to-text-api-pricing) and [Synthorai](https://synthorai.io/blog/speech-to-text-api); not checked on OpenAI's page
- Google Chirp 3 about $0.016/min standard ($0.96/hour); Dynamic Batch tier is 75% cheaper (about $0.004/min) — third-party, [convertaudiototext.com](https://convertaudiototext.com/blog/speech-to-text-api-pricing-2026); sources disagree on streaming price
- Deepgram Nova-3 prerecorded $0.0043/min monolingual, $0.0052/min multilingual; another source says $0.0092/min multilingual — conflicting third-party figures, [tech-insider.org](https://tech-insider.org/speech-to-text-api-comparison-2026/)
- ElevenLabs Scribe v2: $0.22/hour on Vercel AI Gateway; realtime listed at $0.22/hour by ElevenLabs; launch price of Scribe v1 was $0.40/hour; batch v2 supports diarization — [Vercel](https://vercel.com/ai-gateway/models/elevenlabs/scribe-v2), [ElevenLabs realtime](https://elevenlabs.io/realtime-speech-to-text-api), [TechCrunch Feb 2025](https://techcrunch.com/2025/02/26/elevenlabs-is-launching-its-own-speech-to-text-model)

### Inferences
- For the pitch, the honest claim is something like "Our Hindi ASR is in the top tier on two independent 2026 academic benchmarks (Vaani, IISc; Voice of India, IIT Madras): about 19.5% single-reference WER and 13% multi-reference WER on spontaneous Hindi, against a human-disagreement floor of 10 to 13%." Do not quote FLEURS numbers (3 to 9%) as expected real-world quality.
- Classroom recordings are long, far-field, with one main speaker plus questions. None of the benchmarks are classroom audio. Plan an in-house test on 2 to 3 hours of the buyer's own recordings before quoting a number for their content.
- OpenAI gpt-4o-transcribe is a poor choice for Indian speech despite low price; Voice of India puts it last of six on real speech (40.3%).
- IndicConformer (open weights; licence not checked in this pass) is almost tied with Saaras v3 on Vaani and is noise-robust, so it is the natural self-hosted production model on a MeitY-empanelled GPU cloud. It does not do diarization by itself; pair it with a diarization model (e.g. pyannote) and a VAD/chunker for long files.
- Sarvam's per-hour cost (about ₹29 to ₹35/hour) is far below what a training buyer will notice; 1,000 hours of recordings is roughly ₹35,000 with diarization.

### Gaps
- No Hindi-only Saaras v3 number from Sarvam; Voice of India's per-language Hindi table was not legible in the extracted PDF, only the cross-language averages and district notes.
- Maximum file length and word-level timestamp support for Sarvam batch STT were not confirmed in docs I read; the blog lists word timestamps only for a coming real-time endpoint. Must check API docs before promising timestamped transcripts from Sarvam (Google, Azure, ElevenLabs Scribe and Whisper-family models do return timestamps, but I did not re-verify each in this pass).
- Azure batch transcription price per hour not found (pricing page renders values client-side).
- Bhashini ASR quality: no published WER for the Bhashini-hosted ASR models found. Bhashini largely serves AI4Bharat/IIT models, so IndicConformer numbers are a proxy, not a verified figure.

## Text-to-speech in Hindi, including two-voice audio overviews

### Takeaway
Sarvam Bulbul is the Hindi-first choice on price and Indic pronunciation; ElevenLabs is competitive on general audio quality but more expensive; Google Chirp 3 HD and Gemini-TTS are a hyperscaler option. No independent MOS study compares Bulbul v3, ElevenLabs and Indic Parler-TTS together, so the buyer pitch should rely on a blind listening test we run ourselves.

### Cited Findings
- Sarvam Bulbul pricing per 1,000 characters: Bulbul V4 Flash ₹2.00 PAYG (₹1.60 Business); Bulbul V3 ₹3.00 PAYG (₹2.60 Business); voice cloning ₹2.00 — [Sarvam pricing](https://www.sarvam.ai/api-pricing). That is ₹2,000 to ₹3,000 per million characters.
- Google Cloud TTS per 1M characters: Standard/WaveNet $4, Neural2 $16, Chirp 3 HD $30, Studio $160. Gemini-TTS billed per token, e.g. Gemini 3.8 Flash TTS (preview) $0.50 input / $9.00 output per 1M tokens through 31 Dec 2026, doubling from 1 Jan 2027; 25 audio tokens per second — [Google TTS pricing](https://cloud.google.com/text-to-speech/pricing)
- AI4Bharat Indic Parler-TTS: Apache 2.0, 0.9B params, 21 languages including Hindi, four Hindi voices (Rohit, Divya, Aman, Rani). Hindi "native speaker score" 84.79% fine-tuned (MOS-like, not standard MOS). Model card now recommends a newer model, "Indic-Speak" — [HF model card](https://huggingface.co/ai4bharat/indic-parler-tts)
- PSP accent benchmark preprint (2026): Sarvam Bulbul and Indic Parler-TTS beat ElevenLabs v3 and Cartesia Sonic-3 on per-phoneme accent dimensions, especially Telugu and Tamil — [arXiv 2604.25476](https://arxiv.org/html/2604.25476). Early preprint, not MOS.
- A vendor blog reports Hindi MOS Bulbul 4.5, ElevenLabs 4.2, Google 3.9, AI4Bharat 3.7, but its tables are inconsistent and the method is not described — [caller.digital](https://caller.digital/blog/indic-tts-benchmark-bulbul-elevenlabs-sarvam-google-ai4bharat-2026). Treat as unverified.
- Per Sarvam's own account relayed by Masai School, ElevenLabs v3 alpha led on general audio quality, and Bulbul V3 led on 8 kHz phone audio — [Masai School](https://www.masaischool.com/blog/best-ai-voice-generators-hindi/). Vendor-sourced.
- Azure bills TTS per 1M characters with 0.5M free neural characters/month; Neural and Neural HD are separate price lines — [Azure Speech pricing](https://azure.microsoft.com/en-in/pricing/details/speech). Rates did not render, so no number.

### Inferences
- For a two-voice "audio overview", the LLM writes a two-speaker script and TTS renders each turn with a different voice. Any TTS with two or more Hindi voices works. Bulbul, Google Chirp 3 HD/Gemini-TTS, ElevenLabs and Indic Parler (four Hindi voices) all qualify on that basis.
- Cost of a 10-minute Hindi overview is roughly 8,000 to 10,000 characters (my estimate), so about ₹20 to ₹30 per overview on Bulbul, cheap enough to pre-generate for every module.
- Hinglish and English technical terms in Devanagari text are where Hindi TTS usually breaks. Test with real course text containing acronyms and numbers.

### Gaps
- No independent MOS for Bulbul v3 or V4 Flash; no verified ElevenLabs per-character price in INR for API; Azure Hindi neural voice price not captured.
- I did not confirm whether Google's Gemini-TTS multi-speaker mode supports Hindi.
- Bhashini TTS quality: no published MOS found.

## LLMs for Hindi grounded answers and where they can be hosted

### Takeaway
There is no independent Indic RAG benchmark that settles which LLM gives the best grounded Hindi answers; even a UIDAI-authored August 2026 review rates Indic LLM evaluation maturity as "Low". Sarvam 105B is Apache-2.0, trained in India on IndiaAI compute and cheap on Sarvam's API, which makes it the most defensible sovereign pick, but independent general-reasoning scores place it below leading open models. The MVP should use a strong frontier model for answer quality, keep the model swappable, and run its own Hindi grounded-QA eval.

### Cited Findings
- Sarvam 30B and 105B: trained from scratch on IndiaAI Mission compute (Yotta Shakti H100 cluster), Apache 2.0, weights on Hugging Face and AIKosh from early March 2026 — [Artificial Analysis](https://artificialanalysis.ai/articles/sarvam-105b-Sarvam-30b-everything-you-need-to-know), [Wikipedia](https://en.wikipedia.org/wiki/Sarvam_AI)
- Artificial Analysis Intelligence Index: Sarvam 105B scores 18 and Sarvam 30B 12; it trails several ~100B open reasoning models — [Artificial Analysis on X](https://x.com/ArtificialAnlys/status/2039915097750151530)
- Sarvam-105B-1711 checkpoint scores 79.1 on Sarvam's own Indic suite versus 80.9 for the best model (GPT-6 Luna); one report notes the suite uses Gemini 3.1 Pro as a rubric judge — [Sarvam blog](https://www.sarvam.ai/blogs/sarvam-105b-1711), [Unite.AI](https://www.unite.ai/sarvam-ai-releases-open-weight-105b-checkpoint-for-enterprise-agents/). Vendor-run.
- Sarvam API LLM prices per 1M tokens (input / cached / output): Sarvam 105B ₹10 / ₹0.25 / ₹25 (introductory); Gemma 4 ₹35 / ₹10 / ₹90; GLM 5.3 Flash ₹13.5 / ₹2.5 / ₹45; DeepSeek V4.1 Flash ₹25 / ₹0.5 / ₹105 — [Sarvam pricing](https://www.sarvam.ai/api-pricing)
- Review of Indian foundation models (Agarwal and Jain, UIDAI, Aug 2026): covers Sarvam 30B/105B, BharatGen Param-1/Param2, Krutrim-2, Gnani and others. Each reports a different Indic suite (IndiVibe, MILU, BharatBench, SANSKRITI, IndicParam, HellaSwag Hindi, MMLU Hindi); almost all numbers are developer-reported; no Indic RAG or grounded-QA benchmark; Indic evaluation maturity scored 2/6 ("Low") with 0 for standardization and 0 for independent verification — [arXiv 2608.11891](https://arxiv.org/html/2608.11891v1)
- Sarvam says its stack can run private cloud, on-premise, hybrid or air-gapped, claims full data residency in India with ISO 27001 and SOC 2 Type II, and the Maharashtra government approved its "Indus" workspace across departments — [Sarvam site](https://www.sarvam.ai/), [Trust Center](https://www.sarvam.ai/trust-center), [Maharashtra](https://www.sarvam.ai/partnerships/maharashtra-government). Company claims.
- PIB (Feb 2026): Sarvam's GenAI stack to run inside UIDAI's on-premise infrastructure — [PIB PDF](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2026/feb/doc2026221797601.pdf)
- E2E Networks states it is MeitY-empanelled with Delhi NCR and Chennai regions — [E2E](https://www.e2enetworks.com/meity). Cyfuture and NeevCloud make similar claims — [Cyfuture](https://cyfuture.ai/data-centers), [NeevCloud](https://neevcloud.com/public-sector). Vendor claims, not checked against MeitY's list.
- MeitY has empanelled agencies to provide AI compute under the IndiaAI Mission — [IndiaAI](https://indiaai.gov.in/article/meity-accelerates-empanelment-of-agencies-to-provide-ai-compute-and-services-for-the-indiaai-mission)
- One commentary says that for SEBI-regulated entities, selecting an "India region" on a global AI API is not enough unless the underlying data centre is MeitY-empanelled and STQC-certified — [Simplismart](https://simplismart.ai/comparisons/why-data-residency-matters-for-ai-inference-in-india-rbi-sebi-and-dpdp-act-explained). Not verified against SEBI text; a government buyer may apply similar logic.

### Inferences
- For grounded chat, retrieval quality and citation discipline matter more than raw Hindi fluency. A mid-size model that answers only from retrieved passages, cites them, and refuses when nothing is found will look better to an auditor than a fluent model that guesses.
- MVP: use a frontier API model (GPT, Claude or Gemini) for answers and podcast scripts, and test Sarvam 105B side by side on the same eval set. Production: Sarvam 105B or Sarvam 30B (Apache 2.0) self-hosted on a MeitY-empanelled GPU cloud (E2E, Yotta, or similar) or in the State Data Centre, with the frontier model as an optional switch only if the buyer allows.
- Claiming "Indian sovereign model trained on IndiaAI compute" is a real selling point for this buyer, separate from accuracy.

### Gaps
- I did not verify which hyperscaler models (Azure OpenAI, Bedrock Claude, Vertex Gemini) are served from India regions, or whether those AI services fall under each provider's MeitY empanelment scope. This decides whether a frontier model can be used in production.
- No numeric Hindi comparison of GPT/Claude/Gemini versus Sarvam, Krutrim or BharatGen on a shared independent benchmark was found. No Indic RAG benchmark found.
- Yotta's MeitY empanelment and its model-serving offerings were not checked directly.

## Bhashini: services, access, cost, quality and whether tenders require it

### Takeaway
Bhashini integration shows up as a requirement in government tenders (a MeitY startup empanelment for multilingual sites, and a 2025 Gujarat tender), but I found no formal MeitY circular making it mandatory for all projects. Access is via ULCA registration, and in at least one tender the state provisions the Bhashini access. A Bhashini-compatible adapter in the MVP is cheap insurance and a scoring point.

### Cited Findings
- Access: register as an integrator on ULCA, verify email, generate an API key in My Profile; each integrator can create up to 5 keys — [Bhashini API docs](https://bhashini.gitbook.io/bhashini-apis/pre-requisites-and-onboarding). A newer flow reportedly adds a DIBD team review before credentials are visible (third-party; [productgrowth.in](https://productgrowth.in/insights/ai-ml/bhashini-api-integration-guide-indian-languages/)).
- A third-party guide says Bhashini docs describe API usage as for proof of concept, with production or paid use requiring contact with the team; another calls the APIs free. Conflicting and unverified — [productgrowth.in](https://productgrowth.in/insights/ai-ml/bhashini-api-integration-guide-indian-languages/)
- A DIBD request for information lists inference-based pricing (one inference = one transaction) as a pricing model for cloud providers hosting Bhashini — [Bhashini EoI PDF](https://bhashini.gov.in/static/media/tenderEoi5.9654101f46ef9dd70f01.pdf)
- Gujarat 2025 tender: "bidder is required to integrate Bhashini for all Indian language," and Bhashini, Aadhaar and GSRTC APIs "will be provisioned by TCGL" — [GIL Gujarat tender PDF](https://gil.gujarat.gov.in/tendercms/TenderDocs/2025124142611718.pdf)
- MeitY empanelment of up to 10 DPIIT startups to build multilingual government websites and apps listed Bhashini integration as a key requirement, along with GIGW compliance and CERT-In-empanelled security audits (mid-2025) — [Silicon India](https://www.siliconindia.com/news/startups/government-invites-startups-to-build-multilingual-digital-platforms-using-ai-tool-bhashini-nid-236814-cid-19.html)
- Tripura (Jan 2025), Mizoram and Bihar signed MoUs with DIBD to integrate Bhashini into e-governance systems — [MediaNama](https://www.medianama.com/2025/01/223-it-ministry-bhashini-integration-tripura-e-governance-platforms/), [Eminent IAS](https://www.eminent-ias.com/daily-updates/state-level-integration-of-bhashini-mizoram-bihar-mous-for-multilingual-governance-and-linguistic-preservation)
- Nov 2026: Bhashini integrated into more than 800 government websites; new MoU with the Social Justice Ministry — [Hindusthan Samachar](https://english.hindusthansamachar.in/Encyc/2026/11/26/Bhashani-Mou-IT-ministry-22-la.php)
- A policy think tank recommends making Bhashini mandatory in all citizen services, which is advocacy, not policy — [IMPRI](https://www.impriindia.com/insights/policy-update/bhashini-bhasha-interface-for-india/)

### Inferences
- Build a provider interface for ASR, TTS and translation with Bhashini as one adapter. Even if Sarvam or IndicConformer handles the main traffic, being able to say "Bhashini-integrated, switchable per service" answers the tender clause.
- For a state buyer, ask early whether they or their nodal agency already hold Bhashini credentials, as in the Gujarat model.

### Gaps
- No official Bhashini price list or SLA for production use found. No published WER/MOS for Bhashini-hosted ASR/TTS. Current list of Bhashini services was not captured from the official site in this pass (commonly ASR, TTS, NMT, transliteration, OCR, but not verified here).
- No central government circular found making Bhashini mandatory.

## What "good" looks like to an Indian government training buyer, and the recommended stacks

### Takeaway
From the tender language found, "good" means: data stays in India on MeitY-empanelled cloud or the State Data Centre; Bhashini integration; GIGW compliance and a CERT-In-empanelled security audit; coverage of Hindi and the state language; and quality claims backed by Indian benchmarks rather than vendor marketing. The cheapest-good MVP is Sarvam APIs plus a frontier LLM; the production-defensible stack is open Indian models self-hosted in India with Bhashini as a switchable provider.

### Cited Findings
- GIGW compliance and CERT-In-empanelled security audits were required in the MeitY multilingual-website startup empanelment — [Silicon India](https://www.siliconindia.com/news/startups/government-invites-startups-to-build-multilingual-digital-platforms-using-ai-tool-bhashini-nid-236814-cid-19.html)
- Bhashini integration required in a Gujarat tender — [GIL Gujarat](https://gil.gujarat.gov.in/tendercms/TenderDocs/2025124142611718.pdf)
- Public benchmarks like FLEURS can overestimate real-world ASR quality, and single-reference WER exaggerates errors — [Voice of India](https://arxiv.org/abs/2604.19151), [Vaani](https://arxiv.org/abs/2606.21408)
- Sarvam open weights (Apache 2.0) on AIKosh, the IndiaAI platform — [Artificial Analysis](https://artificialanalysis.ai/articles/sarvam-105b-Sarvam-30b-everything-you-need-to-know)

### Inferences (recommendations)

Cheapest-good MVP stack (APIs, fast to build)
- STT: Sarvam Saaras v3 batch with diarization (about ₹35/hour). Top tier on Vaani and Voice of India. Fallback: Gemini Pro or Google Chirp 3 if word timestamps from Sarvam batch turn out to be missing.
- Spoken questions: Sarvam STT real-time/WebSocket (₹0.49/min).
- TTS: Sarvam Bulbul V3 or V4 Flash (₹2 to ₹3 per 1,000 chars), two Hindi voices for overviews.
- LLM: one frontier model via API for grounded answers and podcast scripts, with Sarvam 105B tested on the same eval. Sarvam 105B is ₹10/₹25 per 1M tokens, so cost is not the deciding factor.
- Embeddings and retrieval: not researched here.
- Bhashini adapter wired in for at least translation or TTS, so the demo can show it.

Production-defensible stack (sovereign, auditable)
- Hosting: MeitY-empanelled Indian GPU cloud (E2E, Yotta or similar, verify empanelment) or the State Data Centre.
- STT: AI4Bharat IndicConformer-600M self-hosted, plus a diarization model and VAD chunking; or Sarvam on-prem if licensed. IndicConformer matched Saaras v3 within 0.5 points on Vaani.
- TTS: Indic Parler-TTS / AI4Bharat Indic-Speak (Apache 2.0) self-hosted, or Sarvam on-prem.
- LLM: Sarvam 30B or 105B (Apache 2.0, trained on IndiaAI compute) self-hosted.
- Bhashini as a selectable provider for every speech and translation service.
- Quality evidence: a frozen in-house eval set (Hindi, English, Hinglish questions over the buyer's course material; 2 to 3 hours of their class recordings) reported alongside Vaani and Voice of India numbers.

What to claim in the pitch, honestly
- "Hindi transcription accuracy in the top tier of independent 2026 Indian benchmarks (Vaani, IISc; Voice of India, IIT Madras)", citing 19.5% single-reference / 13.1% three-reference WER for Saaras v3 on Vaani. Add that human transcribers disagree with each other by 10 to 13% on the same audio.
- Avoid "99% accuracy" or FLEURS-based numbers.
- For LLM answer quality, report your own grounded-QA results (answer correct, citation correct, refusal when out of scope) because no independent Indic RAG benchmark exists.

### Gaps
- I found no published evaluation criteria from an Indian government training buyer (e.g. iGOT Karmayogi or a state ATI) specific to AI LMS features. The criteria above are drawn from adjacent tenders.
- DPDP Act obligations for recorded classes (consent, retention) were not researched here.
