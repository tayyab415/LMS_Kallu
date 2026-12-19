# What happens when a second approach fills the blanks?

Internal. [Decisions before testing](PROTOCOL.md) · [Development amendment](AMENDMENT.md) · [New lecture evidence](sources/AUDIT.md) · [Source hashes](freeze.json) · [Blinded grades](reviews/second-r1-r2.json) · [Latency and usage](panel/stats.json)

The author proposes an application and a worked example, then asks a separate solver to work without seeing the proposed key. The contrast method asks for a way to distinguish two competing explanations. The combined policy keeps every accepted author answer and uses contrast only to fill gaps. It never sees the grades. The experiment ran both methods separately, so the combined request count and time simulate the conditional policy.

| On the same new nine lessons | Joint passes | Quizzes /18 | Explanations /18 | Missing | Flagged wrong by either |
|---|---:|---:|---:|---:|---:|
| Original | 4/36 | 2 | 2 | 0 | 8 |
| More reasoning | 15/36 | 10 | 5 | 0 | 1 |
| Author and solver | 27/36 | 15 | 12 | 5 | 3 |
| Contrast and solver | 23/36 | 13 | 10 | 2 | 3 |
| Author, then fill blanks | 30/36 | 16 | 14 | 0 | 3 |

**Keep human review.** The fallback added three double passes, below the four required for adoption. The paired 95% interval across lessons is zero to six extra passes. Against the original generator on these same lessons it gained 26, interval 20 to 32. Both reviewers classified all 12 controls correctly. One or both flagged three substantive issues in the combined results. Five activities split the reviewers on pass versus other. These categories overlap.

- One explanation used a rounded probability as an exact constraint. The inferred Poisson mean gives a zero-event probability of about 0.006738.
- A question treated a less probable outcome as impossible in a finite sample.
- A worked edit shifted a recording and trimmed it without saying which end to trim.

The combined policy would also have offered two activities on 12 requests with no teachable material. Its median simulated section time was **40.0 seconds**, with a 76.4-second 95th percentile. It cannot serve as an instant replacement during playback. The 30 passes break down as 10 for Purohit, 11 for 3Blue1Brown and 9 for workplace examples, each out of 12. No learner response was graded here.

The fresh comparison used 181 request starts within the 192 limit and has one missing usage receipt. The two development passes used 24 requests each. The [revision](AMENDMENT.md) was recorded before testing. Run `python3 -m evals.secondpass.run verify` and `python3 -m evals.secondpass.judge --score` for an offline reconstruction. Do not repeat these as fresh tests.
