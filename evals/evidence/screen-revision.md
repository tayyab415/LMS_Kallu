# One revision of the optional practice check

The [first development pass](screen-v1/rows.jsonl) failed. Of eight positive controls, the four quizzes survived and all four explanations were withheld. One of eight faulty controls got through. It was the very question that prompted the investigation. Four of six new items got through. The run used 27 requests. The same model can repeat its error even when it never sees the first answer key.

For the second pass, screen out questions framed as exceptions and negative selections before requesting a solution. This is an editorial rule for English question wording. The retrieval code stays unchanged. Ask for a positive decision in a fully specified situation. Keep the factual tests on explanations. Give credit for making a calculation or a change of condition explicit when that helps a learner follow an example.

Repeat the same eight positive and eight negative controls, with six new requests for the same topics. The [original rule](screen-decision.md) still applies. Require zero bad controls accepted, at least five good controls accepted, and at least two of six fresh outputs usable on inspection. Also require a useful new question and a useful new explanation. This pass is a regression test after inspecting the failures. It provides no estimate of general accuracy. Limit this revision to one run with at most 28 model requests, no retries. Keep every generated extra outside the progress record. Use the prepared activity if the review is unavailable or inconclusive.

The archived [first checker](screen-v1/practice.py.txt) and [first runner](screen-v1/screen.py.txt) match the digests from the first run. Both runs can be recounted offline. The earlier frozen tutor results refer to the underlying generator alone.
