# Worked examples for the three lesson sets

Internal review copy. [Play the full video](worked-examples.mp4) or [open its captions](worked-examples.srt). Each entry links to the teaching section and our own 18-second animation. The questions below are edited examples. The [frozen tutor outputs](../evidence/results/tutor/teachers-final/rows.jsonl) are separate.

## Laplace transforms

### 0:00 · Returning to time

[Source 0:57–2:56](https://www.youtube.com/watch?v=OA1OJrfpP20&t=57s) · [Play this explanation](../../.local/teachers/illustrated/gp-01.mp4)

A sensor signal has transform 2F(s) − G(s). F and G come from f and g. What should the display show over time?

- A. 2f(t) − g(t)
- B. 2F(s) − G(s)
- C. f(t) − 2g(t)

<details><summary>Check the reasoning</summary>

**A**. Undo the transform to get the time signal. The multiplier two belongs to the first signal. Stopping at F and G leaves the display in the wrong variable.

</details>

### 0:18 · Shifting the whole formula

[Source 0:35–4:48](https://www.youtube.com/watch?v=s2IuoytNhL4&t=35s) · [Play this explanation](../../.local/teachers/illustrated/gp-02.mp4)

Suppose F(s) = s/(s² + 1). The original signal is multiplied by e^(−2t). Which expression correctly updates both appearances of s?

- A. (s−2)/((s−2)² + 1)
- B. (s+2)/((s+2)² + 1)
- C. s/((s+2)² + 1)

<details><summary>Check the reasoning</summary>

**B**. A negative exponent moves the argument to s + 2. The rule applies to the entire function. Leaving s unchanged on top misses one substitution.

</details>

### 0:36 · A delayed start

[Source 0:35–5:30](https://www.youtube.com/watch?v=xAlWXV0nfvI&t=35s) · [Play this explanation](../../.local/teachers/illustrated/gp-03.mp4)

A timer holds a signal at zero for two seconds, then starts the original signal from its beginning. Which factor multiplies F(s)?

- A. e^(−2)
- B. e^(2s)
- C. e^(−2s)

<details><summary>Check the reasoning</summary>

**C**. The delay is two, so its factor is e^(−2s). A constant e^(−2) would reduce the signal everywhere instead of delaying its start.

</details>

### 0:54 · Differentiate first

[Source 7:36–9:37](https://www.youtube.com/watch?v=Idzba9dV6Hc&t=456s) · [Play this explanation](../../.local/teachers/illustrated/gp-04.mp4)

Replace the decay e^(−t) with e^(−3t) in the integral of t cos 2t. Which calculation uses the new decay correctly?

- A. (9 − 4) / (9 + 4)
- B. (9 − 4) / (9 + 4)²
- C. (4 − 9) / (9 + 4)²

<details><summary>Check the reasoning</summary>

**B**. Read the decay as s = 3. The squared denominator stays. Substituting after the negative derivative gives 5/169. Reversing the numerator would flip the sign.

</details>

### 1:12 · Checking convergence

[Source 0:38–6:05](https://www.youtube.com/watch?v=lWBQWk4NjLU&t=38s) · [Play this explanation](../../.local/teachers/illustrated/gp-05.mp4)

A calculator returns a finite value for the cosine example when it stops at u = 100. What would show that the transform still fails?

- A. The result grows without bound as the stopping point increases.
- B. The result is positive at u = 100.
- C. The result changes once when the stopping point moves.

<details><summary>Check the reasoning</summary>

**A**. A finite cutoff only checks part of the integral. Even a converging integral can change with the cutoff. Here the logarithm keeps growing without a finite limit.

</details>

### 1:30 · Two angles, two terms

[Source 10:08–14:18](https://www.youtube.com/watch?v=I1svK4H6vrk&t=608s) · [Play this explanation](../../.local/teachers/illustrated/gp-06.mp4)

For a = 2, b = 3 and t = π/6, someone gets 3/5 by dropping the first sine term. What is the corrected value?

- A. 3/5
- B. (3 + √3)/5
- C. (3 − √3)/5

<details><summary>Check the reasoning</summary>

**C**. The first angle is π/3, so twice its sine is √3. The second contribution is 3. Divide √3 − 3 by −5. Dropping the first term gives 3/5.

</details>

## Linear algebra

### 1:48 · Reading coordinates

[Source 2:52–4:35](https://www.youtube.com/watch?v=fNk_zzaMoSs&t=172s) · [Play this explanation](../../.local/teachers/illustrated/threeblue-01.mp4)

An arrow should end three squares left and two up from the origin. A robot follows [2, −3] instead. Which edit puts it on target?

- A. Change both signs to get [−2, 3].
- B. Swap the entries to get [−3, 2].
- C. Change the first sign to get [−2, −3].

<details><summary>Check the reasoning</summary>

**B**. The horizontal move belongs first. Three left gives −3, then two up gives 2. Flipping both signs gives the right directions but the wrong distances.

</details>

### 2:06 · Weights on the axes

[Source 0:32–1:41](https://www.youtube.com/watch?v=k7RM-ot2NWY&t=32s) · [Play this explanation](../../.local/teachers/illustrated/threeblue-02.mp4)

A drawing uses the usual unit arrows. You want to keep the rightward move of [3, −2] and double only its downward move. Which combination works?

- A. 3i − 4j
- B. 6i − 4j
- C. 3i + 4j

<details><summary>Check the reasoning</summary>

**A**. Keep the horizontal coefficient three. Doubling the vertical coefficient gives −4. Doubling both coefficients would move the endpoint farther right as well.

</details>

### 2:24 · Follow the origin

[Source 2:30–3:22](https://www.youtube.com/watch?v=kYB8IZa5AuE&t=150s) · [Play this explanation](../../.local/teachers/illustrated/threeblue-03.mp4)

A grid keeps its straight lines and spacing. Every point slides one square to the right. Why does this fail the test for a linear map?

- A. Any movement of points rules out linearity.
- B. The horizontal lines must have curved.
- C. The origin has moved to [1, 0].

<details><summary>Check the reasoning</summary>

**C**. A translation can preserve every straight line and still move zero. One failed condition is enough. Linear maps can move other points.

</details>

### 2:42 · Order of operations

[Source 2:01–4:28](https://www.youtube.com/watch?v=XkY2DOUCWMU&t=121s) · [Play this explanation](../../.local/teachers/illustrated/threeblue-04.mp4)

A program applies shear S first, then rotation R. It stores the product SR. What should change to preserve the intended order?

- A. Keep SR, since the program names S first.
- B. Use RS, with the shear on the right.
- C. Use SS, since the shear acts first.

<details><summary>Check the reasoning</summary>

**B**. Follow an input vector. First it becomes Sv, then R acts on Sv. So RS applies the intended operations. SR would rotate first.

</details>

### 3:00 · Where the columns come from

[Source 1:27–2:46](https://www.youtube.com/watch?v=rHLEWRxRGiM&t=87s) · [Play this explanation](../../.local/teachers/illustrated/threeblue-05.mp4)

Only the image of the first basis vector changes, from [1, 0, 0] to [2, 3, 4]. Which entries must be replaced?

- A. All three entries of the first column
- B. All three entries of the first row
- C. Just the top left entry

<details><summary>Check the reasoning</summary>

**A**. One image fills a column. All three of its coordinates changed, so three rows change within that one column. A single entry cannot record the new direction.

</details>

### 3:18 · Two products, one area

[Source 7:31–9:16](https://www.youtube.com/watch?v=Ip3X9LOh2dk&t=451s) · [Play this explanation](../../.local/teachers/illustrated/threeblue-06.mp4)

Two maps have diagonal entries 3 and 2. For one map b = c = 0. For the other b = 1 and c = 2. How do their determinants compare?

- A. Both are 6.
- B. The second rises from 6 to 8.
- C. The second drops from 6 to 4.

<details><summary>Check the reasoning</summary>

**C**. The diagonal product remains six. In the second map the other product is two. Subtracting it gives four. Adding it would give eight.

</details>

## Original lessons

### 3:36 · Why the Moon changes shape

[Source 0:00–0:10](../../media/phases.mp4) · [Play this explanation](../../.local/teachers/illustrated/phases.mp4)

On another clear night, the Moon looks like a thin crescent. What should you conclude?

- A. The whole Moon is there, but sunlight reaches only the crescent.
- B. Only the visible crescent exists, and sunlight reaches all of it.
- C. The whole Moon is there, and sunlight reaches half of it.

<details><summary>Check the reasoning</summary>

**C**. The crescent is how much of the sunlit half we see; the rest of the Moon is still there.

</details>

### 3:54 · Reading contour lines

[Source 0:00–0:09](../../media/contours.mp4) · [Play this explanation](../../.local/teachers/illustrated/contours.mp4)

Points A and B sit on the same contour line, on opposite sides of a hill. Which point is higher?

- A. They are at the same height
- B. The one drawn nearer the top of the page
- C. The one closer to the hilltop

<details><summary>Check the reasoning</summary>

**A**. Every point along one contour line is at the same height. Where the points sit on the page or around the hill does not change that.

</details>

### 4:12 · How a prism splits light

[Source 0:00–0:08](../../media/prism.mp4) · [Play this explanation](../../.local/teachers/illustrated/prism.mp4)

A torch beam shines into a pond at a slant. What should you predict at the water's surface?

- A. It changes direction as it enters the water.
- B. It goes straight on, since only glass bends light.
- C. It bends only after reaching the bottom.

<details><summary>Check the reasoning</summary>

**A**. A slanted ray can change direction where it crosses a boundary, like air into water. That bending is refraction.

</details>

### 4:30 · Freezing movement

[Source 0:00–0:09](../../media/shutter.mp4) · [Play this explanation](../../.local/teachers/illustrated/shutter.mp4)

A photo of a dim room comes out too dark. You cannot add any lights. What shutter change should help?

- A. Keep the shutter open longer
- B. Close the shutter sooner
- C. Keep the same shutter time

<details><summary>Check the reasoning</summary>

**A**. Under the same lighting, the longer the shutter stays open, the more light reaches the sensor, so the photo gets brighter.

</details>

### 4:48 · The dry side of a mountain

[Source 0:00–0:08](../../media/rain.mp4) · [Play this explanation](../../.local/teachers/illustrated/rain.mp4)

Moist air is pushed up the east side of a ridge by the wind. Where are droplets most likely to form?

- A. On the east side, where the air rises and cools
- B. At the ridge only, because air cools after crossing it
- C. On the west side, where the air descends

<details><summary>Check the reasoning</summary>

**A**. Rising moist air cools, so droplets can form on the side facing the wind.

</details>

### 5:06 · Totals versus rates

[Source 0:00–0:09](../../media/rates.mp4) · [Play this explanation](../../.local/teachers/illustrated/rates.mp4)

In group A, 6 of 12 people finish a race. In group B, 8 of 20 finish. Which group has a higher finishing rate?

- A. Group B, because 8 finishers is more
- B. Group A, because 6 of 12 is a larger share
- C. They had the same share, since both totals are even

<details><summary>Check the reasoning</summary>

**B**. Compare finishers with each group's size: 6/12 is 1/2, while 8/20 is 2/5. Group A had the higher share.

</details>
