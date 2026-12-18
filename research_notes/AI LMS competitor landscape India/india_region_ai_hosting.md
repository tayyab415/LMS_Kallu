# India-region AI hosting for a government AI LMS (status as of 18 Dec 2026)

Scope: which LLMs and speech services can run with data stored and processed inside India, on MeitY-empanelled cloud, for an MVP LMS (grounded chat, Hindi/English voice in/out, timestamped transcription of class recordings, audio overviews).

Method note: the Azure, AWS and Google region tables below come from the live vendor doc pages, downloaded on 18 Dec 2026 and parsed table by table (not from search snippets). Model names such as "GPT-6.x" and "Claude Opus 5" are copied as the pages print them. Press and blog figures are marked as secondary. Firecrawl was out of credits, so a few items rely on search-engine summaries; those are flagged "via search summary, not fetched directly".

## 1. Azure OpenAI / Azure AI Foundry in India: which GPT models process data in India, and is Azure India MeitY-empanelled?

### Takeaway
Azure OpenAI lists only **South India** (Chennai). Central India does not appear anywhere in the Foundry region-availability tables. Processing stays in the India geography only on the "Standard" (regional) and "Regional Provisioned" deployment types. Standard pay-per-token in South India gives only gpt-4o, gpt-4.1-mini, embeddings and whisper. GPT-5, GPT-5.1 and gpt-5.4-mini stay in India only on Regional Provisioned (reserved PTU) capacity. Newer models (GPT-5.5, GPT-6.x) and all realtime/voice models in South India are Global or APAC Data Zone, which can process outside India. Microsoft holds MeitY empanelment, but its compliance page does not say whether Azure OpenAI is among the audited services.

### Cited Findings
- Microsoft's deployment-types page (updated 12 Aug 2026) says data at rest stays in the chosen geography, but inference data is processed as follows: "Global types: May be processed in any Azure region"; Data Zone types are processed "only within the Microsoft-specified data zone (US, EU, or Asia Pacific (APAC))"; "Standard and Regional Provisioned types: Prompts and responses are processed within the customer-specified Azure geography." — [Microsoft Learn, Deployment types](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/deployment-types)
- The same page: "The APAC Data Zone covers multiple Asia Pacific regions. Microsoft can add regions to either data zone without prior notice." The APAC zone is therefore not India-only. — [Microsoft Learn, Deployment types](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/deployment-types)
- Same page: geography-based deployment types "arrive last, have no guaranteed availability date, and depend on capacity that frees up as older models retire." — [Microsoft Learn, Deployment types](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/deployment-types)
- Region-availability page (ms.date 3 Sep 2026; fetched 18 Dec 2026). The only India region is `southindia`; "centralindia" appears 0 times. South India by deployment type, parsed from the page tables — [Microsoft Learn, Region availability for Foundry Models sold by Azure](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability):
  - **Standard (regional, processed in India):** gpt-4o, gpt-4.1-mini, text-embedding-3-large, text-embedding-ada-002, whisper.
  - **Regional Provisioned (reserved PTU, processed in India):** gpt-4.1, gpt-4.1-mini, gpt-4o, gpt-4o-mini, gpt-5, gpt-5-mini, gpt-5.1, gpt-5.4-mini, o3-mini.
  - **Data Zone Standard (APAC zone, may leave India):** gpt-5.2, gpt-5.3-codex, gpt-5.4, gpt-5.4-mini, gpt-5.6-sol, gpt-6-luna, gpt-6.1-sol, gpt-6.1-terra, gpt-6.2-astra, gpt-6.2-sol, gpt-6.3-astra, gpt-chat-latest, model-router, embeddings.
  - **Data Zone Provisioned (APAC):** gpt-5.2, gpt-5.6-sol.
  - **Global Standard (any region):** all current models, including gpt-5.5, gpt-6.x, gpt-realtime / gpt-realtime-2.1 / gpt-realtime-mini, gpt-live-1/1.1, gpt-4o-transcribe, gpt-4o-transcribe-diarize, gpt-transcribe, gpt-realtime-translate, plus partner models (DeepSeek-V4, Llama-3.3-70B, Mistral-Large-3, grok-4.x, Kimi-K2.x, Phi-4, Cohere).
  - **Global Provisioned (any region), partner models:** DeepSeek-V3.2, Llama-3.3-70B-Instruct.
- The Foundry models page (updated 16 Dec 2026) confirms the current lineup: GPT-6.3/6.2/6.1/6, GPT-5.6, GPT-5.5, GPT-5.4, plus gpt-oss and audio models. — [Microsoft Learn, Foundry Models sold by Azure](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure)
- Microsoft says that in Nov 2017 it "became one of the first global cloud service providers to achieve full accreditation by MeitY", for public cloud and Government Virtual Private Cloud. In-scope platforms are listed only as "Azure, Dynamics 365, Office 365", with no per-service or per-region list (page updated 2 Jun 2026). — [Microsoft Learn, MeitY offering](https://learn.microsoft.com/compliance/regulatory/offering-meity-india)
- A secondary vendor-comparison page says Azure added Hyderabad as an India region in Aug 2026 (via search summary, not fetched directly; Hyderabad does not appear in the Azure OpenAI tables). — [TechVendorIndex](https://techvendorindex.com/services/apac-cloud-sovereignty/)

### Inferences
- With strict "process in India" rules, Azure's best pay-per-token chat model is gpt-4o or gpt-4.1-mini (Standard). GPT-5/5.1 in India needs a PTU reservation, which is a fixed monthly commitment, not pay-per-token.
- Azure OpenAI voice (gpt-realtime, gpt-4o-transcribe, TTS) in India is Global only, so it fails a strict in-India processing rule. Whisper (Standard, South India) is the only in-India Azure OpenAI speech model.
- "Azure is MeitY-empanelled" is true at the CSP level. Whether Azure OpenAI is on the STQC-audited service list is not confirmed.

### Gaps
- No primary MeitY document found that lists Azure OpenAI / Foundry as an empanelled service. The MeitY GI Cloud catalogue at https://meity.gov.in/content/gi-cloud-meghraj needs checking.
- Azure AI Speech (the non-OpenAI service, with Hindi neural TTS and STT) region support in Central/South India was not checked in this pass.
- No Azure price for South India Regional Provisioned PTUs (minimum PTU count, monthly cost) was gathered.

## 2. AWS Bedrock in Mumbai (ap-south-1) and Hyderabad (ap-south-2): in-region vs cross-region

### Takeaway
Mumbai has a large set of **open-weight models in-region** on-demand: gpt-oss-120b/20b, Qwen3 235B/Coder 480B/VL, DeepSeek V3.1/V3.2, Mistral Large 3, Magistral, Voxtral (speech), GLM 4.7/5, Kimi K2.5, MiniMax M2.x, Gemma 3, Llama 3, Nemotron, Cohere Embed, Titan embeddings. The page also marks **Claude Opus 5 and Claude Sonnet 5 as "In-Region (bedrock-mantle)" in Mumbai**. All newer Claude models (Opus/Sonnet/Haiku 5.5, 4.x), all OpenAI GPT-5.6/GPT-6 models on Bedrock, Amazon Nova, and Grok are reachable from India only through Geo (APAC) or Global cross-region profiles, which can route outside India. Hyderabad has almost nothing in-region except Titan Text Embeddings V2. AWS Mumbai and Hyderabad are both MeitY-empanelled regions, but Bedrock's place on the audited service list was not confirmed.

### Cited Findings
- Per-model Mumbai (BOM) / Hyderabad (HYD) support, parsed from the live table captions and rows (fetched 18 Dec 2026) — [AWS Bedrock User Guide, Regional availability](https://docs.aws.amazon.com/bedrock/latest/userguide/models-region-compatibility.html):
  - **In-Region in Mumbai (bedrock-runtime and/or bedrock-mantle):** gpt-oss-120b, gpt-oss-20b, GPT OSS Safeguard 120B/20B; Qwen3 235B A22B 2507, Qwen3 Coder 480B, Qwen3 VL 235B, Qwen3 Next 80B, Qwen3 32B, Qwen3-Coder-30B; DeepSeek V3.2, DeepSeek-V3.1; Mistral Large 3, Mistral Large, Magistral Small, Ministral 14B/8B/3B, Mixtral 8x7B, Mistral 7B, **Voxtral Small 24B and Voxtral Mini 3B (speech-in models)**; GLM 5, GLM 4.7, GLM 4.7 Flash; Kimi K2.5; MiniMax M2/M2.1/M2.5; Gemma 3 27B/12B/4B; Llama 3 70B/8B Instruct; NVIDIA Nemotron Nano 3 30B / 9B v2 / 12B v2 VL; Cohere Embed English and Embed Multilingual; Titan Text Embeddings V2, Titan Multimodal Embeddings G1.
  - **Claude Opus 5, Claude Sonnet 5:** BOM "In-Region (bedrock-mantle)" + Geo + Global; HYD Geo + Global only.
  - **Cross-region only (leaves India):** Claude Opus 5.5, Sonnet 5.5, Fable 5.x, Mythos 5.x, Opus 4.6–4.8, Sonnet 4.6 (Global); Claude Haiku 5.5 and Haiku 4.5 (Geo + Global); GPT-6 / GPT-6.1 / GPT-5.6 Sol (Global); GPT-5.6 Terra/Luna (Geo + Global); Nova Pro / Lite / Micro (Geo only); Nova 2 Lite, Amazon Ergo-1.0 (Global); Kimi K3 / K3.1 Pro (Geo + Global); Grok 4.6/4.7, GLM 5.3/5.4, Cohere Embed v4, TwelveLabs Pegasus (Global).
  - **Hyderabad In-Region:** only Titan Text Embeddings V2.
- AWS says MeitY empanelled its Asia Pacific (Hyderabad) Region for government workloads (title only; the body could not be fetched, so no date or service count). — [AWS Public Sector Blog](https://aws.amazon.com/blogs/publicsector/accelerating-indias-digital-future-meity-empanels-aws-asia-pacific-hyderabad-region-government-workloads)
- AWS also has a MeitY compliance page and an earlier post on "full empanelment" (found in search, not fetched). — [AWS MeitY compliance](https://aws.amazon.com/compliance/MeitY/); [AWS blog, full empanelment](https://aws.amazon.com/blogs/publicsector/aws-achieves-full-empanelment-for-the-delivery-of-cloud-services-by-indias-ministry-of-electronics-and-information-technology)
- Sarvam's self-hosted docs describe deploying Saaras v3 (STT), Bulbul v3 (TTS) and Sarvam Vision as AWS Marketplace model packages on SageMaker endpoints in the customer's own account and VPC, where "audio and documents never leave the customer's VPC" (via search summary, not fetched directly). — [Sarvam docs, Self-hosted introduction](https://docs.sarvam.ai/api/self-hosted/introduction.md)

### Inferences
- If the Mumbai "In-Region (bedrock-mantle)" mark for Claude Opus 5 / Sonnet 5 holds, it is the only "frontier closed model, processed in India, pay-per-token" option found across all three hyperscalers. It needs confirming with AWS (account-level access, pricing, and what the bedrock-mantle endpoint is).
- Strong open-weight models (gpt-oss-120b, Qwen3 235B, DeepSeek V3.2, Mistral Large 3, GLM 5) are in-region pay-per-token in Mumbai. That is enough for grounded RAG chat over course material.
- APAC "Geo" profiles route among APAC regions, not just India, so they do not meet a strict in-India processing rule.

### Gaps
- AWS's MeitY-audited service list was not retrieved, so it is unconfirmed whether Amazon Bedrock and SageMaker are in scope.
- Per-token Mumbai prices for the in-region models were not gathered.
- What exactly "bedrock-mantle" is, and whether Claude Opus 5 in-region needs allow-listing, was not verified.
- Amazon Transcribe / Polly Hindi support in ap-south-1 was not checked in this pass.

## 3. Google Vertex AI in Mumbai / Delhi

### Takeaway
Google commits to ML processing in India (asia-south1, Mumbai) only for Gemini 3.5 Flash, Gemini 3.5 Flash-Lite, Gemini 2.5 Flash and text-embedding-005. Even those need **Single Zone Provisioned Throughput**, because "regional online ML processing outside the US and EU" requires it. Delhi (asia-south2) is not listed for any generative model. Google's MeitY empanelment covers Mumbai and Delhi, but the in-scope service list does not include Vertex AI.

### Cited Findings
- Data-residency page: models marked "Yes" for "India (asia-south1)" are Gemini 3.5 Flash-Lite, Gemini 3.5 Flash, Gemini 2.5 Flash (128k), and Embeddings for Text 005 (legacy, retiring 1 Apr 2027). "Checkmarks … indicate the geographic boundary where ML processing occurs." "For Gemini generative models, regional online ML processing outside the US and EU requires Single Zone Provisioned Throughput." asia-south2 is not listed. — [Google Cloud, Vertex AI data residency](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/learn/data-residency)
- Locations page (last updated 17 Dec 2026): Delhi/asia-south2 appears 0 times. The page says endpoints alone don't guarantee in-region ML processing, and the global endpoint "doesn't support data residency requirements." My parse of the Mumbai column found no checkmarks in the downloaded HTML, so availability there may be rendered client-side. — [Google Cloud, Vertex AI locations](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/learn/locations)
- Google's MeitY page: in-scope services are those "offered from the Mumbai Region Data Center (asia-south1) and Delhi Region Data Center (asia-south2)". The list covers Compute Engine, GKE, BigQuery, Cloud SQL, Cloud Storage, VPC, KMS, Pub/Sub and others. Vertex AI and other AI/ML services are not named. — [Google Cloud, MeitY compliance](https://cloud.google.com/security/compliance/meity-india?no_redirect=true)

### Inferences
- Gemini in India is possible but only on reserved Provisioned Throughput, which is not a cheap MVP option.
- No evidence was found that Gemini Live API (native audio) or Chirp/Gemini TTS has an India ML-processing commitment. Treat them as leaving India.

### Gaps
- Single Zone Provisioned Throughput pricing and minimum purchase in asia-south1 were not gathered.
- Chirp 3 STT / Cloud Text-to-Speech regional processing in asia-south1 was not verified.

## 4. Indian clouds: Yotta, E2E, Jio, CtrlS, NxtGen, Sify; IndiaAI compute; empanelment

### Takeaway
Indian GPU clouds sell GPUs, and some offer hosted open-model APIs: Yotta Shakti Cloud's serverless OpenAI-compatible inference, E2E's TIR and its 2026 "Blaze" pay-per-token inference, and Sarvam Inference (India-hosted, launched Jul 2026). They do not host closed frontier models such as GPT, Claude or Gemini. IndiaAI subsidised GPUs (headline about ₹65/GPU-hr in secondary sources) target startups, academia and government. They suit fine-tuning or self-hosting open models, not a pay-per-token API. Yotta (Yntraa) and E2E state MeitY empanelment. No primary data was gathered for Jio, CtrlS, NxtGen or Sify.

### Cited Findings
- Shakti Cloud markets serverless GPU inference for LLM, vision and speech models that is "auto scaling, cost-optimized, and OpenAI-compatible". — [Yotta Shakti Cloud, AI Inferencing](https://shakticloud.ai/ai-inf.html)
- Yotta says it offers inference on open models such as Llama and Mistral plus NVIDIA NIM (Oct 2024 press release). — [PR Newswire](https://www.prnewswire.com/in/news-releases/yotta-to-create-end-to-end-custom-ai-applications-using-platform-services-and-nvidia-nim-302284544.html)
- Yotta's MeitY empanelment is described for its Yntraa cloud (VCC and GCC), not explicitly for Shakti AI endpoints (via search summary). — [CXOToday, Yotta–BHASHINI](https://cxotoday.com/media-coverage/yotta-and-bhashini-collaborate-to-enable-sovereign-ai-cloud-showcasing-indias-readiness-for-population-scale-ai/)
- Feb 2026: Yotta deployed BHASHINI's "end-to-end sovereign AI cloud" on Yotta's Government Community Cloud and H100-based Shakti Cloud, with real-time translation and voice in 11+ Indian languages. — [News On AIR, 9 Feb 2026](https://www.newsonair.gov.in/yotta-data-services-deploys-bhashinis-end-to-end-sovereign-ai-cloud-on-government-platforms)
- E2E Networks has a MeitY empanelment page. — [E2E Networks, MeitY](https://www.e2enetworks.com/meity)
- E2E launched "Blaze", pay-per-token inference for open-weight models. The same article says a 1,024-GPU NVIDIA Blackwell cluster has been live since May 2026 (2026 article, via search summary). — [CXOToday, E2E Blaze](https://cxotoday.com/media-coverage/e2e-networks-launches-blaze-bringing-pay-per-token-ai-inference-to-indias-sovereign-ai-factory/)
- E2E won a ₹177 crore IndiaAI Mission order (Sep 2025) to supply H100/H200 to Gnani.ai. — [Business Standard](https://www.business-standard.com/markets/capital-market-news/e2e-networks-jumps-after-receiving-order-worth-rs-177-cr-from-meity-125090300234_1.html)
- MeitY assigned IndiaAI workloads to Yotta, NxtGen and E2E (report). — [Inc42](https://inc42.com/?p=511311)
- IndiaAI subsidised GPU rates (secondary sources, conflicting): about ₹65/GPU-hr headline; ₹92/hr for H100 in one source; a ₹100/hr tier in another; unsubsidised empanelled rates about ₹115–150/hr; up to 40% subsidy. Access is for Indian startups, academics and government agencies, and large or subsidised requests go to a committee. Capacity was reported at 45,000+ GPUs by Jun 2026. — [HF blog, H100 price in India](https://huggingface.co/blog/daya-shankar/nvidia-h100-price-india); [Neysa blog](https://neysa.ai/blog/indiaai-mission-gpu-access-enterprises/); [productgrowth.in](https://productgrowth.in/insights/ai-ml/indiaai-compute-portal-startup-gpu-access/)
- Official IndiaAI article on compute availability and end-user policy. — [IndiaAI](https://www.indiaai.gov.in/article/union-minister-of-electronics-it-railways-and-i-b-announces-the-availability-of-18-000-affordable-ai-compute-units)
- Secondary reports say MeitY had about 30 empanelled CSPs by Sep 2026, including AWS, Microsoft, Google, Oracle and Yotta. The official list was not reached. — [Organiser, Nov 2026](https://organiser.org/2026/11/07/423329/bharat/digital-sovereignty-how-india-is-building-its-own-cloud-ecosystem-to-keep-critical-data-within-national-borders/)
- Sarvam Inference (launched 30 Jul 2026 at Epoch) serves Sarvam 105B, GLM 5.2 and Gemma 4 on India-located infrastructure. Sarvam prices its 105B model at $0.80 per 1M blended tokens (Sarvam's own claim). — [Inc42, 30 Jul 2026](https://inc42.com/?p=566421)

### Inferences
- For a "frontier model in India" claim, the Indian clouds can offer only open-weight models (GLM, Qwen, DeepSeek, gpt-oss, Llama, Sarvam 105B). None host GPT, Claude or Gemini.
- IndiaAI subsidy is aimed at startups, academia and government. A private LMS vendor may need the buyer department to sponsor the request. Not verified.

### Gaps
- No official IndiaAI rate card was fetched. The ₹65/hr figure is unverified against a primary table.
- No primary data on Jio, CtrlS, NxtGen or Sify GPU offerings or hosted model APIs.
- No official MeitY empanelled-CSP list was fetched. Check https://meity.gov.in/content/gi-cloud-meghraj.

## 5. Sarvam: batch timestamps, and on-prem / India-hosted deployment for government

### Takeaway
Yes. The Sarvam Batch STT API (Saaras v4) returns **word-level timestamps** (`timestamp_granularity="word"`) or **segment-level** timestamps, plus diarization with speaker IDs, for files up to 2 hours. Self-hosting is documented for Saaras v3 and Bulbul v3 on AWS SageMaker in the customer's VPC. Sarvam also claims VPC, on-prem and air-gapped options (Chanakya) and India-hosted inference. The Maharashtra Indus deal (₹11.26 crore, about 2,500 officials, approved around Aug 2026) runs on "infrastructure located entirely within India". The exact hosting setup is not published.

### Cited Findings
- Batch API: "Word-level timestamps with `saaras:v4` via `timestamp_granularity="word"`" and "Segment-level timestamps via `timestamp_granularity="segment"`" (one entry per chunk, split at pauses), with "start and end time for each entry, on the full file's timeline". The legacy `with_timestamps=true` returns segment-level and "will be deprecated soon". Diarization gives each segment a `speaker_id`, for up to 20 speakers. Files are capped at 2 hours, with up to 20 files per job. Saaras v4 is the default. — [Sarvam docs, Batch STT API](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/batch-api)
- Conflict: an older Sarvam page, reported by a search summary, said batch gives chunk-level timestamps only. The current batch page, fetched directly on 18 Dec 2026, supports word-level on v4. Trust the current page, and test it. — [Sarvam docs, Batch STT API](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/batch-api)
- The batch page says nothing about data residency or where Sarvam's managed API is hosted. — [Sarvam docs, Batch STT API](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/batch-api)
- Self-hosting covers Saaras v3, Bulbul v3 and Sarvam Vision via AWS Marketplace and SageMaker in the customer VPC. The Saaras v3 real-time path takes up to 30 s of audio, with streaming for longer audio (via search summary). — [Sarvam docs, Self-hosted](https://docs.sarvam.ai/api/self-hosted/introduction.md)
- Sarvam's Epoch summary says the "entire stack [is] deployable inside the enterprise's own VPC where compliance demands it". — [Sarvam Epoch summary](https://www.sarvam.ai/epoch/summary)
- Chanakya platform for on-prem, air-gapped deployments for sensitive enterprise and government data. — [Digit](https://www.digit.in/news/general/indias-sarvam-ai-launches-chanakya-to-power-secure-air-gapped-ai-systems-all-you-need-to-know.html/amp/)
- Maharashtra: Indus, "Sarvam's Sovereign AI workspace", runs on "secure, audited infrastructure located entirely within India"; "Government data stays in the country, on systems the state can inspect." The page has no date and does not name the hosting model. — [Sarvam, Maharashtra partnership](https://www.sarvam.ai/partnerships/maharashtra-government)
- The Maharashtra approval was ₹11.26 crore over two years for about 2,500 officials, reported around Aug 2026. — [YourStory](https://yourstory.com/ai-story/maharashtra-approves-rs-11-26-crore-sarvam-ai-rollout)
- Yotta hosts Sarvam's open model work (partnership). — [CXOToday](https://cxotoday.com/media-coverage/yotta-data-services-partners-with-sarvam-ai-to-power-indias-first-open-ai-model/)

### Inferences
- The class-recording transcription need (Hindi/English, timestamps, speakers) is met by Saaras v4 batch.
- For strict in-India hosting, self-hosted Saaras v3 on SageMaker ap-south-1 is documented. Saaras v4 (word timestamps, diarization) is documented only on the managed API, whose hosting region is not stated. So the in-VPC option currently means v3 without confirmed batch, word-timestamp or diarization features.

### Gaps
- Where Sarvam's managed API (api.sarvam.ai) processes data was not found in docs. Ask Sarvam for a written data-residency statement.
- Not confirmed whether Saaras v4 or Bulbul v4 are available self-hosted.
- No Maharashtra Government Resolution was found that states the hosting arrangement (Sarvam-run, State Data Centre, or empanelled CSP).

## 6. Bhashini production access for a private vendor building for a government department

### Takeaway
Bhashini offers free developer and PoC API access after DIBD review. Production and commercial use needs a separate written approval or access agreement. No official production price list was found. The practical route for a government project is for the buyer department to request access, or to name Bhashini in the project, rather than the vendor relying on a free developer key.

### Cited Findings
- Bhashini Terms of Use: API access "may require registration or an access agreement, subject to approval by the Platform Operator". Eligibility covers startups and private organisations registered in India. Unauthorised commercial use, redistribution or derivative exploitation without prior written approval is prohibited (via search summary of the terms page). — [Bhashini Terms of Use](https://bhashini.gov.in/gyankosh?tab=terms-of-use&fromFooter=true)
- The API documentation reportedly says use is "for the purposes of PoC only", and production or paid use should contact Bhashini for paid plans (via search summary; not fetched directly). — [productgrowth.in, Bhashini API guide](https://productgrowth.in/insights/ai-ml/bhashini-api-integration-guide-indian-languages/)
- bhashini.ai and bhashiniservices.com list prices, but they appear to be third-party commercial sites, not the government platform. — [bhashini.ai pricing](https://www.bhashini.ai/pricing)
- Bhashini's own stack runs on Yotta's Government Community Cloud and Shakti Cloud (Feb 2026), so its inference stays in India. — [News On AIR](https://www.newsonair.gov.in/yotta-data-services-deploys-bhashinis-end-to-end-sovereign-ai-cloud-on-government-platforms)

### Inferences
- Bhashini is in-India and government-blessed, but access terms for a vendor's production use are unclear. Plan for it as an optional or secondary ASR/TTS/translation provider unless the department gets written access.

### Gaps
- No official production SLA, rate limits or pricing for Bhashini.
- No documented case of a private LMS vendor getting production Bhashini access for a department.

## 7. Conclusion: which "frontier model in India" options are real, and the cheapest compliant path

### Takeaway
Real today (Dec 2026), with processing in India:
1. **AWS Bedrock Mumbai, in-region open-weight models**, pay-per-token: gpt-oss-120b, Qwen3 235B, DeepSeek V3.2, Mistral Large 3, GLM 5, Kimi K2.5, plus Voxtral for speech input.
2. **AWS Bedrock Mumbai, Claude Opus 5 / Sonnet 5 "In-Region (bedrock-mantle)"**: the only closed frontier models found in India. Confirm with AWS.
3. **Azure OpenAI South India**: gpt-4o / gpt-4.1-mini / whisper on Standard; GPT-5 / 5.1 / 5.4-mini only on Regional Provisioned (reserved).
4. **Vertex AI Mumbai**: Gemini 3.5 Flash / Flash-Lite / 2.5 Flash, but only on Single Zone Provisioned Throughput.
5. **Indian clouds and Sarvam**: open models (Sarvam 105B, GLM, Gemma) on India infrastructure, plus Sarvam speech.

Newest frontier models (GPT-5.5/6.x, Claude 5.5, Gemini Live, gpt-realtime) are Global-only from India.

### Cited Findings
- Azure in-India deployment types and South India model lists. — [Microsoft Learn, region availability](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability); [Deployment types](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/deployment-types)
- Bedrock Mumbai in-region list and Claude Opus 5 / Sonnet 5 bedrock-mantle in-region. — [AWS Bedrock regional availability](https://docs.aws.amazon.com/bedrock/latest/userguide/models-region-compatibility.html)
- Gemini in India needs Single Zone Provisioned Throughput. — [Vertex AI data residency](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/learn/data-residency)
- Sarvam word- and segment-level batch timestamps and diarization. — [Sarvam Batch API](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/batch-api)
- Sarvam 105B at $0.80 per 1M blended tokens on India infrastructure (vendor claim). — [Inc42](https://inc42.com/?p=566421)

### Inferences
- **Cheapest compliant production path for the MVP (inference, to be validated):**
  - Host the app, vector store and object storage on **AWS ap-south-1** (MeitY-empanelled region).
  - Use **Bedrock in-region open-weight models** pay-per-token for grounded chat and audio-overview scripts, for example gpt-oss-120b or Qwen3 235B for quality and a smaller Qwen/Mistral model for cheap tasks. Use Cohere Embed Multilingual or Titan V2 for embeddings. Nothing here needs reserved capacity.
  - For class-recording transcription with timestamps, use **Sarvam Saaras v4 batch** if Sarvam confirms India processing in writing. Otherwise use self-hosted Saaras v3 on SageMaker Mumbai (less capable), or Azure whisper Standard in South India.
  - For Hindi TTS (voice out, audio overviews), use **Sarvam Bulbul**: self-hosted v3 in the VPC, or the managed API if confirmed India-hosted.
  - Real-time voice: build STT, then LLM, then TTS as a cascade inside India. Native realtime models (gpt-realtime, Gemini Live) are Global-only.
  - Keep a "frontier upgrade" switch: Claude Opus/Sonnet 5 in-region on Bedrock Mumbai if confirmed, or Azure GPT-5.x Regional Provisioned if the buyer will pay for reserved capacity.
- Tell the buyer plainly that "MeitY-empanelled" applies per CSP and per audited service. The AI services themselves (Bedrock, Azure OpenAI, Vertex AI) were not confirmed on the audited lists. Google's list excludes Vertex AI outright.

### Gaps
- Confirmation that Bedrock, SageMaker or Azure OpenAI are on the MeitY-audited service catalogue. Check https://meity.gov.in/content/gi-cloud-meghraj and the [Cloud Services Bouquet (Mar 2026)](https://egovstandards.gov.in/sites/default/files/2026-03/Cloud%20Services%20Bouquet.pdf), which was not read.
- Per-token Mumbai pricing for the in-region Bedrock models, and Azure PTU and Vertex provisioned-throughput costs, so the paths can be compared in rupees.
- A written statement from Sarvam on where its managed API processes data.
- Whether the specific government buyer accepts "AWS/Azure India region + MeitY-empanelled CSP" or requires a State Data Centre or GCC deployment. That would push toward self-hosting open models on Yotta, E2E or NIC infrastructure.
