# What should an AI-based LMS do first?

Internal research • 18 Dec 2026 • [Engineering notes](../research_notes/LMS-components-and-stack.md) • [Learning evidence](../research_notes/learning-evidence.md)

The client said “AI-based LMS”. The previous [India study](<AI LMS competitor landscape India.md>) explored an institute running classes. This pass asks what still makes sense if the client never records a class.

**My first choice to test is a trainer assigning a realistic task and seeing who can do it without help.** Start with one document the trainer already teaches. A recording is optional. The value to test is whether the trainer can identify a specific mistake, give the right practice and see whether it worked. If the buyer mainly needs faster publishing, test authoring time instead.

## What changes our previous conclusion

[Vacademy](https://vacademy.io/features/ai-instructor-copilot/) is the first demo I would request. Its instructor product explicitly advertises Hinglish recordings, editable notes, quizzes, flashcards and next-class plans. Its [learner assistant](https://vacademy.io/features/ai-doubt-chatbot/) advertises course citations, voice, practice and mentor escalation. Its [public repository](https://github.com/Vacademy-io/vacademy_platform) contains real tutor and transcript code. I found no independent demonstration of its claimed speech accuracy in this pass. A citation may still be too vague to verify an answer. Ask to see a precise video jump and a correct refusal on unfamiliar material.

[Engageli](https://www.engageli.com/features/asynchronous-learning) preserves class activities in replay and advertises automatic placement of new polls and quizzes in the recording. [Panopto](https://www.panopto.com/capabilities/interactivity/) connects questions at specific video moments to the gradebook. **A searchable recording with a quiz is a competitive baseline for the archive idea.** The old study's broad uniqueness claim is unsafe. These sources also do not establish that any one rival meets a particular Indian hosting or procurement condition.

[Sana](https://help.sana.ai/en/articles/188079-smart-reviews) provides the most useful boundary. Its Smart Reviews reach learners 14 days after a native self-paced course. The documentation excludes live sessions, external courses, in-person training and programs. [Live recaps](https://help.sana.ai/en/articles/92335-sana-live-recaps) exist separately. Trying the same follow-up workflow across documents and classes is worth investigating. That limit applies to this particular feature. It cannot establish a market-wide gap.

## How the market divides by the work people do

Each row describes a documented workflow or a vendor claim. The last column is my proposed comparison test. These are different kinds of products, including specialist tools that could sit inside an LMS.

| Job | What a user can do | What to ask in a live demo |
|---|---|---|
| Prepare a course | [360Learning](https://360learning.com/product/authoring-tool/) lets an author combine documents, refine an outline and invite inline expert feedback. [Disprz](https://disprz.ai/) markets document conversion, simulations and SCORM export. | Change a source paragraph. Count the edits required to fix the course and answer key. |
| Run a cohort | [Disco](https://www.disco.co/) combines events, peer feedback, discussions and reminders about inactive learners. [Frappe Learning](https://github.com/frappe/lms) connects courses, batches and scheduled classes. | Can a substitute trainer find absences and assign catch-up work? |
| Ask for help | [Sana's course tutor](https://help.sana.ai/en/articles/316752-course-tutor-ai-support-within-courses) uses course position. [Search tutor](https://help.sana.ai/en/articles/376861-sana-s-tutor-mode-in-search) works across accessible published material. An [embedded tutor session](https://help.sana.ai/en/articles/634763-ai-tutor-sessions-in-courses) lets authors set sources and objectives. | Ask the same question as learners with different permissions. Show what each answer used. |
| Teach through practice | [Google Classroom](https://blog.google/products-and-platforms/products/education/introducing-practice-sets/) turns teaching material into assignments with hints and class insights. [Khanmigo](https://blog.khanacademy.org/khanmigo-top-ai-in-education-moments-of-2023-the-year-artificial-intelligence-dominated-education-news-kl/) piloted assistance for learners and teachers together. | Can a teacher see which misconception needs explaining tomorrow? |
| Rehearse a decision | [Coursera](https://blog.coursera.org/new-ai-powered-innovations-on-coursera/) lets authors specify roles and scenarios. [Sana](https://help.sana.ai/en/articles/237028-scenario-card) gives feedback on simulated interactions. [Duolingo](https://blog.duolingo.com/ai-and-video-call/) structures an ongoing spoken conversation. | Give a fluent but incorrect answer. Does the system catch the incorrect decision? |
| Adapt the path | [Sana](https://help.sana.ai/en/articles/41340-placement-tests-and-personalized-reviews) can skip known material and revisit mistakes. [Axonify](https://axonify.com/platform/capabilities/training/) adapts frontline practice to role and prior knowledge. | Give two people equal total scores but different mistakes. Inspect their next tasks. |
| Inspect evidence | [Moodle](https://docs.moodle.org/502/en/learning_plans) links evidence to competencies. Its [quiz statistics](https://docs.moodle.org/503/en/mod/quiz/statistics) help identify bad questions. [Panopto](https://www.panopto.com/capabilities/interactivity/) connects viewing behaviour and checks. | Plant one ambiguous question. Can a trainer correct it before assigning remedial work? |
| Keep training current | [Trainual](https://help.trainual.com/en/articles/6428685-update-completion-percentages) lets admins reset chosen topics or tests. [Sana](https://help.sana.ai/en/articles/118546-how-editing-a-course-affects-learners) says editing a completed course alone does not require a retake. [ibl.ai](https://ibl.ai/resources/agents/training-creation-agent) markets regeneration of affected modules. [Continuity](https://continuityintelligence.com/audit) markets source comparisons. | After one rule changes, show exactly who needs another check and preserve their old result. |

## What the first releases actually tell us

These are public starting points for AI features. A launch post cannot reveal an internal MVP, engineering budget or every feature that shipped.

| Product | Early public scope | What came next or what to borrow |
|---|---|---|
| Coursera Coach | [April 2023 beta on lecture pages](https://blog.coursera.org/coach-wins-newsweek-ai-impact-award/) | The same retrospective describes explanations, practice and quiz prep. Later came [author-designed role play](https://blog.coursera.org/new-ai-powered-innovations-on-coursera/) and a [graded pilot](https://blog.coursera.org/accelerating-product-and-platform-innovations-across-coursera-and-udemy/). Start at a specific point where someone gets stuck. |
| Khanmigo | [Limited March 2023 pilot](https://blog.khanacademy.org/khanmigo-top-ai-in-education-moments-of-2023-the-year-artificial-intelligence-dominated-education-news-kl/) with a tutor and teacher assistant | [Essay feedback](https://blog.khanacademy.org/new-essay-feedback-tool/) shows how feedback can be specific to the work submitted. Let the trainer inspect the learner's attempt. |
| Duolingo Max | [Early GPT-4 features](https://openai.com/index/duolingo/) explained a mistake and rehearsed a conversation. | [Video Call](https://blog.duolingo.com/ai-and-video-call/) added structured dialogue and memory. A useful first interaction can fit on the result screen. |
| Google Classroom | [Practice Sets announcement and trial](https://blog.google/products-and-platforms/products/education/introducing-practice-sets/) centred on assignments, immediate help and class insights. | Give teachers a decision to make from the results. |
| Frappe Learning | Its [project history](https://github.com/frappe/lms) describes a need to launch Mon.School and frustration with complex forms. | A trainer's time to publish a usable lesson is worth measuring. The README does not identify the exact first feature set. |

## How vendors package the work

[Vacademy's India price page](https://vacademy.io/pricing/) lists ₹3,000 monthly for up to 100 learners on its entry LMS tier. It describes included basic AI credits and usage charges. The page does not establish an all-inclusive quote for our scenario. [TalentLMS](https://help.talentlms.com/hc/en-us/articles/14177334322588-Understanding-AI-credits-in-TalentLMS) meters author actions separately. One generated question costs 10 credits and an avatar video can use up to 360. Those credits have no fixed cross-vendor exchange rate. [Duolingo Max](https://openai.com/index/duolingo/) illustrates a paid learner upgrade. These are three ways to package AI. None establishes this buyer's willingness to pay.

For a fair quote request, give each vendor the same active learners, authors, source hours, voice minutes, attempts, storage duration and integrations. Ask which actions cost extra, who pays for retries, whether old results remain exportable and what stops when the allowance runs out. Keep setup, support and recurring usage separate.

## What I would show first

Use a fictional travel policy. A receipt is required above ₹5,000, except when the office books directly. The trainer approves the extracted rule and two different cases. One learner applies the threshold but misses the exception. The tutor asks who made the booking, then opens the exact clause. A later case changes both the amount and the booking channel. This time there are no hints. The trainer sees initial error, assisted correction and independent result separately. Clicking the class summary opens the attempts behind it.

Why keep those results apart? In a [randomized school maths experiment, Table 1](https://hamsabastani.github.io/education_llm.pdf), general chat improved practice by 13.7 percentage points and reduced unaided exam performance by 5.4 points versus the control. The teacher-guided tool improved practice by 36.1 points but provided no statistically clear exam benefit. A [different trial](https://nssa.stanford.edu/sites/default/files/ai24_1054_v2.pdf) found that offering suggestions to human tutors raised end-of-session pass rates from 62% to 66%. Neither estimates long-term results for adult employees. A demo can show how we measure progress. Claiming an improvement requires a comparison.

### Three alternatives to take into discovery

| If the buyer says… | First demonstration | What could disprove the idea |
|---|---|---|
| “People finish courses and still make mistakes.” | The policy exercise above. Show different follow-ups for different errors. | Nobody can supply examples of good and bad performance, or the proposed task fails to predict the real work. |
| “We spend weeks rewriting courses.” | Replace the policy with a revised edition. Flag affected lessons, evidence and quiz keys. Trainer approves edits and assigns a short recheck only to affected people. | Changes are rare, or checking generated edits takes longer than editing manually. |
| “People miss sessions and keep asking the same questions.” | A missed-class catch-up with a timestamped explanation, a practice decision and escalation to a trainer. | Recording is unusual or prohibited, or an existing replay tool already solves it. |

If the real issue is enrolment, certification or reporting, start by testing the existing LMS against those needs. If it does them well, explore an add-on. If it fails, a standalone LMS needs to prove those basics before AI matters.

### How to challenge the recommendation

[Reusable vendor test with fictional policies and answer key](../research_notes/LMS-vendor-demo-test.md)

Run the same exercise against Vacademy, Sana and the buyer's existing process first. Add Engageli for a classroom buyer or 360Learning for an authoring buyer. Use a short original policy, a changed version, a contradictory lecture clip, a restricted file and fresh cases. Have a trainer write the answer key in advance. Include one question the sources cannot answer.

Record actual screen evidence for each step. Mark each as observed, vendor claim, unavailable on tested plan or untested. Record trainer minutes including corrections, correct source links out of checked answers, unsupported answers out of unanswerable questions, and independent passes out of assigned learners. Report missing attempts separately. Any exposure of restricted material stops the demo.

For a pilot, compare usual training with the proposed workflow, hold training time constant and use unseen equivalent cases after a delay. Use independent scoring against a rubric. Record whether learners had help. A before-and-after demo alone cannot establish causation.

**The first buyer question** is “Can you walk me through the last training you ran and show me what you checked afterwards?” Ask for one redacted artifact, the person responsible and the consequence of a mistake. That answer decides which demonstration deserves time.

This is desk research. No vendor account, enterprise quote, integration, model evaluation or client-specific performance was tested. The component note separates inspected code from proposed choices.
