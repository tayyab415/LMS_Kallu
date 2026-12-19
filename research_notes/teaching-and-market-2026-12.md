# Pause tutor: market check and teaching evidence

Internal research note, 18 Dec 2026. Desk research only. No vendor account, trial, quote or contact. No learner or private data left this machine. Sources were read on 18 Dec 2026 from official pages, arXiv abstracts, Crossref records or full texts. Third-party summaries were used only to find primary pages.

This note uses the existing evidence in [learner-evaluation.md](../reports/learner-evaluation.md). On the three teaching sets, the frozen pause tutor passed structural checks on 31 of 36 calls. The reviewers passed 19 and 13 items respectively. They agreed that 11 met the teaching standard. Many correct items "repeated the lesson or changed only one number". One item had every choice wrong (sin(2π/6) keyed as zero).

## Bottom line

1. **Pause-and-ask is now a common feature.** YouTube offers it on select videos in India, in Hindi. Physics Wallah markets it inside lectures. A pause tutor alone will not stand out in a demo.
2. **The reviewed vendor pages did not establish better unaided learning after a pause.** The Coursera comparison does not establish causality. The other examples below describe features.
3. **Practice and later recall need separate checks.** In several trials below, a gain during practice did not carry over to a later task. A first attempt before help is worth testing here.
4. **Automated marking has limits.** The studies below found disagreement, self-preference or false alarms in specific settings. A subject expert should grade a blind sample before anyone makes a quality claim.
5. **Best next step.** Make three small learner-visible changes, each aimed at a failure we have already seen: attempt before explanation, verified answer keys and a later recheck in a different form. Judge them against a small human-scored set plus a delayed unaided check.

## 1. Closest market offerings

"Documented" means the official page describes the function. It says nothing about how well it works.

| Product | Documented function (official source) | Performance evidence | Not found in the documentation |
|---|---|---|---|
| **YouTube, Ask while you watch** | "you can ask questions about the content you're watching or choose a suggested prompt like 'summarize this video'". Appears on "select videos and live streams". The language list includes Hindi, Bengali, Gujarati, Kannada, Malayalam and Marathi. The country list includes India. [YouTube Help](https://support.google.com/youtube/answer/14110396?hl=en) | None published | Practice questions, a check of the learner's answer, progress tracking, the creator's control over answers |
| **Physics Wallah, PW Pi** | Ask AI: "Instant doubt resolution while watching a video — capture the exact segment you're stuck on and ask." AI Quiz: "paste a video link and get auto-generated questions from it." AI Answer Grader for written answers. ₹299 a month for UPSC. [PW Pi page](https://www.pw.live/pi-ott/exams). The page is marketing copy and calls these features "strongest differentiators". | None published | Citations, accuracy, any check of the answer key |
| **Panopto** | AI Quiz Generation "automatically creates interactive knowledge checks from presentations and video content". Panopto says the quizzes are "grounded in your organization's content". Authors can edit the text. Announced 30 Jul 2026. [Panopto news](https://www.panopto.com/news/panopto-deepens-knowledge-intelligence-with-platform-innovations/). The earlier study notes questions placed at specific video moments that feed the gradebook ([interactivity](https://www.panopto.com/capabilities/interactivity/)). | None published | A learner tutor at a pause in the video. An Enterprise-plan restriction appears only in a community note, which I did not verify. |
| **Coursera Coach** | In-course help. Instructors can build "Socratic dialogue with text-based interaction" and set objectives, teaching style and assessment criteria. [Coursera blog, 17 Sep 2024](https://blog.coursera.org/announcing-ai-powered-capabilities-enabling-educators-to-use-coursera-coach-to-deliver-interactive-personalized-instruction) | "9.5% higher quiz pass rate on the first attempt and 11.6% more lessons completed per hour" across 1 million+ learners. The post describes no control group and no delayed test, so self-selection may explain the numbers. | Whether Coach knows the learner's position in a video. I found no help-centre page on that. |
| **Sana** | The course tutor "suggests questions based on the learner's current position in the course" and "can also answer questions about uploaded videos, narration and images". The page describes it for self-paced Sana native courses. [Sana Help](https://help.sana.ai/en/articles/316752-course-tutor-ai-support-within-courses). Smart Reviews arrive 14 days after a course, per the [earlier study](../reports/AI-LMS-market-and-product-research.md). | None published | Delayed review of material outside native courses, per the earlier study |
| **NotebookLM** | YouTube videos can be sources ([Google blog](https://blog.google/technology/ai/notebooklm-audio-video-sources/)). Flashcards and quizzes are "grounded only in your source materials", with adjustable topic and difficulty ([Workspace Updates, Sep 2025](https://workspaceupdates.googleblog.com/2025/09/flashcards-quizzes-reports-notebook-lm-google-education.html)). An "explain" action is reported for wrong answers. | None published | Pause-point context, learner history, a mastery record a trainer can see |
| **iGOT AI Tutor** | "Embedded within courses" on the national catalogue only, per the [earlier India study](<../reports/AI LMS competitor landscape India.md>) | None found | Use with an institute's own videos |
| **Khanmigo** | I found no official page describing questions asked about a specific video moment. | — | — |

**What this means.** A free "ask about this moment", in Hindi, already exists for Indian learners on YouTube. Quizzes generated from video exist in Panopto, PW and NotebookLM. In this pass, no source documented all three of the following together:

- help tied to the pause that will not reveal the answer until the learner has tried;
- a recheck later, without help, in a different form;
- a record that keeps assisted results separate from unassisted ones.

That gap comes from documentation. It does not prove the products lack these features.

## 2. Causal evidence on tutors

Ordered by how closely the study matches our case. All are randomised unless stated.

| Study | Design | Result without help | Limits for us |
|---|---|---|---|
| [Bastani et al., PNAS, Jun 2025](https://doi.org/10.1073/pnas.2422633122) | About 1,000 Turkish high-school maths students. A standard chat tutor and a tutor with safeguards. | Practice grades rose 48% with the standard tutor and 127% with the safeguarded one. Once access ended, the standard-tutor group scored 17% below the control group. "These negative learning effects are largely mitigated by the safeguards." | Schoolchildren, not adults. Text practice, not video. |
| [Yang, Van Alstyne, Dellarocas, arXiv, Sep 2026](https://arxiv.org/abs/2609.23958) | Preregistered. 86 online MBA students. A structured tutor grounded in course material against free consumer AI. Voice and text alternated weekly. | Tutored students gained 6.63 points more (p = .007). The instructor's final showed the same direction (2.6 of 100). "Modality did not matter for learning." Voice cost 2.8 times as much. | Small sample. Preprint. |
| [Chung, Bastani et al., arXiv, Jul 2026](https://arxiv.org/abs/2608.16907) | Python taught across ten Taipei high schools. Adaptive problem order, using signals from tutor chats, against a fixed order. | +0.15 SD on an unassisted final exam. Mediation analysis points to engagement. | Five-month course. The algorithm is heavier than an MVP. |
| [LearnLM and Eedi, Oct 2026 report](https://services.google.com/fh/files/misc/learnlm_oct26.pdf) | Preregistered. 1,179 UK students, four arms over 10 weeks. Tutors reviewed every AI message. | In-platform and quiz results were "substantially better" than standard remediation. On the external Star Maths test, the gains were similar to standard remediation. Tutors approved 94.7% of 94,385 drafts unchanged. | Human supervision of every message. Narrow gains did not reach the broad test within 10 weeks. |
| [LearnLM and Eedi, Dec 2025](https://arxiv.org/abs/2512.23633) | 165 students in five schools, supervised AI against human tutors | 66.2% against 60.7% on new problems in later topics | Exploratory |
| [Kestin et al., Scientific Reports, Jun 2025](https://doi.org/10.1038/s41598-025-97652-6) | 194 Harvard physics students. An AI tutor against an active-learning class. | "learn significantly more in less time". Median time on task was 49 minutes. | I found no delayed retention test in the text I checked |
| [Experimental Evidence on the Learning Impact of Generative AI, arXiv, Jul 2026](https://arxiv.org/abs/2607.08849) | Proctored. Undergraduates wrote essays with or without AI, then sat unaided tests immediately and a week later. | A gain persisted at one week. It held for students who used AI "as a tutor" and faded for those who let AI write. | One session, essay task |
| [ALEKS panel, arXiv, May 2026](https://arxiv.org/abs/2605.21629) | Quasi-experimental. 3.2 million interactions. | Time on AI-susceptible problems fell 26.9% over 11 quarters. Correct answers on proctored retention items fell by 25% in odds. | Not randomised |
| [Wang et al., Tutor CoPilot](https://nssa.stanford.edu/sites/default/files/ai24_1054_v2.pdf) | 783 human tutors | Pass rate 66% against 62% at the end of a session | AI assists the human tutor, not the learner |
| [Szpunar et al., PNAS, 2013](https://doi.org/10.1073/pnas.1221764110) | Online lecture videos with short tests between segments | "reduce mind wandering and improve learning of online lectures" | Pre-LLM. Supports questions at the pause. |

**The common pattern.** Results depend on the design, not the medium. Fluent answers given before an attempt raise scores during practice and can lower them later. Structure that asks for an attempt first, along with tests between segments, is linked to unaided gains. The Eedi report gives a further warning: a narrow in-platform gain may not reach a broad test. An improvement in our in-app check scores is therefore not evidence of learning.

## 3. Benchmarks and AI judges

- **Detailed tutoring dimensions are hard to judge.** In the [BEA 2025 shared task](https://aclanthology.org/2025.bea-1.77) (50+ teams), the best macro F1 was 58.34 for "providing guidance" and 71.81 for "mistake identification", both three-class tasks. [MRBench](https://arxiv.org/abs/2412.09416) supplies 1,596 responses labelled by humans on eight dimensions. A 0.5B reward model reached 0.74 pairwise accuracy against human preferences ([arXiv 2603.24375](https://arxiv.org/abs/2603.24375)). A June 2026 alignment paper still reports "challenges in reliably evaluating tutoring quality" ([arXiv 2606.21502](https://arxiv.org/abs/2606.21502)).
- **Self-preference.** An o1 judge "systematically rated its own outputs higher than human experts did". The authors say research suggests this "persists even in cross-model evaluation" ([arXiv 2608.21850](https://arxiv.org/abs/2608.21850)).
- **False alarms in production.** MagicSchool runs 21 judges in production. False positives dominated until it ran each judge several times, failed a case only when every run agreed, adjusted rubrics and chose a model per judge. Precision per flag rose from 0.6% to 49%. A separate human-reviewed set of severe failures still caught 100% ([arXiv 2609.28478](https://arxiv.org/abs/2609.28478)).
- **Answer leakage.** Tutors reveal answers under adversarial student prompts. Simple defences reduce leakage ([arXiv 2604.18660](https://arxiv.org/abs/2604.18660)).
- **Video understanding.** [Video-MMMU](https://arxiv.org/abs/2501.13826) (900 questions on 300 expert videos, ACL 2026) reports that model performance falls steeply from perception to "adaptation" questions. That supports our finding that generated items often restate the lesson instead of requiring a new inference.

**Consequences for 11/36.**

- Both reviewers are AI models of the kind these papers warn about, and neither is a subject expert. The 11/36 figure could be too high or too low.
- The [first](../evals/evidence/primary-review.json) and [second](../evals/evidence/second-review.json) reviews both caught the sine error in gp.6.2.quiz. Both recomputed sin(2π/6) as √3/2. An executable check adds independent evidence.
- Our cases are a few dozen. Each figure is a description, not an error-rate estimate.

## 4. What remains unsupported or untested

Market and literature:
- I found no randomised study of help at a pause in **recorded lecture video** that measures **unaided, delayed** performance.
- I found no study of a tutor in Hindi or Hinglish on adult or workplace training, and no public benchmark of grounded tutoring in Indian languages (the earlier study reached the same conclusion).
- I did not find an independent controlled study of learning from pause help or generated quizzes in the vendor materials in section 1.
- It is unknown whether pause and seek behaviour predicts what a learner needs next. Chung et al. used chat signals, not video behaviour.

Our product:
- No real learner, subject expert or client has used it.
- No delayed or unaided measurement exists.
- AI review has not been calibrated against human scores.
- Hindi question quality has not been checked. The exploratory caption test mixed language, caption noise and editing.

## 5. Low-effort ideas mapped to failures we have seen

Each idea is something a learner would see. Each targets one measured failure and has a test that could show it does not help. These are not implementation plans.

### A. Attempt before explanation at the pause
- **What the learner sees.** At a pause, one short question about the next step comes first: "What happens to X if…?" The learner answers or taps "not sure". Then comes the explanation, with the replay timestamp. A learner who asks directly for the answer gets a hint first.
- **Failure it targets.** Explanations that restate the lesson, and answers revealed before any effort. This is the risk behind the 17% drop in Bastani et al. and the effect that faded for "automation" users.
- **Fair test.**
  1. Offline: run the 36 frozen teaching cases plus adversarial student prompts in the style of 2604.18660. Count the responses that reveal the final answer before an attempt.
  2. Have one human with subject expertise score a random half for "needs an inference beyond the lesson", blind to version.
  3. With learners: split topics within each learner between attempt-first and explain-first (a crossover suits a small pilot), and compare unaided transfer items a week later.

### B. Only verified answer keys count toward progress
- **What the learner sees.** A question where the answer can be computed (arithmetic, a formula, a unit) counts toward progress only after an independent recomputation agrees with the key. Any other question is labelled "practice" and does not change the record.
- **Failure it targets.** A wrong key with every choice wrong (sin(2π/6)), and a misleading "fix" to a correct denominator.
- **Fair test.**
  1. Build a seeded set: take 30 correct items and plant known key errors in 30 copies. Report how many seeded errors are caught and how many good items are wrongly blocked.
  2. Separately, have a human check the keys on a random sample of shipped items.
  3. Report how many items could not be computed, because the check covers only those that can.

### C. A later recheck in a different form
- **What the learner sees.** The next session opens with one or two unaided questions on topics the learner paused on or missed. Each uses a new situation, not the same numbers changed. The progress screen shows "with help" and "on your own" side by side.
- **Failure it targets.** Items that "changed only one number", which inflate apparent mastery. Also the gap between immediate and broad results that the Eedi report found.
- **Fair test.**
  1. A blind human rates each recheck against its original: "same problem, new numbers" or "new situation, same idea". The target is fewer than 20% in the first category. That threshold is my suggestion, not a published standard.
  2. With learners: compare immediate assisted accuracy with unaided accuracy after the delay. Report both. Never merge them into one figure.

### D (optional). The next step depends on the kind of mistake
- **What the learner sees.** Two learners with the same score but different mistakes get different next tasks, and each sees the reason in one line.
- **Failure it targets.** Personalisation that follows only the total score. Chung et al. found that adaptive ordering is where personalisation produced measurable gains.
- **Fair test.** Use the constructed pairs already planned in the [vendor test](LMS-vendor-demo-test.md). Check that the next tasks differ and that a human agrees each one addresses the actual mistake. This idea is lower priority because the existing review protection already covers part of it.

## 6. How to judge these fairly

- Freeze the cases before scoring. Keep the existing final cases closed.
- **Human anchor.** One person with subject expertise scores 30 to 40 items blind. Report how far each AI reviewer agrees with that person (Cohen's κ) before quoting any AI-only score.
- Use a reviewer from a different model family from the generator, run it several times, and count a failure only when every run agrees. Keep a seeded set of severe failures to prove the reviewer still catches them.
- Report abstentions, missing outputs and blocked calls separately, as the current report already does.
- **Learning claims** need new learners, a comparison arm, an unaided transfer task after at least a one-week delay, and assisted scores reported separately. A within-person crossover by topic suits a small pilot. Until that runs, the pitch can show the mechanism but cannot claim a learning gain.

## Recommendations, ranked

1. Build **A** and **C** first. They address our two documented weaknesses, a restated lesson and near-duplicate rechecks, and they match the strongest causal pattern in the research.
2. Build **B** for maths content now. It is cheap, and it stops the specific error that both reviewers would otherwise have to catch.
3. Keep these internal scores separate from any claim to a buyer. Report expert ratings and reviewer agreement if a subject expert later assesses the work.
4. Market framing, for internal use: on its own, "ask at the pause" matches free YouTube. Test whether the combination of attempt first, an unaided recheck and separate assisted and unaided records interests the buyer. This rests on documentation, so ask vendors to demonstrate it before claiming a gap.

## Limitations

- My Firecrawl scraper had no credits. I read pages with plain HTTP fetches, which miss pages rendered by JavaScript. Coursera's Coach page and Khan Academy's help centre returned no usable detail, so their video features remain unverified.
- Several 2026 papers are preprints. I read abstracts or the relevant passages, not every method section.
- A news summary said Yang et al. appeared in Nature Human Behaviour. I did not verify it.
- The Zhang et al. video meta-analysis appeared only through a secondary copy and is not used above.
- Market rows describe documentation only. Absence from documentation does not prove absence from the product.
- I did not inspect the app or other recent work in the repository. This note relies only on the cited evaluation report.
