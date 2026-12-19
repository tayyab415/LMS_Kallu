# Orbit walkthrough for Tayyab

Internal only. All screens show sample progress. The voice is synthetic.

1. The client asked for an AI-based learning system. What should a learner actually see? [Source](../../PROGRESS.md)

2. Meet Asha, our example learner. She has three courses on the go. [Source](../../learning/learner.py)

3. She can pick up her Moon lesson exactly where she left it, thirteen seconds in. [Source](../../learning/learner.py)

4. With only half a minute to spare, she can choose a shorter path. [Source](../../learning/learner.py)

5. She can also answer a few questions to skip familiar lessons, or go straight to the video. [Source](../../web/app.js)

6. When she pauses, she can try a question or ask for a closer look. [Source](../../web/player.js)

7. The practice menu offers only completed topics. Later sections stay out of the question. [Source](../../learning/tutor.py)

8. For example, if the Moon looks like a thin crescent, what happened to the rest? [Source](../../content/study.json)

9. Asha thinks only the crescent exists. She can replay the video with her question still open. [Source](../../tests/ui.cjs)

10. A short replay shows what she missed. The Sun still lights half the Moon. [Source](../../content/study.json)

11. From Earth, we see only part of that bright half. [Source](../../content/catalog.json)

12. She gets a different question, so copying the answer she just saw won't clear the mistake. [Source](../../content/recheck.json)

13. Her profile keeps what she watched separate from what she answered correctly. [Source](../../web/views.js)

14. Dragging to the end earns no extra watch time. [Source](../../learning/learner.py)

15. Behind the scenes, we tested six lessons each from three teaching styles. [Source](../../evals/teachers/corpus.py)

16. One maths question gave three wrong choices, even though it quoted the lesson correctly. [Source](../../evals/evidence/second-review.json)

17. So new AI examples are for practice. Only checked questions can change her results. [Source](../../learning/server.py)

18. We also tested course suggestions against past enrolments. Did any of the top three match a later choice? [Source](../../evals/replay/PROTOCOL.md)

19. Using course history, the original version matched about four times in a hundred. [Source](../../evals/evidence/results/replay-final.json)

20. Giving more weight to familiar subjects brought that up to eleven. [Source](../../evals/evidence/results/replay-final.json)

21. A simple rule that also knew which courses were opening reached 25. [Source](../../evals/evidence/results/replay-final.json)

22. A separate research model reached 29. It needs data this small demo doesn't have. [Source](../../evals/evidence/results/challenger-final.json)

23. Those numbers measure choices. To test learning, ask someone to solve a new problem later, without help. [Source](../../evals/evidence/ranking-decision.md)

The Moon imagery comes from [NASA’s Scientific Visualization Studio](https://svs.gsfc.nasa.gov/5587/).
The registration comparison uses [Canvas Network, Instructure, Inc.](https://doi.org/10.7910/DVN/1XORAL) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
