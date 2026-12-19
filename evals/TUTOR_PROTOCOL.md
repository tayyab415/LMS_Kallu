# Pause assistance, internal protocol

18 December 2026. First version before development calls on the challenge set.

One request uses one complete section of one lesson. A partial section, a future section or no evidence should yield no item. A learner can still use the video. A deliberate rewind can affect topic selection. Correctness cannot depend on the rewind.

- Run independent cases for quiz and explanation. Use the model named in the brief with low reasoning, structured output, no stored conversation, one request per eligible case and no retries. Do not silently substitute local content on a model failure.
- Record every input digest, response, provider receipt, validation result and independent warning. Count failures or unavailability in the denominator. Check quoted text against the chosen narration or visual description. No pass for withholding a valid, supported item.
- Inspect meaning separately. A quiz should require applying an idea to a different situation, use simple language, have exactly one defensible answer and explain the decision. An explanation should add understanding, fit its diagram and keep to the pause boundary. A literal quote cannot prove those things.
- Use development warnings and manual failures to revise the generator or its checks. Rerun on the same cases. Freeze the implementation before unseen cases. Holdout results describe these examples only. No claims about learner outcomes.
- Stop on authentication errors, a wrong model, repeated transport failures or evidence of unintended input. Audit calls only, up to 120 development and 60 holdout requests including abstentions. Content preparation has its own separate budget. Local regression tests make no requests.

[Responses format](https://developers.openai.com/api/docs/guides/structured-outputs) · [Requested model](https://developers.openai.com/api/docs/models/gpt-6-luna)
