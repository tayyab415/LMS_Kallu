# Long recordings, second development loop

Internal, 18 December 2026, after the first caption and frame results on development and before opening the test requests. Keep the first [protocol](PROTOCOL.md) and decision unchanged. The first round selected caption vectors. The best development result was 69 visible hits out of 123. The best fixed blend with pictures got 67 and showed results for five of 18 missing requests. See the development results in this folder.

## Can words on the board rescue a garbled transcript?

English formula names sometimes survive on the slide when the Hindi captions lose the notation. The [SlideSpeech study](https://arxiv.org/abs/2309.05396) and [lecture retrieval work](https://ieeexplore.ieee.org/abstract/document/11387735) are precedents for testing slide text. This is a secondary test on the same recordings. No external inference, teacher identity, title, vocabulary list, manual correction, query rewrite or annotation during indexing.

1. Read a preview near each centre with [Apple Vision](https://developer.apple.com/documentation/vision/recognizing-text-in-images). Use the same fully contained slots as the frame study. Use English, preserve case, ordinary language correction off, discard lines with confidence below 0.5 or no letters or digits. Record the OS, implementation and hashes. Do not expose these rough readings to learners as evidence or corrections. Empty readings contribute no new signal.
2. Index the recognised words as a possible title over the unchanged caption. Also try the board text alone in a separate document embedding. For the first, compare the new representation alone and half and half with caption cosine. For the second, compare a quarter of the weight on the board and a maximum across the two channels. Include the latter two using frame embeddings instead of OCR. Keep raw cosine scales, unlike the earlier within-query standardisation. Do not give any method the query type or teacher.
3. Use the original threshold and method selection *procedure*, fit each new threshold on development only, then choose the best of these six alternatives. Require at least three additional accepted hits with at most two more false suggestions on **both** development and the untouched test and a warm median under 500 ms before recommending a change to the caption-only default. Report all results even if the alternative fails. If the best candidate requires images, keep a separate caption path for sources without pictures.
4. The automatic index is useful without lecture authoring. Exercise the reusable path independently from the evaluator. Keep the 18 short films and their own index unchanged.

## Does knowing where they paused help beyond just recency?

A pause at the annotated section end gives the scorer extra information. Compare caption search inside that scope with the latest three non-duplicate passages and with a query from a different video. Also evaluate a later pause, two minutes after the section ends, capped at the end of the recording. Reuse the threshold learned on all development recordings. Report same-scope negative behaviour by trying each missing request in every applicable recording at the halfway mark and at its end. Group counts by request. These are diagnostics, never a second tune or a separate claim about effectiveness. Keep the section-end result labelled as an artificial pause.

### Timing

Measure local queries with the models already installed. Record the first request including loading the index and text encoder, then a mix of at least 30 development requests, and report median and 95th percentile separately. Model installation, image reading and index construction happen once before the learner arrives. Report those costs separately.
