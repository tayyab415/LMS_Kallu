"""Script for the internal walkthrough. Rebuild with python3 -m explainers.learner-explainer.story."""
from pathlib import Path

# One sentence per cue. The same cue IDs drive the graphics, speech, captions and review.
CUES = [
    ("brief", "The client asked for an AI based learning system. What should a learner actually see?", "PROGRESS.md"),
    ("asha", "Meet Asha, our example learner. She has three courses on the go.", "learning/learner.py"),
    ("resume", "She can pick up her Moon lesson exactly where she left it, thirteen seconds in.", "learning/learner.py"),
    ("plan", "With only half a minute to spare, she can choose a shorter path.", "learning/learner.py"),
    ("check", "She can also answer a few questions to skip familiar lessons, or go straight to the video.", "web/app.js"),
    ("pause", "When she pauses, she can try a question or ask for a closer look.", "web/player.js"),
    ("boundary", "The practice menu offers only completed topics. Later sections stay out of the question.", "learning/tutor.py"),
    ("moon", "For example, if the Moon looks like a thin crescent, what happened to the rest?", "content/study.json"),
    ("mistake", "Asha thinks only the crescent exists. She can replay the video with her question still open.", "tests/ui.cjs"),
    ("light", "A short replay shows what she missed. The Sun still lights half the Moon.", "content/study.json"),
    ("view", "From Earth, we see only part of that bright half.", "content/catalog.json"),
    ("recheck", "She gets a different question, so copying the answer she just saw won't clear the mistake.", "content/recheck.json"),
    ("profile", "Her profile keeps what she watched separate from what she answered correctly.", "web/views.js"),
    ("skip", "Dragging to the end earns no extra watch time.", "learning/learner.py"),
    ("lab", "Behind the scenes, we tested six lessons each from three teaching styles.", "evals/teachers/corpus.py"),
    ("error", "One maths question gave three wrong choices, even though it quoted the lesson correctly.", "evals/evidence/second-review.json"),
    ("practice", "So new AI examples are for practice. Only checked questions can change her results.", "learning/server.py"),
    ("rank", "We also tested course suggestions against past enrolments. Did any of the top three match a later choice?", "evals/replay/PROTOCOL.md"),
    ("before", "Using course history, the original version matched about four times in a hundred.", "evals/evidence/results/replay-final.json"),
    ("after", "Giving more weight to familiar subjects brought that up to eleven.", "evals/evidence/results/replay-final.json"),
    ("control", "A simple rule that also knew which courses were opening reached twenty five.", "evals/evidence/results/replay-final.json"),
    ("research", "A separate research model reached twenty nine. It needs data this small demo doesn't have.", "evals/evidence/results/challenger-final.json"),
    ("learning", "Those numbers measure choices. To test learning, ask someone to solve a new problem later, without help.", "evals/evidence/ranking-decision.md"),
]
CAPTIONS = {"brief": "The client asked for an AI-based learning system. What should a learner actually see?",
            "control": CUES[20][1].replace("twenty five","25"),
            "research": CUES[21][1].replace("twenty nine","29")}
HERE = Path(__file__).resolve().parent
VOICE = HERE.parents[1]/".local/walk-voice"

if __name__ == "__main__":
    from scripts.narrate import speak
    script = ["# Orbit walkthrough for Tayyab", "", "Internal only. All screens show sample progress. The voice is synthetic.", ""]
    for i, (key, line, source) in enumerate(CUES, 1):
        script += [f"{i}. {CAPTIONS.get(key,line)} [Source](../../{source})", ""]
    script += ["The Moon imagery comes from [NASA’s Scientific Visualization Studio](https://svs.gsfc.nasa.gov/5587/).",
               "The registration comparison uses [Canvas Network, Instructure, Inc.](https://doi.org/10.7910/DVN/1XORAL) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)."]
    (HERE/"script.md").write_text("\n".join(script)+"\n")
    speak({k:t for k,t,_ in CUES}, VOICE, max_chars=2800)
