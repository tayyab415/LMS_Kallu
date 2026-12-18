# How an LMS should feel

Internal reference for Tayyab • 18 Dec 2026 • [Try the interaction study](LMS-experience.html) • [Staff walkthroughs](../research_notes/LMS-staff-UX.md)

**My design choice is a quiet study space with a reliable task list.** The learner should be able to answer “What do I do next?”, “Can I stop here?” and “Did that count?” from the screen they are on. The trainer should know who needs attention and what learners can see. The administrator should be able to explain a disputed record.

This is a menu of conventional LMS capabilities. Only “AI-based LMS” came from the client. No scope, look, mandatory integration or audience has been agreed. All design recommendations and sample wording below are ours. The links describe existing patterns and evidence.

## How the research changed the design

1. **Start with the routes people take.** [Canvas](https://community.instructure.com/en/instructure/kb/articles/664620-how-do-i-use-the-dashboard) offers different dashboard views. [Moodle](https://docs.moodle.org/503/en/Course_overview) lets people filter, star and sort courses. The natural first sketch was a grid of courses. It works for browsing, but a returning learner would have to remember the right course, lesson and moment. Move one resume action above the library.
2. **Check real learner behaviour.** [Oregon State Ecampus](https://ecampus.oregonstate.edu/faculty/inspire/2026/07/13/what-our-online-students-told-us-about-navigating-canvas-and-what-it-means-for-course-design/) surveyed 463 online learners. Among 458 responses about finding assignments, 55% chose Modules, 13% the to-do list and 13% the calendar. Consistency was the most common improvement requested. Respondents described missing a second discussion deadline. Keep a complete course outline and a separate list by date. Both open the same activity. Show the grading criteria there even when someone skips the introduction. This is self-reported university experience, not evidence about this client.
3. **Watch the small transitions.** [Udemy](https://support.udemy.com/hc/en-us/articles/34345830524183-Udemy-s-new-course-experience-Frequently-asked-questions) describes moving learning tools into a player menu during a pilot. [Open edX's learner guide](https://edx.readthedocs.io/projects/open-edx-learner-guide/en/open-release-lilac.master/SFD_video_player.html) documents adjustable speed, captions and a scrolling transcript. [W3C](https://www.w3.org/WAI/media/av/transcripts/) describes highlighting words and seeking by selecting text. I would keep the three frequent tools visibly named and put uncommon settings one level down. The edX guide describes an older release.
4. **Challenge the happy path.** [Classroom](https://support.google.com/edu/classroom/answer/6020285?co=GENIE.Platform%3DDesktop&hl=en) distinguishes turning work in from undoing submission. [Moodle](https://docs.moodle.org/502/en/Activity_completion_settings) allows different completion conditions. [Moodle offline](https://docs.moodle.org/502/en/Moodle_app_offline_features) has activity-specific limits. A file stored on a phone, a server receipt and a pass are three separate facts. Give each a visible label.
5. **Inspect our own example.** The first small-screen review exposed a misleading “watched” label after seeking and a weak transcript highlight. The revised example says “Saved position”, adds a leading marker, and explains passing on the practice screen. These were internal checks. No learner usability sessions have been run.

## A visual tour through one day

**8:55, phone.** Asha taps a reminder. It opens today's class with its local start time, lecturer, handout and Join button. If the link is unavailable, the page says who can fix it. Returning from the meeting restores this page.

**12:40, laptop.** Today shows “Reading contour lines · Resume at 08:14”. The lesson opens at the right moment. Asha turns on captions and clicks a transcript line. A note automatically carries that time. She can close everything without pressing Finish.

**17:15, phone.** Asha opens the assignment directly from a due-date reminder. The prompt, example, criteria and submission rules are here. After submitting, she sees the exact file, time and receipt. She can close the app without wondering whether it worked.

**Next morning, trainer.** The trainer opens work awaiting review, reads the file beside the criteria, saves feedback privately and returns it. Asha's notification opens that comment alongside her work. If a revision is due, it appears in Today.

## The visible structure

These are proposed layouts. The study above exposes individual screens as tabs so you can compare them. In a real learner app, Lesson and Practice live inside a course.

| Persistent learner navigation | What opens |
|---|---|
| Today | Continue, due work, next class, new feedback. One primary action. |
| My courses | In progress, upcoming, completed, saved. Switch between cards and a compact list. |
| Calendar | Agenda by default on a phone, week and month on wider screens. |
| Inbox | Announcements, replies and private messages grouped by course. |
| Global search and account | Search accessible material. Profile, language, downloads, accessibility, help and sign out. |

A catalogue belongs in the main navigation only if people choose their own courses. A mandatory training portal should open on assigned work. A scheduled live class can temporarily replace Resume as the first action. A new learner sees “Start here”. A returning learner sees their own place. Someone who is finished sees a record and a route to review.

**Page anatomy.** Keep the organisation and account in a consistent shell. Inside it, use a short breadcrumb, a descriptive title, the current state and one obvious next action. Leave the rest of the space to the actual work. Keep course navigation in the same order across instructors. [Stanford's design guidance](https://teachingcommons.stanford.edu/teaching-guides/foundations-course-design/course-planning/design-principles-canvas) and [Penn's student-informed guidance](https://cetli.upenn.edu/resources/teaching-online/organizing-distributing/) support a consistent course structure.

## Learner feature inventory

Read each row as “what I touch → what the product does → how I recover”.

| Surface | Visible controls and behaviour | Detail that earns trust |
|---|---|---|
| Invitation and sign-in | Organisation, sign-in method, email code or password, resend, recovery, language, help | Return to the original deep link after login. Explain a wrong account or expired invitation. |
| First visit | Confirm name, timezone and preferred language. Open the first assigned activity. | Let people skip the tour and replay it later. Avoid empty graphs. |
| Today | Resume, due soon, overdue, join class, returned work, recent announcements | Show course, exact task, date and action. A dismissed reminder leaves the assignment intact. |
| Course library | Search, filter, sort, star, hide, list or grid, clear filters | Back restores the same filter and scroll position. Explain no results separately from no enrolments. |
| Discover and enrol | Preview syllabus, sample, level, language, workload, trainer, seats and prerequisites. Enrol, request approval or join waitlist. | Say whether access is immediate, pending, full or denied. Confirmation links to the actual course. |
| Course overview | Outcome, instructor, requirements, progress, next activity, schedule, resources and help | State the rule in words. “Pass the final check” is more useful than a ring labelled 83%. |
| Outline | Expand topics, jump to current item, see type, duration, optional or required status, previous and next | A locked item explains why and links to the prerequisite. Completed material remains reviewable where allowed. |
| Reading and PDFs | Contents, search, page jump, zoom, fit width, text alternative, highlight, private notes and download where permitted | Reopen at the last page. A scanned PDF needs a readable alternative. Keep original page references. |
| Resources | Group files by lesson, show type, size, language, edition and date, preview or save | Warn if the saved edition is stale. An expired link offers a fresh request. |
| Search | Search courses, lesson titles, file text, transcript passages and personal notes. Narrow by course or format. | Each result includes a snippet and opens at the matching page or time. No titles from restricted courses. |
| Live class | Timezone, join window, add to calendar, room/map or meeting, device check, handout, attendance and replay | Show reschedules, cancellations and processing states. A failed check-in has a correction path. |
| Calendar | Agenda, day, week, month, filters, reminders and external calendar option | Show original discussion post and reply deadlines separately. A changed due date updates every view. [Canvas calendar](https://community.instructure.com/en/instructure/kb/articles/662787-unknown) |
| Discussions | Ask, reply, mention, follow, pin, resolve, report, search and attach a timestamp | Label the audience before sending. A private note should never become a public question by accident. |
| Inbox and notifications | Per-course preferences, email or app, digest, mute, mark read, deep link | Group repeated messages. Keep unread, unfinished and overdue independent. [Classroom notification controls](https://support.google.com/edu/classroom/answer/6141557) |
| Groups and projects | Team roster, roles, shared workspace, group upload, peer review | Identify who submits, who receives the grade and which comments are private. |
| Progress and records | Activity status, grades, rubric, attempt history, completion requirements, certificate, expiry and renewal | Show earned, pending review, excused and failed separately. Give the learner a way to challenge the record. |
| Account and support | Display settings, captions, timezone, password, active devices, help and contact | Carry course and task context into a support request with permission. Avoid forcing a learner to copy obscure IDs. |

## Zoom in on the lesson player

A focused desk on a laptop. A single readable column on a phone. Keep the content still while the user changes surrounding tools.

| Where | Controls | Expected feel |
|---|---|---|
| Above | Back to course, lesson number, title, optional or required, previous and next | Back preserves the outline position. Next does not silently mark the previous item passed. |
| On the picture | Play/pause, replay, loading, captions, optional chapter title | One click acknowledges immediately. Never autoplay audio on page load. Controls reappear on touch and keyboard focus. |
| Timeline | Elapsed and total time, seek, preview, chapter markers, notes, buffered position, back/forward 10 seconds | Let a person tap or use keys instead of dragging. A position is distinct from how much was watched. |
| Control strip | Mute and volume, speed, captions, audio track, quality, theatre mode, picture-in-picture and full screen where supported | Keep Play and captions visible. Put rare controls in Settings. Remember preferences. Explain unavailable options. |
| Study panel | Outline, transcript, notes, materials and questions | Offer one panel at a time. Switching preserves the current playback position. Use tabs below the picture on mobile. |
| Transcript | Search text, jump by selecting a line, highlight current cue, language, follow playback toggle | Stop auto-follow while the learner reads ahead. Offer “Back to current line”. [W3C interactive transcripts](https://www.w3.org/WAI/media/av/transcripts/) |
| Notes | Pause on deliberate note creation, capture current time, type, edit, delete, save, jump back, optional export | Label notes private. Keep the captured time fixed while typing. [Udemy notes](https://support.udemy.com/hc/en-us/articles/360038492834-How-to-Create-And-Use-Notes-on-a-Browser) |
| End of lesson | Replay, next item, check understanding, mark complete if manual | Let learners decide when to advance. If autoplay exists, make it switchable and cancelable. |
| Failure | Retry, lower quality, use transcript, report issue, open saved copy | Preserve position and unsaved writing. Never restart from zero after an ordinary retry. |

**Keyboard proposal.** Space or Enter activates a focused button. Arrows adjust a focused timeline. J/K/L can control rewind, play and forward when the player has focus. Keep letter shortcuts off while typing and offer a way to disable or remap them. Escape closes an overlay and restores focus. [YouTube shortcut precedent](https://support.google.com/youtube/answer/7631406?hl=en-GB) · [W3C slider guidance](https://www.w3.org/WAI/ARIA/apg/patterns/slider/) · [Accessible players](https://www.w3.org/WAI/media/av/player/)

**Captions and transcripts have different jobs.** Captions keep the eyes on the picture and include necessary sound cues. A transcript supports reading and seeking. Describe important diagrams in speech or adjacent text. [W3C captions](https://www.w3.org/WAI/media/av/captions/)

## Assessment is where the interface needs to slow down

| Moment | Show | Avoid |
|---|---|---|
| Before starting | Practice or graded, due time and cutoff, duration, number of attempts, pass rule, allowed resources, accommodation, grading criteria | Starting a timer when someone reads instructions |
| Answering | Current question, remaining time where applicable, next/back if allowed, flag for review, answered and unanswered map, last save | Changing pages when a choice is selected or clearing an answer after a connection failure |
| Reviewing | Unanswered questions, flags, jump links, consequence of submitting | A hidden last question or a button with the ambiguous label “Finish” |
| Submitting | Explicit final action, pending state, confirmed receipt with time and attempt number | Repeated submissions after a timeout. Check the server before retrying. |
| Feedback | Score when released, criteria, explanation, learner's answer, relevant lesson, next allowed attempt | Treating withheld feedback as zero or replacing old attempts |
| File assignment | Instructions, example, rubric, allowed type and size, upload progress, preview, replace, save draft, turn in | Treating upload as submission. If a revision is allowed, state whether it changes lateness. |
| Returned work | Teacher's comments beside the submitted version, revision due date, compare versions, resubmit | A notification that simply opens the course homepage |

These patterns draw on [Moodle quiz review](https://docs.moodle.org/503/en/Using_Quiz), [Classroom submission](https://support.google.com/edu/classroom/answer/6020285?co=GENIE.Platform%3DDesktop&hl=en) and [W3C multi-step forms](https://www.w3.org/WAI/tutorials/forms/multi-page/). A timed exam needs separate policy and accessibility checks.

## Staff need different home screens

| Role | First screen | Common sequence |
|---|---|---|
| Trainer | Today's classes, work awaiting review, unanswered questions, learners needing help | Open class → take attendance → correct exceptions → publish material → follow up with absentees. |
| Course author | Drafts, changes requested, scheduled releases | Import or compose → add sections → reorder with buttons or drag → add questions and criteria → preview as learner → publish to selected group. |
| Assessor | Filterable queue with submission and rubric side by side | Grade privately → save → next learner → review recipients → release. Handle a simultaneous edit without losing either review. |
| Coordinator | Calendar conflicts, seats, waitlists, trainers, rooms | Create batch → assign trainer and dates → enrol → notify → manage moves, cancellations and make-up sessions. |
| Administrator | Access requests, failed imports, enrolments, roles and reports | Preview import → resolve duplicates → verify group and dates → confirm changes → inspect history. Support suspension separately from deletion. |
| Manager | Assigned team, overdue and expiring work, completion by group | Select a count → see named records where authorised → inspect evidence → remind selected people or export. |

The [staff research note](../research_notes/LMS-staff-UX.md) traces actual menus in Canvas, Classroom, Moodle and TalentLMS. Staff views should preserve filters after opening a record. A bulk action shows its recipients and consequences before confirmation. A trainer preview should make draft and published states unmistakable.

## Visual direction to test

- **Hierarchy.** Use one descriptive heading, one clear next action and quiet secondary links. Course cards help browsing. Due work belongs in compact rows. A review queue needs a table with sticky labels and filters.
- **Typography.** Try 16–18 px body copy, relaxed line spacing and a reading column around 65 characters. Use tabular digits for time and aligned scores. Test long Hindi and English labels, zoom and wrapping. These are starting values.
- **Colour and motion.** Warm paper or charcoal canvas, deep green action colour, a single illustration for the current course. Reserve warning colours for meaningful exceptions. Pair status colour with text and shape. Keep controls still. Respect reduced motion.
- **Touch and access.** Aim for 44 px touch areas on common actions. WCAG 2.2 AA sets a 24 by 24 CSS pixel minimum with exceptions such as sufficient spacing. Provide non-drag alternatives, visible focus, readable contrast and accessible names. [Target size](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html) · [WCAG 2.2](https://www.w3.org/TR/WCAG22/)
- **Low connectivity.** Offer per-item downloads with size and version. Distinguish “Saved on this device”, “Waiting to sync” and “Submitted at 17:12”. If a timed assessment requires a connection, disclose that before starting.
- **Where assistance belongs.** Keep help near a specific paragraph, question or timestamp. It can open a side panel. The learner must still be able to see the original task, close help and finish normally.

## What to test in the next iteration

Give a learner a phone and no tour. Start once from Today and once from a direct reminder. Ask them to find tomorrow's work, resume a lesson, mark a difficult moment, retrieve that note, find grading criteria, submit a revision and prove it arrived. Ask them to explain what remains to pass. Then interrupt the connection during submission.

Give a trainer a late file and a corrected answer key. Ask them to review privately, release to one learner and show what changed. Give an admin a disputed completion. Ask them to trace the difference between a pass and an override.

Record first click, wrong turns, time to finish, help requested, lost work and the participant's own words about status. Compare a course-grid home with a resume-first home in counterbalanced order. Reject any design that loses work, leaks private feedback or implies a submission succeeded without confirmation. These are proposed tests. The interaction study covers a small learner journey only.
