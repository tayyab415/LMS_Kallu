# Reranking a question and passage together

Internal development check. The [decision record](screen.json) says stop. The local reranker tied the archive on 25 of 48 requests and added a median 376 ms per search. It therefore stays outside Orbit. We did not score it on the other eight recordings.

[Protocol](PROTOCOL.md) · [Inputs and folds](dev.json) · [Search](pairs.py) · [Assessment](assess.py) · [Tests](../../tests/test_relevance.py)

Four familiar lectures, two per instructor, supplied 120 requests. Each question with a target appeared twice, before and after the topic. The other 24 asked about absent material. Where a method fits a new threshold, the other three recordings provide the examples for fitting. A hit requires a returned passage that contains the full cue. A lower count in each of the two negative columns is better.

| Method | First /48 | In first three /48 | Early /48 | Absent /24 | Combined |
|---|---:|---:|---:|---:|---:|
| Archive | 20 | 25 | 32 | 13 | .458 |
| Embeddings with a minimum number of retained hits in training | 18 | 23 | 28 | 12 | .469 |
| Pair scorer, same constraint | 17 | 25 | 29 | 14 | .464 |
| Pair scores assigned in reverse | 0 | 6 | 29 | 14 | .266 |
| Embeddings, show every result | 21 | 29 | 48 | 24 | .302 |
| Pair scorer, show every result | 22 | 31 | 48 | 24 | .323 |
| Earlier strict filter, fitted on these same examples | 13 | 16 | 7 | 5 | .578 |

The combined score gives half its weight to a hit after a topic and a quarter each to silence before a topic and on absent items. That is why we also require useful hits. Pair scoring helped on the two Purohit videos (6 to 10) and hurt on the two 3Blue1Brown videos (19 to 15). By language, English changed from 7 to 9, Hindi from 8 to 5 and Hinglish from 10 to 11, each out of 16. The paired 95% interval for the combined change was −.099 to +.094. Four recordings give very poor precision.

The [pinned model](https://huggingface.co/Horizon-Labs/multilingual-reranker-small/tree/71cee4be46041e0d204350b57189e5903fe735e1) ran locally on 695 text pairs. Zero needed truncation. Warm total latency on this Mac was 449 ms median and 721 ms at the 95th percentile. Initialisation with local file checks and the first query took 3.29 seconds. The two files total 302,771,133 bytes. No learner records, web APIs or custom downloaded code were used for scoring.

## Recheck

`python3 -m evals.relevance.run verify` reconstructs decisions from all recorded scores and checks the previous controls, folds and hashes without weights or downloads. The live measurements used the original private caption cache and the following optional download. The application does not need it.

```sh
hf download Horizon-Labs/multilingual-reranker-small tokenizer.json onnx/model_quantized.onnx \
  --revision 71cee4be46041e0d204350b57189e5903fe735e1 --local-dir .local/relevance/model
```

The three match methods share the exact scope and nearest passages. The reverse control changes ordering while leaving the space of candidates and abstention alone. The old strict filter used these recordings to set its threshold, so its row is descriptive. No inference about generalisation, a particular instructor or student learning follows.
