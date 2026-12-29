# Evidence for the combined pull request

Captured on 28 Dec 2026 from the `integration/orbit-combined` branch, against a throwaway
server started with ten simulated classmates (`--classmates 10`) and a staff code.

| File | What it shows |
| --- | --- |
| `walkthrough.mp4` (1 min 57 s), `walkthrough.gif` (same, faster) | Learner dashboard and course order, a YouTube lecture playing inside Orbit, an explanation on pause, the Hindi page, then the teacher signing in, the class of 12, one student, rejecting a question, booking a live class, importing a Zoom attendance report, and the learner seeing that class. |
| `01-learner-dashboard.png` | Dashboard with the course order and its reason open. Retaken after the ranking change. |
| `02-course-with-lecture-credit.png` | A lecture course with the creator's credit. |
| `03-lecture-playing.png` | A lecture playing in the creator's own YouTube player, Orbit's controls under it. |
| `04-lecture-explanation.png` | The explanation for a finished section. |
| `05-teacher-class-of-12.png` | Teacher overview: Asha, Ravi and ten simulated students, each labelled. |
| `06-teacher-one-student.png` | One simulated student's page. |
| `07-teacher-question-review.png` | Question review beside the source moment. |
| `08-teacher-live-class.png` | A booked class. The meeting links are simulated and say so. |
| `09-teacher-attendance.png` | A Zoom attendance report matched to the class list. |
| `10-teacher-class-hindi.png` | The teacher overview in Hindi. |
| `11-learner-sees-live-class.png` | The booked class on the learner's dashboard. |
| `12-learner-dashboard-hindi-phone.png`, `13-course-hindi-phone.png` | Hindi at 390 px. |
| `15-why-this-order.png` | The dashboard after three visits in this session: the order now also uses how long the learner has been away, and says so. The starter history has no clock, so `01` shows the earlier sentence. |
| `14-teacher-lecture-source.png` | Question review for a YouTube lecture: creator credit, section notes and a link to the section on YouTube. Added after the audit. |

## How it was made

`python scripts/evidence.py shots` writes every screenshot except 03 and 04.

YouTube does not play a lecture to a browser driven by a script. The stream never arrives; the
same check fails the same way on the lectures branch before the merge, so it is not a change in
this pull request. Screenshots 03 and 04 and the video were therefore recorded in a normal
browser window against the same server setup, with the steps scripted in the page.

## Next-answer estimate, 29 Dec 2026

Written by the browser suites on the `feature/answer-model` branch (`tests/run_teacher_ui.py`,
`tests/run_ui.py`), not by `scripts/evidence.py`.

| File | What it shows |
| --- | --- |
| `16-teacher-next-answer-estimate.png` | A student's page with "Next answer, estimated": "About N in 10" per topic, the number of answers it rests on, and the line saying it has not been checked on this class. |
| `17-teacher-estimate-phone.png`, `18-teacher-estimate-hindi.png` | The same page at 390 px, and in Hindi. |
| `19-review-order.png` | A learner's profile with two reviews due: the missed topic first, the sentence about the estimate, and the reworded activity switch. |

## Meeting links (29 Dec 2026)

Written by `tests/run_teacher_ui.py` with Zoom pointed at a local stand-in (`tests/provider_fake.py`).
No picture here comes from a real Zoom or Google account: the link and the three names are the
stand-in's replies.

| File | What it shows |
| --- | --- |
| `20-live-classes-real-meeting.png` | Live classes with Zoom shown as connected: the new class carries "Real meeting" and a `zoom.us` link, the older one keeps "Simulated link". |
| `21-attendance-fetched.png` | The same class after "Fetch attendance from Zoom": two names matched to students, one not on the class list. |
| `22-real-meeting-phone.png` | The first screen at 390 px. |
