# Second-pass source audit

Internal and sealed. This file lists readings I could not confirm, steps the editor added and calculations the lecture leaves open. Section keys follow `check.py`: course, playlist position, section number.

## Caption coverage

The 3Blue1Brown windows use the author's sentence timings. They have no gap of five seconds or more.

The Hindi windows use YouTube automatic captions. These contain recognition errors such as "बानो मियल" for binomial and placeholder strings such as `fxxx.pro` where a formula was spoken. Gaps of five seconds or more inside the selected windows:

| Section | Gaps (s) | How I filled them |
|---|---|---|
| gp.5.2 | 679.8–689.5, 770.2–779.2 | Printed slide at 690–710 s and 760–790 s |
| gp.12.1 | 317.5–329.7, 401.8–418.5 | Board at 320–350 s and 400–430 s, plus the spoken result before and after |
| gp.13.1 | 637.3–659.4, 695.8–702.6 | Board at 660 s and 700 s, and the spoken result at 659–675 s |
| gp.13.2 | 1123.0–1138.8 | Spoken result at 1138–1150 s |

gp.5.1, gp.12.2 and all six 3Blue1Brown sections have no such gap.

## Uncertain readings

- **gp.13.1.** The automatic caption for the final value reads "e की पावर रट e". I read this as 1/√e. It follows from the spoken e^4.5 over e^5 at 821–828 s. The board at 830 s is too small to confirm the last line.
- **gp.5.1.** The pink expression at 610 s looks like the limit of (1 − a/n)^n. The speech at 590–597 s states that it equals e^(−a). The visual note describes it only as a limit expression.
- **gp.12.2.** The 1050 s preview shows the two integrals but the fractions are illegible at 320 × 180. The values 5/8, 1/8 and 3/4 come from the captions at 1036–1054 s.
- **gp.13.2.** I read the right-hand note at 1130 s as the rate 1/3 and the density. The speech at 1087–1103 s confirms both.
- **threeblue.4.1.** The preview colours are yellow-green. "Yellow rectangle" is approximate.

## Editor additions

These statements do not appear in the selected speech or previews. `check.py` verifies each.

- **gp.5.2.** The lecture leaves P(X ≤ 5) as six unsimplified terms. The text adds the exact sum (643/15)e^(−4) and its decimal, about 0.785. The slide rounds 1/(2e) to 0.18. The precise value is about 0.184. The lecture models the ten-tool sample as Poisson because the exam question asks for it. A sample of ten is not a large-n case.
- **gp.12.1.** The lecture states that the standard deviation is the square root of the variance. The text adds the explicit form (b − a)/√12.
- **gp.12.2.** The lecture writes the event as inequalities. The closed intervals and the statement about the middle stretch are the editor's.
- **gp.13.1.** The remark that ≥ and > give equal probabilities paraphrases the speech at 573–577 s. The text does not add the memoryless interpretation.
- **gp.13.2.** The video leaves both answers in exponential form. The text adds no decimals.
- **threeblue.3.2.** "Counterclockwise from (1, 0)" restates "starting from the rightmost point".
- **threeblue.4.2.** The video shows cos(1.5²) · 2(1.5) dx without a decimal. The text adds about −1.88.
- **threeblue.7.1.** The video states the epsilon-delta idea in words. The inequality 0 < |h| < δ is the editor's notation.

## Selection choices

- gp.12 skips the first worked question at 609–840 s because the captions drop the step where the probability is found (812–839 s).
- gp.13 uses the first and third worked questions. The second question begins within one second of the first window's end. Including it would break the rule that no caption overlaps both windows.
- gp.5 uses the limit proof and two worked counts. It skips the motivating introduction at 121–376 s.
- Section starts follow the first spoken sentence of each topic. They differ from creator chapter marks by up to 15 seconds. The gp.5.2 window opens at 629 s because captions are missing from 617 s to 629 s.
