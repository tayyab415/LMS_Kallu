# Typed-Hindi search test

Internal. Names models and data sources. Nothing here goes into pitch material as written.

## What this measures

A learner types a Hindi question in English letters. The documents are in Devanagari. Does search still find the right passage?

A December 2026 paper, "Faithful but Wrong" (https://arxiv.org/abs/2612.23682), shows that open retrievers lose much of their accuracy on such questions. Its best retriever, BGE-M3, falls from nDCG@10 0.665 on native script to 0.427 on typed, mixed questions (pooled over Hindi, Tamil and Telugu, 421 questions).

The paper says it releases its test set. We found no link in the paper, on the author's GitHub or on Hugging Face (checked 21 Dec 2026). So this is a rebuild from the same public sources. **It is not the paper's test, and no number here is a result on the paper's benchmark.**

## Result on the 635 sealed questions

Scored once, on 21 Dec 2026, after everything was frozen on the other 417 questions. Scores are nDCG@10; the second number is how often the right passage is in the top three.

| Search | Devanagari | Typed Hindi | Typed, mixed with English |
|---|---|---|---|
| **App's encoder + Orbit layer** | **0.723 / 78%** | **0.688 / 73%** | **0.634 / 67%** |
| App's encoder alone (EmbeddingGemma 2, 4-bit) | 0.635 / 69% | 0.502 / 52% | 0.616 / 66% |
| BGE-M3 | 0.640 / 69% | 0.115 / 12% | 0.444 / 48% |
| multilingual-e5-large | 0.660 / 72% | 0.071 / 8% | 0.482 / 52% |
| multilingual-e5-large-instruct | 0.540 / 57% | 0.164 / 17% | 0.412 / 44% |
| Qwen3-Embedding-0.6B | 0.421 / 44% | 0.177 / 18% | 0.357 / 39% |
| multilingual-e5-base | 0.618 / 66% | 0.013 / 1% | 0.239 / 23% |
| Keyword search (BM25) | 0.577 / 61% | 0.001 / 0% | 0.000 / 0% |

Paired differences, ours minus the other, 95% interval from 10,000 bootstrap draws:

| Against | Devanagari | Typed Hindi | Typed, mixed |
|---|---|---|---|
| BGE-M3 | +0.083 [+0.061, +0.105] | +0.573 [+0.541, +0.603] | +0.190 [+0.161, +0.221] |
| multilingual-e5-large | +0.064 [+0.042, +0.085] | +0.617 [+0.586, +0.647] | +0.152 [+0.122, +0.182] |
| App's encoder alone | +0.088 [+0.071, +0.106] | +0.186 [+0.160, +0.213] | +0.018 [−0.001, +0.037] |

Every interval against a published model excludes zero, on all three kinds of question.

The full table for every method is in `results/test.json`. The tuning-split table is `results/dev.json`.

## What the result does not show

- **The layer is the gain, not the app's encoder.** The same layer on multilingual-e5-large scores 0.748 on Devanagari, above ours (difference −0.025 [−0.042, −0.008]). On typed Hindi the two tie (+0.015 [−0.005, +0.034]). Ours is ahead only on mixed questions (+0.079 [+0.056, +0.102]).
- **On mixed questions the layer adds little.** +0.018 over the app's encoder alone, and the interval touches zero. The lead over published models there comes from the encoder.
- **The published models collapse harder here than in the paper** on typed Hindi (BGE-M3 0.115 against the paper's 0.427). The paper's questions are 38–44% English words. Ours in that column have no English swapped in. The mixed column is the like-for-like one: BGE-M3 scores 0.444 there, close to the paper's 0.427.
- **The comparison models are 2024 and 2025 releases.** We did not test larger or paid encoders.
- **One language, one question source.** Hindi only. The questions are factual questions about Wikipedia passages, not learner questions about course material.
- **The app's search does not call this layer yet.** A check on 123 known lecture questions showed no clear gain (72 found before, 65 to 74 after, depending on the setting). The layer is built for Devanagari documents, and the app's material today is lecture captions.

## The three kinds of typed question

Each of the 1,052 questions has one Devanagari form and three typed forms.

1. **Typed Hindi** (`human`, the headline set). Each word is re-spelled from spellings people produced. 92.2% of word occurrences come from Dakshina's 10,000 Hindi sentences typed by native speakers, 4.4% from Dakshina's word list, 1.4% from Aksharantar and 2.0% from the lookalike set below. A spelling is drawn in proportion to how often people typed it. Example: "nepal ne ek achcha dost kho diya hai".
2. **Typed, mixed with English** (`mixed`). Written by a language model (Claude Sonnet, 21 Dec 2026) from the Devanagari question under a fixed brief, without seeing a passage or an answer. 42% of its words are English dictionary words, inside the paper's 38–44%. **No native speaker has checked it.** The paper's own set was checked by one speaker per language.
3. **Lookalike spellings** (`roman`). The public release `ai4bharat/IndicQA-romanized`. It spells Hindi words as English words that sound alike: "key" for की, "kiss" for किस, "they" for थे. Nobody types this way. It was our first set and the method was tuned on it, so its scores stay in the results file, but it is not a headline.

## The method

`learning/hinglish.py`, pure Python, no model, no paid service.

- **Sound keys.** A word in either script reduces to the same consonant key. "rashtrapati" and राष्ट्रपति share one. A keyword index over keys and adjacent key pairs (BM25, k1 0.9, b 0.4) matches typed words against Devanagari text.
- **Rewrite.** Each typed word becomes the Devanagari word the documents use: same consonant key, closest spelling, frequent words preferred. A common English word stays as typed unless a document word sounds exactly like it. The English list is `learning/english.txt` (9,757 words from wordfreq, CC BY-SA 4.0).
- **Blend.** Score = the better of the encoder's similarity for the typed and the rewritten question, plus 0.1 × the key score divided by its maximum.

Settings are in `config.json`. They were chosen on the 417 tuning questions and the lookalike set. The typed-Hindi set was scored with those settings unchanged. The one change made after seeing the mixed set on the tuning split was leaving English words alone in the rewrite. It moved the tuning score on mixed questions from 0.612 to 0.634 and left the other two sets within 0.002.

## The test set

- **Questions:** 1,052 answerable Hindi questions from IndicQA (`ai4bharat/IndicQA`, CC BY 4.0).
- **Passages:** IndicQA contexts cut into 900 characters with 150 overlap (953 chunks; the paper reports 1,007), plus 50,000 sampled MIRACL Hindi passages (`miracl/miracl-corpus`, Apache 2.0). 50,953 in all. Seed 20261221.
- **Split:** by source article, so tuning and sealed questions share no passage. 417 tuning, 635 sealed.
- **Right answer:** any chunk that contains the answer span.
- **Spelling sources:** Dakshina (https://github.com/google-research-datasets/dakshina, CC BY-SA 4.0), Aksharantar (`ai4bharat/Aksharantar`, CC BY and CC0).
- **Encoders:** `BAAI/bge-m3`, `intfloat/multilingual-e5-large`, `-base`, `-large-instruct`, `Qwen/Qwen3-Embedding-0.6B`, each with its documented query prefix, half precision, 512 tokens. The app's encoder is `onnx-community/embeddinggemma-2-ONNX` at revision `daa72c5`. Passage vectors were computed on Kaggle GPUs. `embed.py` here builds the first three and the app's encoder; the `-large-instruct` and Qwen rows came from the Kaggle notebook, which was deleted after the run, so those two rows cannot be rebuilt from this folder. The app encoder's Kaggle vectors match this Mac's (cosine 0.9998 or higher on 23,000 passages).

The data stays in `.local/hinglish/` and is not committed.

## Run it

```
python3 -m evals.hinglish.build      # passages, questions, split
python3 -m evals.hinglish.typed      # typed-Hindi spellings
python3 -m evals.hinglish.mixed      # needs .local/hinglish/mixed.jsonl
python3 -m evals.hinglish.rewrite    # the product's rewrite of each typed question
python3 -m evals.hinglish.embed gemma corpus          # and: gemma queries FIELD
python3 -m evals.hinglish.run dev
python3 -m evals.hinglish.run test --confirm
```

`run` scores every encoder that has vectors in `.local/hinglish/vec/`. The sealed split has now been opened once. A further change to the method needs fresh questions before another claim.

## What would make this a stronger claim

1. The paper's own question file. Then the comparison is on its benchmark, not a rebuild.
2. A Hindi speaker checking a sample of the mixed questions.
3. Hindi documents in the app, with the layer wired into its search and shown working.
