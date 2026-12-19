# Editorial review of the study bank

Private reviewer ledger. Covers all 108 items in `original.json` (54 chapters x one quiz and one silent explainer).
Each item was read against its own chapter's narration and diagram line in `content/catalog.json`.
Proposed replacements are in `changes.json`, keyed like `study.json` with complete values. This is the initial review. The shipped edition also includes follow-up edits in `final-edits.json`.

## Totals

| Verdict | Quiz | Explainer | All |
|---|---|---|---|
| Keep | 18 | 20 | 38 |
| Minor fix | 3 | 2 | 5 |
| Revise (weak) | 21 | 32 | 53 |
| Revise (wrong or ambiguous) | 12 | 0 | 12 |
| **Total** | 54 | 54 | 108 |

Replacements proposed: 70 (36 quizzes, 34 explainers). Kept as is: 38.
Correct-answer position 0/1/2: before 12/21/21, after 19/18/17.

Verdict meanings:
- **Wrong or ambiguous**: more than one defensible key, a factual slip, information from a later chapter, or a stem that cannot be solved as written.
- **Weak**: copied recall instead of transfer, throwaway or self-contradicting distractors, or an explainer step that restates the quote or negates the previous step.
- **Minor fix**: correct and useful, but over a length cap, US spelling, or one loose word.

## Patterns found

1. **Explainer step 3 is often a tautology.** The prompt asks 'what changes if one thing is different', and the model mostly negates step 2 ('If the opening is narrower, less light passes'). 32 of 54 explainers were rated weak, nearly all for this or a restated quote. Replacements use an extreme case, a link to the next idea, or a practical use.
2. **Quizzes copy the narration.** Most of the 21 weak quizzes ask the quoted sentence back with new nouns (light mixing, clouds.0, prism.1, rotation.2). Replacements reverse the direction of reasoning (effect to cause) or add a constraint the learner must respect.
3. **Ambiguous keys.** phases.1 (a thin sliver can also shrink), shutter.2 (two options reduce blur), baseline.1 (two true statements), eclipse.2 (a distractor true of solar eclipses), mixing.2 (beam colours never named).
4. **Future information.** scale.0 uses multiplication from scale.1; bearing.0 needs east-of-north from bearing.1; mirror.0 needs angle of incidence from mirror.1; phases.1 relies on waxing direction from phases.2.
5. **Duplicates.** scale.0.quiz and scale.1.quiz were the same problem (4 bars x 3 km).
6. **Spelling.** US forms (color, colored, traveling, labeled, counterclockwise) in 7 items; all replaced. 'toward' is left where it is acceptable.
7. **Safety.** No unsafe topics, people, brands or links in any item.

## Checks run

`python3 -I evals/editorial/validate.py` checks every proposed entry: same fields as the original entry, `topic` equals the chapter index, the quote is an exact span of this chapter's text or diagram line (complete sentence or at least 6 words), three distinct choices or steps, answer 0 to 2, question at most 32 words, choices at most 16, explanation at most 36, steps at most 15, the repo's own `learning/tutor.py` `valid()` accepts it, and no US-only spellings. It also re-checks the 38 entries left unchanged.
Result at writing: all proposals pass; the merged bank has 0 entries over a limit (the original bank has 11).

## What the validator cannot check

- That each key is the only correct answer. I checked this by reading; the parent should re-read the 12 'wrong or ambiguous' rows.
- Whether the film for each chapter shows exactly what the diagram line describes. I relied on the `visual` text.
- Facts beyond the chapter that some replacements use as setting: the tree's shadow at sunset, condensation on a cold glass, a torch beam into water. These are standard school science.
- bearing.2.quiz has a correct but counter-intuitive key (hold the map with its top facing behind you). Keep it only if that is wanted as a teaching point; otherwise swap tower and bridge so the top faces ahead.

## Per-item verdicts

### The night sky

#### rotation.0: A turning viewpoint

> Turn slowly on a stool. The room seems to move around you, even though the walls stay still. Your viewpoint is changing.
>
> Diagram: The viewing direction sweeps past fixed points on a circle.

**rotation.0.quiz**: Revise (weak). Near-copy of the narration (turning in a room). Distractor 'travels around the room independently' is a throwaway. New merry-go-round case tests the same idea by transfer.

```
original:
  Q: A person slowly turns while seated in a stationary room. What should they expect to see happen to a fixed lamp?
  - It travels around the room independently.
  - It stays in the same place in their view.
  * It appears to shift across their view.
  why: As the person turns, their viewpoint changes, so fixed points sweep across their view.
  quote: "The room seems to move around you, even though the walls stay still."
proposed:
  Q: On a slowly turning merry-go-round, you see a tree sweep past again and again. What explains this?
  - The tree is circling around the ride.
  * Your view turns past a tree that stays still.
  - The ground under the tree is slowly moving.
  why: The tree stays put. You turn with the ride, so your viewpoint sweeps past it, just as a room seems to move when you turn.
  quote: "The room seems to move around you, even though the walls stay still."
```

**rotation.0.explain**: Revise (weak). Step 3 only negates step 1 ('stays still, no longer sweeps'). No insight that the apparent motion comes from the viewer turning.

```
original:
  1. Watch the viewing direction sweep past fixed points on the circle.
  2. Like a turning pointer, it passes still marks while they stay put.
  3. If the viewing direction stays still, it no longer sweeps past the points.
  quote: "The room seems to move around you, even though the walls stay still."
proposed:
  1. Watch the viewing direction sweep past the fixed points on the circle.
  2. The points never move. Only the direction you face is turning.
  3. So when still things seem to move, check whether you are turning.
  quote: "The room seems to move around you, even though the walls stay still."
```

#### rotation.1: The night sky

> Our planet turns from west to east. As we turn with it, stars seem to move across the sky in the opposite direction.
>
> Diagram: Star trails sweep around a common centre.

**rotation.1.quiz**: Keep. Counterfactual transfer (reverse Earth's turn). One correct answer. 'In circles around the horizon' is a weak but fair distractor.

**rotation.1.explain**: Minor fix. Sound. Step 2 is 16 words, over the 15-word cap. Shortened only.

```
original:
  1. Notice how the star trails sweep around a common centre.
  2. Like scenery seeming to move backward as you travel, stars seem to move opposite Earth's turn.
  3. If Earth turned the other way, the stars would seem to move the other way.
  quote: "Our planet turns from west to east. As we turn with it, stars seem to move across the sky in the opposite direction."
proposed:
  1. Notice how the star trails sweep around a common centre.
  2. Like trees seeming to slide backwards from a moving train, stars drift opposite Earth's turn.
  3. If Earth turned the other way, the stars would seem to move the other way.
  quote: "Our planet turns from west to east. As we turn with it, stars seem to move across the sky in the opposite direction."
```

#### rotation.2: A long exposure

> Keep the camera still and leave the shutter open. A longer exposure records more of that apparent motion, so the trails grow longer.
>
> Diagram: Longer arcs trace the stars over time.

**rotation.2.quiz**: Revise (weak). Copied recall: question paraphrases the quoted sentence and asks for it back. Replaced with an inference from two photos to the cause.

```
original:
  Q: If you keep a camera still but leave its shutter open longer, what should happen to star trails?
  - They should stay the same length.
  * They should grow longer.
  - They should become shorter.
  why: A longer exposure records more apparent motion, making the trails longer.
  quote: "A longer exposure records more of that apparent motion, so the trails grow longer."
proposed:
  Q: Two photos show the same stars from the same still camera. One has short trails, the other long trails. What best explains the long trails?
  * The shutter stayed open for longer.
  - The stars moved faster across the sky.
  - The sky was darker when it was taken.
  why: Stars seem to move at a steady pace as Earth turns. A longer exposure records more of that motion, so the trails grow longer.
  quote: "A longer exposure records more of that apparent motion, so the trails grow longer."
```

**rotation.2.explain**: Revise (weak). Step 2 restates the quote; step 3 is its mirror image. Replaced with what each minute adds, and the short-exposure extreme (a dot).

```
original:
  1. Notice how the star arcs trace motion over time.
  2. A longer exposure records more apparent motion than a shorter one.
  3. Shorten the exposure, and the trails grow shorter.
  quote: "A longer exposure records more of that apparent motion, so the trails grow longer."
proposed:
  1. Watch each star's arc lengthen while the shutter stays open.
  2. Each extra minute adds more of the sky's apparent turn to the arc.
  3. Close the shutter after a moment, and each star stays nearly a dot.
  quote: "A longer exposure records more of that apparent motion, so the trails grow longer."
```

#### phases.0: A sunlit sphere

> The Moon reflects sunlight. Except during an eclipse, the Sun lights half of it. Even when we see a thin crescent, the whole Moon is still there.
>
> Diagram: A bright lunar surface gradually narrows to a crescent.

**phases.0.quiz**: Keep. Combines two sentences (whole Moon present; half lit). Distractor A is a good misconception. 'On another clear night' is slightly odd but clear.

**phases.0.explain**: Revise (weak). Step 3 ('During an eclipse, the usual half-lit condition has an exception') is confusing and adds nothing; it pulls in eclipse jargon. Replaced with the lamp-and-ball idea.

```
original:
  1. Watch the bright lunar surface narrow to a crescent.
  2. Like seeing only a slice of a sphere, the crescent isn’t the whole Moon.
  3. During an eclipse, the usual half-lit condition has an exception.
  quote: "Even when we see a thin crescent, the whole Moon is still there."
proposed:
  1. Watch the bright surface narrow to a thin crescent.
  2. The dark part is still Moon; sunlight just is not reaching it.
  3. Like a ball beside one lamp, half stays lit whatever we see.
  quote: "Even when we see a thin crescent, the whole Moon is still there."
```

#### phases.1: Our changing view

> As the Moon orbits Earth, we see the sunlit half from different angles. A sliver appears at first. Later, much more of the bright side faces us.
>
> Diagram: The visible bright area grows from a sliver to almost a full circle.

**phases.1.quiz**: Revise (wrong or ambiguous). Ambiguous and partly wrong: a thin sliver before new Moon gets smaller next, so 'a smaller portion' is also correct in the real sky. Also relies on direction-of-change, which is the next chapter. Replaced with a question on what actually changes (our angle, not the lit half).

```
original:
  Q: As the Moon continues along its orbit after appearing as a thin sliver, what will we likely see next?
  - A smaller portion of its bright side
  - The same thin sliver from every angle
  * A larger portion of its bright side
  why: As the Moon orbits, our viewing angle changes, so more of its sunlit half becomes visible.
  quote: "Later, much more of the bright side faces us."
proposed:
  Q: Over several nights, the Moon's bright part grows from a thin sliver to nearly a full circle. What has changed?
  - The Sun now lights more than half of the Moon.
  * We now see more of the Moon's sunlit half.
  - The Moon itself has grown larger.
  why: The Sun lights half the Moon all along. As the Moon orbits Earth, our viewing angle changes, so more of that sunlit half faces us.
  quote: "As the Moon orbits Earth, we see the sunlit half from different angles."
```

**phases.1.explain**: Revise (weak). Quote is a fragment of the claim; step 3 is a tautology ('if angle changes, area changes'). Missing the key point: the lit half never changes, only our view of it.

```
original:
  1. Notice the bright area grow from a sliver to almost a full circle.
  2. Like turning toward a lit side, more of the Moon’s bright half faces us.
  3. If our viewing angle changes, the visible bright area changes too.
  quote: "Later, much more of the bright side faces us."
proposed:
  1. Watch the bright area grow from a sliver to almost a full circle.
  2. The Sun still lights exactly half. Only our angle of view changes.
  3. Like walking around a lamp-lit ball: its lit half shows more or less.
  quote: "As the Moon orbits Earth, we see the sunlit half from different angles."
```

#### phases.2: Reading the pattern

> When the bright part grows from night to night, we call that waxing. When it shrinks, we call it waning. Compare two nights to tell which way it is changing.
>
> Diagram: The illuminated area shrinks, then starts growing again.

**phases.2.quiz**: Revise (weak). Both distractors are self-contradictory ('waning because growing'), so the answer can be found without the concept. Replaced with a two-night comparison and a real misconception distractor.

```
original:
  Q: On Monday the Moon’s bright part covers 40% of its face; on Tuesday it covers 55%. What is happening?
  * It is waxing because the bright part is growing.
  - It is waning because the bright part is growing.
  - It is waxing because the bright part is shrinking.
  why: The bright part grows from Monday to Tuesday, so it is waxing.
  quote: "When the bright part grows from night to night, we call that waxing."
proposed:
  Q: On Monday the Moon looks half lit. On Thursday it is a thin crescent. What is it doing?
  - Waxing, since crescents come before half Moons.
  - You cannot tell, since a half Moon can wax or wane.
  * Waning, since the bright part shrank between the two nights.
  why: Compare the two nights. The bright part went from half to a thin crescent, so it shrank. A shrinking bright part is waning.
  quote: "When it shrinks, we call it waning."
```

**phases.2.explain**: Revise (weak). Step 3 ('if it kept shrinking it would still be waning') is a tautology. Replaced with why two nights are needed.

```
original:
  1. Watch the illuminated area shrink, then begin growing again.
  2. Shrinking is waning; growing is waxing—the direction matters, not just brightness.
  3. If it kept shrinking instead, it would still be waning.
  quote: "When the bright part grows from night to night, we call that waxing."
proposed:
  1. Watch the bright area shrink, then start growing again.
  2. Shrinking is waning. Growing is waxing. The change gives the name.
  3. A crescent of one size can be either, so compare two nights.
  quote: "When the bright part grows from night to night, we call that waxing."
```

#### eclipse.0: A shadow in space

> Hold a ball in front of a lamp. Light goes past its edges, but the ball blocks a patch behind it. Earth casts a shadow in space in much the same way.
>
> Diagram: A cone of shadow extends behind Earth, away from the Sun.

**eclipse.0.quiz**: Revise (weak). Odd setup ('A moon blocks a lamp's light') and a throwaway distractor ('sideways, parallel'). Replaced with a sunset tree-shadow transfer case.

```
original:
  Q: A moon blocks a lamp’s light. Which way will its shadow extend?
  - Toward the lamp
  * Away from the lamp
  - Sideways, parallel to the light
  why: The shadow forms behind the object blocking the light, on the side away from the lamp.
  quote: "A cone of shadow extends behind Earth, away from the Sun."
proposed:
  Q: At sunset, the Sun is low in the west. Which way does a tall tree's shadow stretch?
  * Towards the east, away from the Sun
  - Towards the west, where the Sun is
  - Straight down, right under the tree
  why: A shadow forms on the side away from the light. With the Sun in the west, the tree blocks light and its shadow stretches east.
  quote: "A cone of shadow extends behind Earth, away from the Sun."
```

**eclipse.0.explain**: Revise (weak). Step 3 ('If Earth moved out of the Sun's path') is physically meaningless and is 16 words. Replaced with: the shadow always falls on the far side.

```
original:
  1. Notice the cone of shadow extending behind Earth, away from the Sun.
  2. Like the ball blocking the lamp, Earth blocks light and leaves a shadow.
  3. If Earth moved out of the Sun’s path, the shadow would no longer form behind it.
  quote: "Earth casts a shadow in space in much the same way."
proposed:
  1. Notice the shadow cone stretching behind Earth, away from the Sun.
  2. Light slips past Earth's edges, but the space behind it gets none.
  3. Move the lamp, and the ball's shadow stays on the far side.
  quote: "Light goes past its edges, but the ball blocks a patch behind it."
```

#### eclipse.1: A lunar eclipse

> When Earth sits between the Sun and Moon, the full Moon can travel through Earth's shadow. That event is a lunar eclipse.
>
> Diagram: A small moon travels through the shadow behind Earth.

**eclipse.1.quiz**: Revise (weak). Near-copy of the narration. Distractor 'the Sun passes through Earth's shadow' is absurd. 'Earth moves between' at a full Moon is muddled. Replaced with reverse inference: eclipse seen, so where is Earth?

```
original:
  Q: During a full Moon, Earth moves between the Sun and Moon. What event could occur?
  - A new Moon, as Earth blocks sunlight from reaching the Moon
  - A solar eclipse, as the Sun passes through Earth’s shadow
  * A lunar eclipse, as the Moon passes through Earth’s shadow
  why: When Earth is between the Sun and Moon, the Moon can travel through Earth’s shadow, causing a lunar eclipse.
  quote: "When Earth sits between the Sun and Moon, the full Moon can travel through Earth's shadow."
proposed:
  Q: A lunar eclipse is happening tonight. Where must Earth be?
  - On the far side of the Moon, away from the Sun
  * Between the Sun and the Moon
  - Off to one side of the Sun and the Moon
  why: A lunar eclipse needs the Moon inside Earth's shadow. That shadow lies behind Earth, away from the Sun, so Earth must sit between them.
  quote: "When Earth sits between the Sun and Moon, the full Moon can travel through Earth's shadow."
```

**eclipse.1.explain**: Revise (weak). Step 2 restates the quote; step 3 is a tautology. US spelling 'traveling'. Replaced with why eclipses come only at full Moon.

```
original:
  1. Notice the Moon traveling through the shadow behind Earth.
  2. Earth between the Sun and Moon lets the Moon pass through Earth's shadow.
  3. Without Earth between them, the Moon would not travel through Earth's shadow.
  quote: "When Earth sits between the Sun and Moon, the full Moon can travel through Earth's shadow."
proposed:
  1. Watch the small Moon slide into the shadow behind Earth.
  2. Earth sits between the Sun and the Moon, blocking the sunlight.
  3. Only a full Moon lies behind Earth, so eclipses come at full Moon.
  quote: "When Earth sits between the Sun and Moon, the full Moon can travel through Earth's shadow."
```

#### eclipse.2: A tilted path

> The Moon's orbit tilts a little. Most months the full Moon passes above or below the shadow. A full Moon alone is not enough for an eclipse.
>
> Diagram: The tilted track passes above the shadow.

**eclipse.2.quiz**: Revise (wrong or ambiguous). Stem gives the answer away ('carries it above Earth's shadow'). Distractor 'An eclipse will occur only if the Moon is new' is arguably true (solar eclipses need a new Moon), so the key is not unique. Replaced with a two-month comparison.

```
original:
  Q: A month has a full Moon, but its orbit still carries it above Earth's shadow. What should you predict?
  - An eclipse will occur only if the Moon is new.
  * No lunar eclipse will occur because the Moon misses the shadow.
  - A lunar eclipse will occur because the Moon is full.
  why: A full Moon is not enough for an eclipse; it must also pass through Earth's shadow.
  quote: "A full Moon alone is not enough for an eclipse."
proposed:
  Q: In May, the full Moon's path crosses Earth's shadow. In June, the full Moon passes just above it. When can a lunar eclipse happen?
  * Only in May, when the Moon enters the shadow
  - In both months, since each has a full Moon
  - Only in June, when the Moon rides higher
  why: A full Moon alone is not enough. The Moon must also pass through Earth's shadow, and that happens only in May.
  quote: "A full Moon alone is not enough for an eclipse."
```

**eclipse.2.explain**: Keep. Matches the diagram (track above shadow); step 3 states the needed second condition.

### Reading maps

#### scale.0: The scale bar

> The little bar at the foot of a map is a ruler. Here, one bar stands for two kilometres on the ground.
>
> Diagram: A scale bar runs from 0 to 2 km.

**scale.0.quiz**: Revise (wrong or ambiguous). Uses multiply-by-bar-count, which the next chapter teaches (future information). Near-duplicate of scale.1.quiz (4 x 3 = 12). Replaced with reading half a bar.

```
original:
  Q: On another map, each full scale-bar length represents 3 kilometres. What ground distance does a route spanning 4 full bar lengths represent?
  * 12 kilometres
  - 7 kilometres
  - 9 kilometres
  why: Each bar length represents 3 kilometres, so 4 lengths represent 4 × 3 = 12 kilometres.
  quote: "Here, one bar stands for two kilometres on the ground."
proposed:
  Q: A map's scale bar is marked 0 to 5 km. A lake on the map is half a bar wide. How wide is the real lake?
  - 5 kilometres
  - 10 kilometres
  * 2.5 kilometres
  why: The scale bar works like a ruler. One full bar stands for 5 kilometres, so half a bar stands for 2.5 kilometres.
  quote: "The little bar at the foot of a map is a ruler."
```

**scale.0.explain**: Revise (weak). Step 3 ('if the bar stood for one kilometre') is a filler counterfactual. Replaced with half a bar = one kilometre, which is how the bar works as a ruler.

```
original:
  1. Look at the scale bar marked from 0 to 2 km.
  2. Like a ruler, its full length represents two kilometres on the ground.
  3. If the bar stood for one kilometre instead, its full length would represent less ground.
  quote: "Here, one bar stands for two kilometres on the ground."
proposed:
  1. Look at the scale bar marked from 0 to 2 km.
  2. Like a ruler, its full length stands for two kilometres on the ground.
  3. So half the bar's length on paper stands for one kilometre.
  quote: "Here, one bar stands for two kilometres on the ground."
```

#### scale.1: Joining lengths

> Lay that bar along the straight road. The road is three bars long. Each bar represents two kilometres, so the road covers six kilometres.
>
> Diagram: Three equal lengths mark a 6 km road.

**scale.1.quiz**: Keep. New numbers, same operation; distractor 7 catches adding instead of multiplying.

**scale.1.explain**: Keep. Matches the three-segment diagram; step 3 is a useful numeric what-if.

#### scale.2: Around a bend

> A path that bends is longer than the straight line between its ends. Follow each stretch with the ruler and add the distances together.
>
> Diagram: A broken path goes farther than a dashed straight shortcut.

**scale.2.quiz**: Revise (weak). Correct option copies the narration ('measure each stretch and add'). Replaced with numbers (3 + 4 versus a 5 km straight line), with distractors for the straight line and for adding all three.

```
original:
  Q: A trail curves between two landmarks. What is the best way to estimate its length?
  * Measure each stretch along the trail and add them.
  - Measure the straight-line gap between the landmarks.
  - Measure only the longest stretch of the trail.
  why: A bent path is longer than the straight shortcut. Measure along each stretch and add the distances.
  quote: "Follow each stretch with the ruler and add the distances together."
proposed:
  Q: A bent path has two straight stretches of 3 km and 4 km. The straight line between its ends is 5 km. How far will you walk along the path?
  * 7 km
  - 5 km
  - 12 km
  why: Add the stretches you actually walk: 3 + 4 = 7 km. The 5 km straight line is a shortcut the path does not take.
  quote: "Follow each stretch with the ruler and add the distances together."
```

**scale.2.explain**: Keep. Matches the bent-versus-dashed diagram; step 3 gives the equality case.

#### contours.0: Equal height

> Every point along one contour line is at the same height. Walk along the line and you stay level, even as the path bends.
>
> Diagram: One closed contour is traced around a hill.

**contours.0.quiz**: Revise (weak). Narration says 'walk along the line and you stay level'; the quiz asks exactly that. Replaced with two points on one line, with page-position and summit misconceptions as distractors.

```
original:
  Q: A trail follows a contour line around a hill. What should a walker predict about the trail’s height?
  * It stays level as it bends.
  - It rises toward the hilltop.
  - It dips whenever it curves.
  why: Every point on one contour line has the same height, so bending around the hill does not change the trail’s height.
  quote: "Every point along one contour line is at the same height."
proposed:
  Q: Points A and B sit on the same contour line, on opposite sides of a hill. Which point is higher?
  * Neither; both are at the same height
  - The one drawn nearer the top of the page
  - The one closer to the hilltop
  why: Every point along one contour line is at the same height. Where the points sit on the page or around the hill does not change that.
  quote: "Every point along one contour line is at the same height."
```

**contours.0.explain**: Revise (weak). Step 3 ('Leave the contour, and this rule no longer guarantees level ground') is vague filler.

```
original:
  1. Focus on the closed contour traced around the hill.
  2. Like a level path that bends, it keeps your height steady.
  3. Leave the contour, and this rule no longer guarantees level ground.
  quote: "Every point along one contour line is at the same height."
proposed:
  1. Follow the closed contour traced around the hill.
  2. Every point on it is at the same height, however it bends.
  3. So walking along it circles the hill without climbing at all.
  quote: "Every point along one contour line is at the same height."
```

#### contours.1: The interval

> The interval is the height difference between neighbouring lines. Here it is ten metres. Two intervals take you twenty metres higher on the uphill side.
>
> Diagram: The hill has contours marked 20, 30 and 40 metres.

**contours.1.quiz**: Keep. New interval (15 m) and two steps. 45 and 15 are plausible slips.

**contours.1.explain**: Revise (weak). Step 3 is a trivial what-if. Replaced with how to read the interval from neighbouring labels.

```
original:
  1. Notice the hill’s contour labels: 20, 30, and 40 metres.
  2. Each neighbouring line differs by 10 metres, so two intervals mean 20 metres.
  3. With one interval instead of two, the height difference is 10 metres.
  quote: "The interval is the height difference between neighbouring lines."
proposed:
  1. Read the labels on neighbouring lines: 20, 30 and 40 metres.
  2. Subtract neighbouring labels: 30 minus 20 gives a ten-metre interval.
  3. From the 20 line to the 40 line is two intervals: 20 metres up.
  quote: "The interval is the height difference between neighbouring lines."
```

#### contours.2: Choosing a climb

> Close contours mean the height changes over a short distance. That side is steep. For a gentler climb, look for wider gaps on the same map.
>
> Diagram: The contour lines crowd together on the right side of the hill.

**contours.2.quiz**: Keep. Decision with an east/west transfer. Answer is clear.

**contours.2.explain**: Keep. Matches the crowded-right diagram and states the decision.

#### bearing.0: Finding north

> Check the north arrow before you choose a direction. Maps can be rotated, so the top edge need not point north.
>
> Diagram: A north arrow turns with the map.

**bearing.0.quiz**: Revise (wrong or ambiguous). Needs east to be clockwise of north, which the next chapter teaches. Replaced with a question that only needs 'north is where the arrow points'.

```
original:
  Q: On a rotated map, the north arrow points left. A campsite is directly above a cabin on the page. In which compass direction is the campsite from the cabin?
  * East
  - North
  - West
  why: With north pointing left, east points up the page. So the campsite is east of the cabin.
  quote: "Maps can be rotated, so the top edge need not point north."
proposed:
  Q: On a map, the north arrow points to the bottom edge. A well is near the top edge; a temple is near the bottom. Which is farther north?
  - The well, near the top edge
  * The temple, near the bottom edge
  - You cannot tell without a compass
  why: North is wherever the arrow points. Here it points to the bottom edge, so the temple, near the bottom, is farther north.
  quote: "Maps can be rotated, so the top edge need not point north."
```

**bearing.0.explain**: Revise (weak). Step 3 repeats step 2. Rewritten around the diagram's point: the arrow turns with the map, so it stays right.

```
original:
  1. Notice the north arrow turning with the map.
  2. Use the arrow, not the page’s top edge, to find north.
  3. Rotate the map, and the top edge may point elsewhere; check the arrow.
  quote: "Maps can be rotated, so the top edge need not point north."
proposed:
  1. Watch the map turn, and the north arrow turn with it.
  2. The top edge now points elsewhere, but the arrow still marks north.
  3. So read north from the arrow every time, not from the page.
  quote: "Maps can be rotated, so the top edge need not point north."
```

#### bearing.1: Facing east

> On a map with north at the top, east is to the right. Turn the map clockwise by a quarter turn and east points down the page.
>
> Diagram: East moves from the right to the bottom.

**bearing.1.quiz**: Minor fix. Good transfer (anticlockwise). Only change: 'counterclockwise' to Indian English 'anticlockwise'.

```
original:
  Q: A north-up map shows east pointing right. If you turn it counterclockwise by a quarter turn, which way will east point?
  * Up the page
  - Down the page
  - Left across the page
  why: A counterclockwise quarter turn moves the right side to the top, so east points up.
  quote: "Turn the map clockwise by a quarter turn and east points down the page."
proposed:
  Q: A north-up map shows east pointing right. If you turn it anticlockwise by a quarter turn, which way will east point?
  * Up the page
  - Down the page
  - Left across the page
  why: An anticlockwise quarter turn moves the right side to the top, so east points up.
  quote: "Turn the map clockwise by a quarter turn and east points down the page."
```

**bearing.1.explain**: Revise (weak). Step 3 repeats the quote. Replaced with: every direction turns together.

```
original:
  1. Notice east moves from the right side to the bottom.
  2. A clockwise quarter turn moves the right side down.
  3. Turn the map a quarter turn clockwise, and east points down.
  quote: "Turn the map clockwise by a quarter turn and east points down the page."
proposed:
  1. Watch east move from the right edge to the bottom.
  2. A clockwise quarter turn carries the right side down to the bottom.
  3. Every direction turns too: north, once at the top, now points right.
  quote: "Turn the map clockwise by a quarter turn and east points down the page."
```

#### bearing.2: Matching landmarks

> Find two places you can see, then turn the map until the line between them points the same way as it does on the ground.
>
> Diagram: A path between two landmarks lines up with a reference line.

**bearing.2.quiz**: Revise (weak). Correct option is the longest and copies the narration. Replaced with a concrete tower-ahead/bridge-behind case that needs the rule.

```
original:
  Q: On a trail, you can see a tower and a bridge. How should you turn your map to orient it?
  - Rotate it until the trail points toward the top of the page.
  * Rotate it until the line between the tower and bridge matches their direction on the ground.
  - Keep it north-up and turn yourself until the landmarks line up.
  why: The line between two visible landmarks gives a direction to match. Turn the map until that line points the same way on the map and on the ground.
  quote: "turn the map until the line between them points the same way as it does on the ground."
proposed:
  Q: A tower is straight ahead of you and a bridge is straight behind you. On your map, the bridge is above the tower. Where should the map's top edge face?
  - Ahead of you, towards the tower
  * Behind you, towards the bridge
  - To your right, across the path
  why: On the ground, the line from tower to bridge points behind you. On the map it points up the page. So turn the top edge to face behind you.
  quote: "turn the map until the line between them points the same way as it does on the ground."
```

**bearing.2.explain**: Revise (weak). Step 3 is a tautology and 17 words. Replaced with the payoff: once one line matches, every direction does.

```
original:
  1. Look at the path connecting the two landmarks and its matching reference line.
  2. Like two arrows, they point the same way when the map is turned correctly.
  3. Turn the map differently, and the path no longer points the same way as on the ground.
  quote: "turn the map until the line between them points the same way as it does on the ground."
proposed:
  1. Look at the line joining the two landmarks on the map.
  2. Turn the map until that line matches the reference line.
  3. Now every direction on the map matches the ground, not just this one.
  quote: "turn the map until the line between them points the same way as it does on the ground."
```

### Light and colour

#### mirror.0: The normal

> Draw a line straight out from the mirror, at a right angle to its surface. That guide is called the normal.
>
> Diagram: A dashed line meets the horizontal mirror at a right angle.

**mirror.0.quiz**: Revise (wrong or ambiguous). Uses 'angle of incidence' and measuring from the normal, which are not taught until mirror.1. Replaced with finding the normal of an upright wall mirror.

```
original:
  Q: A ray hits a flat mirror. Which guide should you draw to measure its angle of incidence?
  - A line along the mirror’s surface
  - A line slanting toward the ray
  * A line at a right angle to the mirror
  why: The normal is perpendicular to the mirror, so it gives the reference line for measuring the ray’s angle.
  quote: "Draw a line straight out from the mirror, at a right angle to its surface."
proposed:
  Q: A mirror hangs flat on an upright wall. Which line is its normal?
  - A line running straight up the wall
  * A level line pointing straight out from the wall
  - A line slanting down to the floor
  why: The normal is at a right angle to the mirror's surface. On an upright wall, that line points straight out, level with the floor.
  quote: "Draw a line straight out from the mirror, at a right angle to its surface."
```

**mirror.0.explain**: Revise (weak). Step 3 ('Tilt the guide, and it no longer shows the normal') is a tautology. Replaced with: the normal tilts with the mirror.

```
original:
  1. Focus on the dashed line where it meets the mirror.
  2. It meets at a right angle, like a square corner against the mirror.
  3. Tilt the guide, and it no longer shows the normal.
  quote: "That guide is called the normal."
proposed:
  1. Focus on the dashed line where it meets the mirror.
  2. It meets the mirror at a right angle, like a square corner.
  3. Tilt the mirror, and its normal tilts too, staying square to it.
  quote: "Draw a line straight out from the mirror, at a right angle to its surface."
```

#### mirror.1: Equal angles

> Measure each ray from the normal. A ray that arrives thirty degrees from the normal leaves thirty degrees from it on the other side.
>
> Diagram: The incoming and reflected rays make matching angles.

**mirror.1.quiz**: Keep. New angle (24 degrees); distractors test 'from the surface' and doubling.

**mirror.1.explain**: Keep. Matches the matching-angles diagram; step 3 previews the next chapter without claiming more.

#### mirror.2: Changing the angle

> Move the incoming ray closer to the normal. The reflected ray moves closer too. The two angles still match.
>
> Diagram: Two rays pivot symmetrically towards the guide.

**mirror.2.quiz**: Revise (weak). Correct option is longest and parrots 'the two angles still match'. Replaced with numbers (50 to 20 degrees).

```
original:
  Q: A light ray is turned closer to the normal. What should happen to its reflected ray?
  - It turns farther from the normal, while the angles become different.
  - It stays in place, while the incoming angle gets smaller.
  * It turns closer to the normal, and the two angles still match.
  why: The reflected ray also moves closer to the normal, and the incoming and reflected angles remain equal.
  quote: "The two angles still match."
proposed:
  Q: A ray strikes a mirror 50° from the normal. You move it to 20° from the normal. Where does the reflected ray go?
  - It stays at 50° from the normal.
  - It moves out to 80° from the normal.
  * It moves in to 20° from the normal.
  why: The two angles always match. As the incoming ray moves closer to the normal, the reflected ray follows, to 20° on the other side.
  quote: "The two angles still match."
```

**mirror.2.explain**: Revise (weak). Step 3 copies the narration. Replaced with the zero-angle extreme. Quote is a 5-word complete sentence.

```
original:
  1. Notice the two rays pivot symmetrically toward the guide.
  2. Like matching sides, both angles stay equal.
  3. Move the incoming ray closer to the normal, and the reflected ray moves closer too.
  quote: "The two angles still match."
proposed:
  1. Watch both rays swing towards the guide line together.
  2. Whatever the incoming angle, the reflected angle copies it.
  3. Send a ray straight along the normal, and it bounces straight back.
  quote: "The two angles still match."
```

#### prism.0: Changing direction

> A light ray entering glass at a slant can change direction. This bending at a boundary is called refraction.
>
> Diagram: A ray changes direction as it enters the triangular glass.

**prism.0.quiz**: Revise (weak). Fair transfer to water, but 'Stop before it enters the water' is a throwaway. Replaced with a torch-into-pond case and an 'only glass bends light' misconception.

```
original:
  Q: A light ray enters water from air at a slant. What should you predict it may do at the boundary?
  * Change direction as it enters the water
  - Stop before it enters the water
  - Keep the same direction through the boundary
  why: A slanted ray can bend when it crosses a boundary, so it may change direction.
  quote: "This bending at a boundary is called refraction."
proposed:
  Q: A torch beam shines into a pond at a slant. What should you predict at the water's surface?
  * It changes direction as it enters the water.
  - It goes straight on, since only glass bends light.
  - It bends only after reaching the bottom.
  why: A slanted ray can change direction where it crosses a boundary, like air into water. That bending is refraction.
  quote: "This bending at a boundary is called refraction."
```

**prism.0.explain**: Revise (weak). Step 3 ('If its direction stayed straight, it would not show this bending') is a tautology. Replaced with the straight-on case.

```
original:
  1. Notice the ray changes direction as it enters the triangular glass.
  2. Unlike a straight path, the ray bends at the glass boundary.
  3. If its direction stayed straight, it would not show this bending.
  quote: "This bending at a boundary is called refraction."
proposed:
  1. Watch the ray change direction just as it enters the glass.
  2. The turn happens at the boundary, where air meets glass.
  3. Send the ray in straight-on instead, and it passes without turning.
  quote: "A light ray entering glass at a slant can change direction."
```

#### prism.1: A mixture of colours

> White light contains many wavelengths. In an ordinary glass prism, violet light bends more than red light. The colours spread apart.
>
> Diagram: A narrow white beam fans out into a band from red to violet.

**prism.1.quiz**: Revise (wrong or ambiguous). Copied recall: the question is the quoted sentence turned around. Replaced with a prediction (which colour stays nearest the original path).

```
original:
  Q: A white beam passes through an ordinary glass prism. Which colour will bend more?
  - Red, because it bends more than violet.
  - Red and violet, because they bend equally.
  * Violet, because it bends more than red.
  why: Violet bends more than red in an ordinary glass prism, so it will bend more as the white beam spreads into colours.
  quote: "In an ordinary glass prism, violet light bends more than red light."
proposed:
  Q: White light passes through an ordinary glass prism. Which colour ends up closest to the beam's original, unbent path?
  - Violet, since it bends the most
  - Every colour equally, since all bend alike
  * Red, since it bends the least
  why: In ordinary glass, violet bends more than red. So red is turned the least and stays nearest the beam's original direction.
  quote: "In an ordinary glass prism, violet light bends more than red light."
```

**prism.1.explain**: Keep. Matches the fan diagram; step 3 counterfactual is a real insight.

#### prism.2: One wavelength

> Now send in a beam with just one wavelength. It still bends, but there are no other colours to separate into a rainbow.
>
> Diagram: One red ray leaves the prism.

**prism.2.quiz**: Revise (weak). Near-copy of the narration. Replaced with a single-wavelength green beam case.

```
original:
  Q: A beam with one wavelength passes through a prism. What should you expect?
  - It splits into several colours inside the prism.
  - It stays straight because it has one wavelength.
  * It bends without spreading into a rainbow.
  why: A single wavelength still bends, but there are no other colours to separate into a rainbow.
  quote: "It still bends, but there are no other colours to separate into a rainbow."
proposed:
  Q: A pure green beam with just one wavelength enters a prism at a slant. What comes out?
  * A green beam bent to a new direction
  - A green beam in its original direction
  - A small rainbow of colours
  why: A single wavelength still bends at the glass. With no other colours mixed in, there is nothing to spread into a rainbow.
  quote: "It still bends, but there are no other colours to separate into a rainbow."
```

**prism.2.explain**: Keep. Matches the single red ray; insight that splitting needs a mixture.

#### mixing.0: Adding light

> Shine a red lamp and a green lamp on a white wall. Where the beams overlap, the extra light can make the patch look yellow.
>
> Diagram: The overlapping area of red and green light appears yellow.

**mixing.0.quiz**: Revise (wrong or ambiguous). Pure recall: same colours as the narration, answer 'yellow'. US spelling 'color'. Replaced with reverse inference (yellow patch, which lamps?).

```
original:
  Q: On a white screen, red and green spotlights overlap. What color is the overlapping patch likely to look?
  - Red
  - Blue
  * Yellow
  why: Overlapping red and green light adds together, making the patch look yellow.
  quote: "Where the beams overlap, the extra light can make the patch look yellow."
proposed:
  Q: A patch on a white wall looks yellow, though no yellow lamp is on. Which two lamps could be lighting it?
  - A red lamp and a blue lamp
  - A green lamp and a blue lamp
  * A red lamp and a green lamp
  why: Where red and green light overlap, the extra light can make a patch look yellow. So a red and a green lamp fit.
  quote: "Where the beams overlap, the extra light can make the patch look yellow."
```

**mixing.0.explain**: Revise (weak). Step 2 is circular ('adding coloured lights... makes yellow'). US spelling 'colored'.

```
original:
  1. Focus on the patch where the red and green beams overlap.
  2. Like adding colored lights together, extra light makes the patch look yellow.
  3. Without the green beam, the patch would no longer look yellow.
  quote: "Where the beams overlap, the extra light can make the patch look yellow."
proposed:
  1. Focus on the patch where the red and green beams overlap.
  2. That patch gets light from both lamps, so it looks yellow.
  3. Switch off the green lamp, and the patch turns plain red.
  quote: "Where the beams overlap, the extra light can make the patch look yellow."
```

#### mixing.1: Making white

> Add blue light. With the right balance of red, green and blue, the centre looks white. A screen makes colours by combining light this way.
>
> Diagram: All three beams meet in a white centre.

**mixing.1.quiz**: Revise (wrong or ambiguous). Pure recall with throwaway distractors 'Red' and 'Blue'. Replaced with a phone-screen case and a red+green (yellow) distractor.

```
original:
  Q: A display combines red, green, and blue light in the right balance. What will their overlap look like?
  - Red
  * White
  - Blue
  why: Balanced red, green, and blue light combine to make white.
  quote: "With the right balance of red, green and blue, the centre looks white."
proposed:
  Q: A phone screen shows a plain white page. Which light is it most likely giving out?
  * Red, green and blue light, balanced
  - Red and green light, balanced
  - Only white light from white lamps
  why: A screen makes colours by combining light. With the right balance of red, green and blue, it looks white. Red and green alone look yellow.
  quote: "A screen makes colours by combining light this way."
```

**mixing.1.explain**: Revise (weak). Step 2 is circular ('like mixing colours of light'). Replaced with the screen link from the narration.

```
original:
  1. Notice where all three beams meet: their centre looks white.
  2. Balanced red, green and blue light combine to make white, like mixing colours of light.
  3. If one beam’s balance changes, the centre may no longer look white.
  quote: "With the right balance of red, green and blue, the centre looks white."
proposed:
  1. Notice the white centre where all three beams meet.
  2. Screens use this: balanced red, green and blue light looks white.
  3. Dim one beam, and the centre takes on a tint instead of white.
  quote: "With the right balance of red, green and blue, the centre looks white."
```

#### mixing.2: Removing a beam

> Switch the red lamp off. The remaining green and blue overlap to make cyan. You can predict the result by checking which lights remain.
>
> Diagram: The red circle fades and the overlap becomes cyan.

**mixing.2.quiz**: Revise (wrong or ambiguous). 'Three colored beams' never says which colours, so the answer is underdetermined. Recall of the narration. 'Magenta' is untaught. US spelling. Replaced with switching off blue instead.

```
original:
  Q: Three colored beams overlap. If the red beam is switched off, what color will the remaining overlap be?
  - Magenta
  * Cyan
  - Yellow
  why: With red off, green and blue remain, and their overlap makes cyan.
  quote: "The remaining green and blue overlap to make cyan."
proposed:
  Q: Red, green and blue lamps make a white centre. You switch off the blue lamp. What colour is the centre now?
  - Cyan
  * Yellow
  - White
  why: Check which lights remain: red and green. Their overlap looks yellow, so the centre turns yellow.
  quote: "You can predict the result by checking which lights remain."
```

**mixing.2.explain**: Revise (weak). Step 3 repeats step 2. Replaced with the method applied to a different lamp.

```
original:
  1. Watch the red circle fade away.
  2. With red gone, the green and blue overlap makes cyan.
  3. Switching off red leaves cyan at the overlap.
  quote: "The remaining green and blue overlap to make cyan."
proposed:
  1. Watch the red circle fade until only green and blue overlap.
  2. The centre loses its red light, so white turns to cyan.
  3. Switch off blue instead, and red with green gives yellow.
  quote: "The remaining green and blue overlap to make cyan."
```

### Better photographs

#### shutter.0: The shutter

> A camera collects light for a stretch of time. The longer the shutter stays open, the more light reaches the sensor under the same conditions.
>
> Diagram: A shutter opens to reveal a bright circle.

**shutter.0.quiz**: Revise (weak). 'Doubled' adds little; it is the rule read back. Replaced with a dim-room decision.

```
original:
  Q: Under the same lighting, what would happen if you doubled the time a camera’s shutter stays open?
  - Less light would reach the sensor.
  - The amount of light would stay the same.
  * More light would reach the sensor.
  why: A longer open time lets more light reach the sensor when conditions are unchanged.
  quote: "The longer the shutter stays open, the more light reaches the sensor under the same conditions."
proposed:
  Q: A photo of a dim room comes out too dark. You cannot add any lights. What shutter change should help?
  * Keep the shutter open longer
  - Close the shutter sooner
  - Keep the same shutter time
  why: Under the same lighting, the longer the shutter stays open, the more light reaches the sensor, so the photo gets brighter.
  quote: "The longer the shutter stays open, the more light reaches the sensor under the same conditions."
```

**shutter.0.explain**: Revise (weak). Step 3 is the inverse of step 2. Replaced with the dim-light use.

```
original:
  1. Notice the bright circle revealed as the shutter opens.
  2. Like holding a door open, more time lets more light reach the sensor.
  3. Close the shutter sooner, and less light reaches the sensor.
  quote: "The longer the shutter stays open, the more light reaches the sensor under the same conditions."
proposed:
  1. Notice the bright circle as the shutter opens.
  2. Like a door held open longer, more time lets in more light.
  3. So in dim light, keep it open longer to gather enough.
  quote: "The longer the shutter stays open, the more light reaches the sensor under the same conditions."
```

#### shutter.1: Motion blur

> A moving object travels farther while a long exposure is being taken. Its image spreads along that path, making a blur.
>
> Diagram: A moving point leaves a streak.

**shutter.1.quiz**: Keep. Good transfer: equal exposures, different speeds.

**shutter.1.explain**: Keep. Matches the streak diagram; steps add the shorter-exposure comparison.

#### shutter.2: Freezing motion

> Shorten the exposure and the object has less time to move. Its outline looks sharper, but you may need more light.
>
> Diagram: The streak shortens to a single dot.

**shutter.2.quiz**: Revise (wrong or ambiguous). Two options make the cyclist sharper ('shorter exposure and provide less light' also reduces blur), so the key is not unique. Replaced with the follow-on question about light.

```
original:
  Q: A moving cyclist looks blurred in a photo. What change is most likely to make the cyclist look sharper?
  - Use a longer exposure and provide more light.
  - Use a shorter exposure and provide less light.
  * Use a shorter exposure and provide more light.
  why: A shorter exposure gives the cyclist less time to move, reducing blur. You may need more light to compensate.
  quote: "Shorten the exposure and the object has less time to move."
proposed:
  Q: Your photo of a cyclist is blurred, so you shorten the exposure. What else might you need?
  * More light, as less reaches the sensor
  - Less light, as the picture gets too bright
  - Nothing, as exposure time does not change brightness
  why: A shorter exposure gives the cyclist less time to move, so the outline sharpens. But less light reaches the sensor, so you may need more light.
  quote: "Its outline looks sharper, but you may need more light."
```

**shutter.2.explain**: Revise (weak). Step 3 is the inverse of step 2. Replaced with the light trade-off from the narration.

```
original:
  1. Notice how the streak shortens to a single dot.
  2. A shorter exposure gives motion less time to blur the outline.
  3. Lengthen exposure, and the moving object can leave a longer streak.
  quote: "Shorten the exposure and the object has less time to move."
proposed:
  1. Watch the streak shrink to a single dot.
  2. Less time open means less distance moved, so the outline sharpens.
  3. The catch: less time also means less light, so it may darken.
  quote: "Shorten the exposure and the object has less time to move."
```

#### aperture.0: A wider opening

> Inside a lens, a set of blades makes an opening called the aperture. A wider opening lets more light through in the same time.
>
> Diagram: The blades open and the bright centre grows.

**aperture.0.quiz**: Revise (weak). Reads the rule back; 'Keep the aperture unchanged' is a throwaway. Replaced with a decision under a fixed short exposure.

```
original:
  Q: A photographer keeps the lighting and exposure time the same but wants more light to enter the camera. What should they do?
  - Use a narrower aperture opening.
  * Use a wider aperture opening.
  - Keep the aperture opening unchanged.
  why: A wider opening lets more light through in the same time, so widening the aperture increases the light entering the camera.
  quote: "A wider opening lets more light through in the same time."
proposed:
  Q: Indoors, your photo is too dark. You must keep the short exposure to avoid blur. What should you change?
  * Use a wider aperture opening
  - Use a narrower aperture opening
  - Keep the opening and expose longer
  why: A wider opening lets more light through in the same time, so the photo brightens without a longer exposure.
  quote: "A wider opening lets more light through in the same time."
```

**aperture.0.explain**: Revise (weak). Step 2 is the quote verbatim; step 3 its inverse.

```
original:
  1. Watch the blades move apart as the bright centre grows.
  2. A wider opening lets more light through in the same time.
  3. If the opening is narrower, less light passes through in the same time.
  quote: "A wider opening lets more light through in the same time."
proposed:
  1. Watch the blades swing apart as the bright centre grows.
  2. A bigger hole is like a wider window: more light each second.
  3. So a wider opening brightens a photo without a longer wait.
  quote: "A wider opening lets more light through in the same time."
```

#### aperture.1: Reading the number

> The aperture number works like a fraction. On the same lens, f four gives a wider opening than f eight.
>
> Diagram: The circle marked f/4 is wider than the one marked f/8.

**aperture.1.quiz**: Keep. New f-numbers; tests the fraction rule properly.

**aperture.1.explain**: Revise (weak). Step 2 restates the quote; step 3 is its inverse. Never explains why the fraction makes f/4 wider.

```
original:
  1. Look at the wider circle marked f/4.
  2. Like a fraction, f/4 gives a wider opening than f/8 on the same lens.
  3. If the number changes from f/4 to f/8, the opening gets narrower.
  quote: "On the same lens, f four gives a wider opening than f eight."
proposed:
  1. Compare the two circles: f/4 is wider than f/8.
  2. Read f/4 as a quarter and f/8 as an eighth.
  3. A quarter is bigger, so a smaller f-number means a wider opening.
  quote: "The aperture number works like a fraction."
```

#### aperture.2: A trade

> Closing the aperture lets in less light. If the scene stays still, a longer exposure can help you collect the light you lost.
>
> Diagram: The opening shrinks as the exposure time increases.

**aperture.2.quiz**: Minor fix. Good decision. 'Keep the exposure time unchanged' was a throwaway; swapped for a plausible wrong action.

```
original:
  Q: You narrow the aperture for a still scene and the image gets darker. What change could help recover the lost light?
  - Keep the exposure time unchanged.
  - Use a shorter exposure time.
  * Use a longer exposure time.
  why: A longer exposure collects more light, which can offset the smaller aperture when the scene stays still.
  quote: "If the scene stays still, a longer exposure can help you collect the light you lost."
proposed:
  Q: You narrow the aperture for a still scene and the image gets darker. What change could help recover the lost light?
  - Narrow the aperture a little more
  - Use a shorter exposure time
  * Use a longer exposure time
  why: A longer exposure collects more light, which can offset the smaller aperture when the scene stays still.
  quote: "If the scene stays still, a longer exposure can help you collect the light you lost."
```

**aperture.2.explain**: Revise (weak). Step 2 is 18 words; step 3 ('If the opening doesn't shrink, you haven't lost that light') is a tautology.

```
original:
  1. Notice the opening shrinks as the exposure time increases.
  2. A smaller opening admits less light; a longer exposure can collect it back when the scene stays still.
  3. If the opening doesn’t shrink, you haven’t lost that light through closing it.
  quote: "If the scene stays still, a longer exposure can help you collect the light you lost."
proposed:
  1. Watch the opening shrink while the exposure time grows.
  2. Less light each second, but more seconds: the total can match.
  3. If something moves, though, the longer exposure may blur it.
  quote: "If the scene stays still, a longer exposure can help you collect the light you lost."
```

#### framing.0: Direction

> Look at the direction a subject faces. Your eyes often follow that direction across the picture.
>
> Diagram: An arrow points right from a moving subject.

**framing.0.quiz**: Revise (weak). Mirror image of the narration; 'Back toward the person' is a throwaway. Replaced with a person looking at a kite.

```
original:
  Q: A person in a photo faces left. Where are viewers’ eyes likely to move across the picture?
  - Toward the right
  - Back toward the person
  * Toward the left
  why: Viewers often follow the direction a subject faces, so their eyes are likely to move left.
  quote: "Your eyes often follow that direction across the picture."
proposed:
  Q: A photo shows a person at the right edge, looking left at a kite. Where will viewers' eyes likely travel?
  - Off the right edge of the photo
  * Across the photo towards the kite
  - Straight up to the top edge
  why: Eyes often follow the direction a subject faces. The person looks left, so viewers' eyes travel left, across to the kite.
  quote: "Your eyes often follow that direction across the picture."
```

**framing.0.explain**: Keep. Matches the arrow diagram; pointing-finger comparison works.

#### framing.1: Lead room

> Leave some space in front of a subject that is moving. That empty space is called lead room. It gives us a sense of where the subject can go.
>
> Diagram: A subject on the left has open space to its right.

**framing.1.quiz**: Keep. Transfer to a cyclist; one clear answer.

**framing.1.explain**: Minor fix. Step 2 ('more room to move than space behind would') is vague. Now names lead room.

```
original:
  1. Notice the subject on the left, with open space to its right.
  2. That space ahead gives more room to move than space behind would.
  3. If it moved left, lead room would be on its left.
  quote: "Leave some space in front of a subject that is moving."
proposed:
  1. Notice the subject on the left, with open space to its right.
  2. That space ahead, called lead room, shows where it can go.
  3. If it moved left, lead room would be on its left.
  quote: "Leave some space in front of a subject that is moving."
```

#### framing.2: A tighter crop

> Cut that space away and the same subject can feel close to leaving the frame. That tension can be useful if it fits the story.
>
> Diagram: The right edge moves closer to the subject.

**framing.2.quiz**: Revise (weak). 'Space beside the subject' drifts from lead room; distractor 'will necessarily feel calmer' gives itself away. Replaced with a chase-photo crop decision tied to the story.

```
original:
  Q: A portrait has extra space beside the subject. If you crop that space away, what effect might the image have?
  - The subject may seem farther from the frame's edge.
  * The subject may feel closer to leaving the frame.
  - The image will necessarily feel calmer.
  why: Removing space can make the subject feel close to leaving the frame, adding tension when it suits the story.
  quote: "Cut that space away and the same subject can feel close to leaving the frame."
proposed:
  Q: A runner races towards the right edge in a chase photo. You want the picture to feel tense. How should you crop?
  - Leave wide space in front of the runner
  * Crop close in front of the runner
  - Place the runner in the exact centre
  why: Cutting away the space in front makes the runner feel close to leaving the frame. That tension suits a chase.
  quote: "That tension can be useful if it fits the story."
```

**framing.2.explain**: Keep. Matches the moving edge; step 3 shows the reverse.

### Weather patterns

#### winds.0: Wind names

> We name a wind for the direction it comes from. A north wind comes from the north and heads south.
>
> Diagram: An arrow runs from north to south.

**winds.0.quiz**: Keep. Transfer to an east wind; 'toward' is acceptable in Indian English.

**winds.0.explain**: Keep. Matches the arrow; step 3 reverses it correctly.

#### winds.1: A flag

> The free end of a flag moves downwind. A flag streaming east tells you the air is arriving from the west.
>
> Diagram: A flag streams towards the east.

**winds.1.quiz**: Keep. Transfer to a north-streaming flag; one correct answer.

**winds.1.explain**: Keep. Matches the flag; step 3 reverses correctly.

#### winds.2: A map arrow

> Check the map key. If an arrow shows where air is going, trace backwards along it to find the direction the wind comes from.
>
> Diagram: An eastward arrow is traced back to the west.

**winds.2.quiz**: Minor fix. Did not say the key shows where air is going, which the narration makes a condition. Stem now states it.

```
original:
  Q: On a map, an arrow points south. From which direction does the wind come?
  - From the east
  * From the north
  - From the south
  why: Trace backward along the arrow to find where the wind comes from. The southward arrow points back north.
  quote: "If an arrow shows where air is going, trace backwards along it to find the direction the wind comes from."
proposed:
  Q: A map key says arrows show where air is going. One arrow points south. Where does that wind come from?
  - From the east
  * From the north
  - From the south
  why: Trace backwards along the arrow to find where the wind comes from. A southward arrow traces back to the north.
  quote: "If an arrow shows where air is going, trace backwards along it to find the direction the wind comes from."
```

**winds.2.explain**: Keep. Matches the traced-back arrow; step 3 reverses correctly.

#### clouds.0: Rising air

> A warm pocket of air can rise. As it rises into lower pressure it expands and cools.
>
> Diagram: A growing pocket rises away from the ground.

**clouds.0.quiz**: Revise (wrong or ambiguous). Pure recall: the stem is the quoted sentence and the key copies it. Replaced with a rising-air case in everyday words.

```
original:
  Q: A warm air pocket rises into lower pressure. What happens to it?
  - It stays the same size and temperature.
  - It contracts and warms.
  * It expands and cools.
  why: As rising air enters lower pressure, it expands and cools.
  quote: "As it rises into lower pressure it expands and cools."
proposed:
  Q: Sun-warmed air rises from a field and climbs high above it. What happens to that air as it climbs?
  * It spreads out and cools down
  - It is squeezed smaller and warms up
  - It keeps the same size and warmth
  why: Higher up the pressure is lower, so rising air expands. As it expands, it cools.
  quote: "As it rises into lower pressure it expands and cools."
```

**clouds.0.explain**: Revise (weak). Step 2 restates the quote; step 3 is filler. Replaced with why higher means lower pressure and cooling.

```
original:
  1. Notice the pocket growing as it rises away from the ground.
  2. As pressure gets lower, the rising pocket expands and cools.
  3. If it stays near the ground, it does not enter lower pressure.
  quote: "As it rises into lower pressure it expands and cools."
proposed:
  1. Watch the warm pocket swell as it rises from the ground.
  2. Higher up, the pressure is lower, so the pocket expands.
  3. Expanding makes it cool, so rising air gets colder.
  quote: "As it rises into lower pressure it expands and cools."
```

#### clouds.1: Droplets

> Cool moist air enough and some water vapour turns into tiny liquid droplets. This change is called condensation.
>
> Diagram: Small droplets gather as the air rises.

**clouds.1.quiz**: Revise (weak). Recall; 'turn into ice crystals immediately' is a muddled distractor (ice can form in cold clouds). Replaced with a cold-glass condensation case.

```
original:
  Q: Moist air cools as it rises. What is most likely to happen to some of its water vapour?
  - It will become warmer and expand.
  * It will turn into tiny liquid droplets.
  - It will turn into ice crystals immediately.
  why: Cooling moist air can turn water vapour into tiny liquid droplets; this change is condensation.
  quote: "Cool moist air enough and some water vapour turns into tiny liquid droplets."
proposed:
  Q: A glass of ice-cold water sits in a humid room. Tiny drops form on its outside. Where did they come from?
  * Water vapour in the air, cooled by the glass
  - Water seeping out through the glass
  - Ice melting on the outside of the glass
  why: Air touching the cold glass cools. Cool moist air enough and some of its water vapour turns into tiny liquid droplets: condensation.
  quote: "Cool moist air enough and some water vapour turns into tiny liquid droplets."
```

**clouds.1.explain**: Revise (weak). Step 2 is awkward ('unlike vapour remaining in the air').

```
original:
  1. Notice the small droplets gathering as the air rises.
  2. Cooling changes water vapour into liquid droplets, unlike vapour remaining in the air.
  3. Without enough cooling, the vapour would not turn into droplets.
  quote: "Cool moist air enough and some water vapour turns into tiny liquid droplets."
proposed:
  1. Notice the small droplets gathering as the air rises.
  2. Cooled enough, some invisible vapour turns to liquid: condensation.
  3. Without enough cooling, the vapour stays a gas and no droplets form.
  quote: "Cool moist air enough and some water vapour turns into tiny liquid droplets."
```

#### clouds.2: Seeing a cloud

> Water vapour itself is invisible. The tiny droplets scatter sunlight, so together they make a cloud you can see.
>
> Diagram: Many droplets form a bright cloud.

**clouds.2.quiz**: Revise (weak). Unphysical premise ('droplets stopped scattering sunlight') and a silly distractor ('droplets would turn into sunlight'). Replaced with a humid clear-sky case.

```
original:
  Q: If the tiny droplets in a cloud stopped scattering sunlight, what would you expect?
  * The cloud would be harder to see.
  - The droplets would turn into sunlight.
  - The water vapour would become visible.
  why: The droplets scatter sunlight, making the cloud visible. Without that scattering, the cloud would be harder to see.
  quote: "The tiny droplets scatter sunlight, so together they make a cloud you can see."
proposed:
  Q: On a humid day, the air holds plenty of water vapour, yet the sky is clear. Why is there no cloud?
  - Bright sunlight hides the vapour from view
  - Clouds only form when rain is falling
  * Water vapour is invisible until droplets form
  why: Water vapour itself is invisible. A cloud appears only when tiny droplets form and scatter sunlight.
  quote: "The tiny droplets scatter sunlight, so together they make a cloud you can see."
```

**clouds.2.explain**: Keep. Matches the droplet diagram; step 3 links back to invisible vapour.

#### rain.0: The uphill side

> Wind pushes moist air up a mountain. The air cools as it rises and droplets can form on the side facing the wind.
>
> Diagram: Air rises up the left side of a ridge.

**rain.0.quiz**: Keep. Transfer to an east-facing slope; clear key.

**rain.0.explain**: Revise (weak). Step 3 ('If the air did not rise, this cooling process would not occur') is filler.

```
original:
  1. Notice the air rising up the ridge’s left side.
  2. As air rises, it cools; that cooling lets droplets form.
  3. If the air did not rise, this cooling process would not occur.
  quote: "The air cools as it rises and droplets can form on the side facing the wind."
proposed:
  1. Notice the air rising up the ridge's left side.
  2. Rising air cools, and cooling lets droplets form.
  3. If the wind blew from the other side, droplets would form there instead.
  quote: "The air cools as it rises and droplets can form on the side facing the wind."
```

#### rain.1: Losing water

> When droplets grow large enough, some water falls as rain. Less moisture travels over the ridge.
>
> Diagram: Rain falls on the windward slope.

**rain.1.quiz**: Revise (weak). Stem gives away the answer and is 28 words. US spelling 'traveling'. Replaced with a two-ridge comparison.

```
original:
  Q: If droplets grow large enough to fall as rain on a mountain's windward slope, what should happen to the moisture traveling over the ridge?
  - More moisture should travel over the ridge.
  * Less moisture should travel over the ridge.
  - The amount traveling over the ridge should stay the same.
  why: When large droplets fall as rain on the windward slope, less moisture remains to travel over the ridge.
  quote: "Less moisture travels over the ridge."
proposed:
  Q: Two ridges face the same moist wind. Much rain falls on the first ridge's wind-facing slope, little on the second's. Which sends drier air over the top?
  * The first ridge, where more rain fell
  - The second ridge, where less rain fell
  - Both equally, since the wind is the same
  why: Rain that falls on the wind-facing slope is water the air loses. More rain there leaves less moisture to travel over the ridge.
  quote: "Less moisture travels over the ridge."
```

**rain.1.explain**: Keep. Matches the windward rain; step 3 counterfactual is sound.

#### rain.2: The rain shadow

> Air descending the far side warms. Clouds are less likely to form there. This drier area is called a rain shadow.
>
> Diagram: Descending air reaches a dry slope on the right.

**rain.2.quiz**: Revise (weak). Reads the rule back; 'No change' is a throwaway. Replaced with a farmer's choice that combines rising, rain and descent.

```
original:
  Q: On the far side of another mountain, air descends. What should you predict about clouds and dryness there?
  * Fewer clouds and a drier slope
  - More clouds and a wetter slope
  - No change in clouds or dryness
  why: Descending air warms, making clouds less likely to form and the area drier.
  quote: "Air descending the far side warms."
proposed:
  Q: Moist wind usually blows from the west across a mountain range. A farmer can buy land on either side. Which side is likely drier?
  - The west side, facing the wind
  - Neither, since the same air crosses both
  * The east side, beyond the ridge
  why: Air rises and loses water as rain on the west side. Descending the east side, it warms, so clouds are less likely: a rain shadow.
  quote: "This drier area is called a rain shadow."
```

**rain.2.explain**: Revise (weak). Step 3 ('this explanation of the rain shadow would not apply') is meta filler; step 2 awkward.

```
original:
  1. Notice the dry slope on the right, where air descends.
  2. Descending air warms; clouds are less likely there than in a cloud-forming area.
  3. If air did not descend, this explanation of the rain shadow would not apply.
  quote: "Clouds are less likely to form there."
proposed:
  1. Follow the air as it sinks down the dry right-hand slope.
  2. Sinking air warms, so clouds are less likely to form there.
  3. Having dropped rain on the way up, it leaves a dry rain shadow.
  quote: "Air descending the far side warms."
```

### Reading charts

#### baseline.0: Bar length

> We compare bars by their lengths. Start both bars at zero, and a bar for twenty is twice the height of a bar for ten.
>
> Diagram: The two bars rise from zero to 10 and 20.

**baseline.0.quiz**: Keep. Simple but correct application of twice-from-zero.

**baseline.0.explain**: Revise (weak). Step 3 ('If 20 were 10, the bars would be the same height') is trivial. Replaced with the zero-start condition.

```
original:
  1. Notice both bars rise from zero.
  2. The bar for 20 is twice as high as the bar for 10.
  3. If 20 were 10, the bars would be the same height.
  quote: "a bar for twenty is twice the height of a bar for ten."
proposed:
  1. Notice both bars start from the same zero line.
  2. From zero, length matches value, so the 20 bar is twice the 10.
  3. Lengths compare fairly only when both bars share that zero start.
  quote: "Start both bars at zero, and a bar for twenty is twice the height of a bar for ten."
```

#### baseline.1: A cropped axis

> Now compare ninety and a hundred. Start the bars at eighty. The visible lengths become ten and twenty, so the taller bar looks twice as long.
>
> Diagram: The cropped axis starts at 80 under bars labelled 90 and 100.

**baseline.1.quiz**: Revise (wrong or ambiguous). Two true options: 'The 60 bar looks twice as long because the bars start at 40' is also correct. Replaced with a yes/no on whether 60 is twice 50.

```
original:
  Q: A bar chart starts at 40 and shows bars for 50 and 60. What should you conclude about their apparent lengths?
  - The bars look equally long because both values are above 40.
  * The 60 bar looks twice as long, but the values differ by only 20%.
  - The 60 bar looks twice as long because the bars start at 40.
  why: From 40, the visible lengths are 10 and 20, so the 60 bar looks twice as long. But 60 is only 20% greater than 50.
  quote: "The visible lengths become ten and twenty, so the taller bar looks twice as long."
proposed:
  Q: A chart's axis starts at 40. Bars show 50 and 60, and the 60 bar looks twice as long. Is 60 twice 50?
  - Yes, since its bar is twice as long
  * No, 60 is only 20% more than 50
  - Yes, since both bars start at one line
  why: From 40, the visible lengths are 10 and 20, so one bar looks twice as long. But 60 is only 10 more than 50, a 20% rise.
  quote: "The visible lengths become ten and twenty, so the taller bar looks twice as long."
```

**baseline.1.explain**: Keep. Matches the cropped axis; step 3 gives the true lengths.

#### baseline.2: Restoring zero

> Move the starting line back to zero. The same numbers now look much closer. Read the axis before you compare the bars.
>
> Diagram: Two bars marked 90 and 100 rise from the same zero line.

**baseline.2.quiz**: Revise (weak). Key is the longest option and wordy ('account for its effect'); one distractor contradicts itself. US 'labeled'. Replaced with a plain 'what to check first'.

```
original:
  Q: A chart shows bars labeled 90 and 100, but its vertical axis starts at 80. What should you do before judging how different the bars are?
  - Compare only the bar heights, since the labels give exact values.
  * Check the axis baseline and account for its effect on the apparent gap.
  - Treat the taller bar as twice as large because it looks higher.
  why: A nonzero baseline can make a small difference look larger. Check the axis before comparing the bars.
  quote: "Read the axis before you compare the bars."
proposed:
  Q: A news chart shows sales of 90 and 100, and the taller bar looks twice as long. What should you check first?
  - Which bar is the brighter colour
  - Whether the bars are equally wide
  * Whether the axis starts at zero
  why: A starting line above zero can make a gap of 10 look huge. Read the axis before you compare the bars.
  quote: "Read the axis before you compare the bars."
```

**baseline.2.explain**: Keep. Matches the restored zero line; step 3 names the risk.

#### rates.0: Count the whole

> Six people finished a walk in one group. Eight finished in another. To compare how often people finished, we also need each group's size.
>
> Diagram: Two bars show 6 and 8 finishers.

**rates.0.quiz**: Keep. Real calculation (6/12 vs 8/20). 'Both totals are even' is weak but harmless.

**rates.0.explain**: Keep. Matches the 6 and 8 bars; step 3 is the right caution.

#### rates.1: Same units

> Six out of ten is sixty percent. Eight out of twenty is forty percent. Rates put these groups on a common scale.
>
> Diagram: The rates are 60 percent and 40 percent.

**rates.1.quiz**: Keep. Asks which comparison is fair with new numbers; the key shows the computed rates.

**rates.1.explain**: Revise (weak). Steps 2 and 3 are trivial (60 > 40; equal if equal). Replaced with what percent means and the count-versus-rate contrast.

```
original:
  1. Notice the rates: 60 percent and 40 percent.
  2. On a common scale, 60 percent is greater than 40 percent.
  3. If the second rate were 60 percent, the rates would match.
  quote: "Rates put these groups on a common scale."
proposed:
  1. Notice the two rates: 60 percent and 40 percent.
  2. Percent means out of a hundred, so both groups share one scale.
  3. Six of ten beats eight of twenty, though eight is the bigger count.
  quote: "Rates put these groups on a common scale."
```

#### rates.2: A reversal

> The second group had more finishers, but the first had a higher finishing rate. Choose the measure that answers your question.
>
> Diagram: The first group has the taller percentage bar.

**rates.2.quiz**: Keep. Decision about which measure answers the question; one clear key.

**rates.2.explain**: Revise (weak). Step 2 is the narration verbatim. Replaced with why the bigger count gave a smaller share.

```
original:
  1. Notice the first group’s percentage bar is taller.
  2. The second group had more finishers, but the first had a higher finishing rate.
  3. Ask who had more finishers, and the answer switches to the second group.
  quote: "The second group had more finishers, but the first had a higher finishing rate."
proposed:
  1. Notice the first group's percentage bar is taller.
  2. The second group was bigger, so its larger count meant a smaller share.
  3. Ask who had more finishers, and the answer switches to the second group.
  quote: "Choose the measure that answers your question."
```

#### trend.0: Following time

> Start on the left and follow the dates. With evenly spaced days, each step to the right covers the same amount of time.
>
> Diagram: Four dates are equally spaced along the horizontal axis.

**trend.0.quiz**: Revise (weak). Arithmetic (2 x 3) without reading a chart. Replaced with reading the step size from dates.

```
original:
  Q: A timeline has evenly spaced dates. If each move right represents 3 days, how much time does two moves right represent?
  - 3 days
  * 6 days
  - 9 days
  why: Each step covers the same amount of time, so two steps represent 2 × 3 = 6 days.
  quote: "With evenly spaced days, each step to the right covers the same amount of time."
proposed:
  Q: A chart's horizontal axis shows 1, 8, 15 and 22 March, evenly spaced. How much time does each step right cover?
  * 7 days
  - 1 day
  - 21 days
  why: The dates rise by 7 each time. With even spacing, every step to the right covers the same 7 days.
  quote: "With evenly spaced days, each step to the right covers the same amount of time."
```

**trend.0.explain**: Revise (weak). Step 3 ('steps would no longer look equal') is a tautology.

```
original:
  1. Notice the four dates spaced evenly along the horizontal axis.
  2. Equal steps to the right each cover the same amount of time.
  3. If the spacing changed, the steps would no longer look equal.
  quote: "With evenly spaced days, each step to the right covers the same amount of time."
proposed:
  1. Notice the four dates sit at equal gaps along the bottom.
  2. Equal gaps mean each step right covers the same number of days.
  3. Check the dates first: uneven gaps would make steps cover different times.
  quote: "With evenly spaced days, each step to the right covers the same amount of time."
```

#### trend.1: Reading a change

> On this chart the line rises from ten to eighteen. The change is eight. Subtract the starting value from the ending value.
>
> Diagram: The line rises from 10 to 18.

**trend.1.quiz**: Keep. New numbers; 22 and -8 catch adding and reversed subtraction.

**trend.1.explain**: Keep. Matches the 10-to-18 line; numeric what-if is useful.

#### trend.2: A temporary dip

> The path dips in the middle. The final point still sits above the starting point. One falling stretch can be part of an overall rise.
>
> Diagram: The final point ends above the first after a dip.

**trend.2.quiz**: Keep. Clear transfer; one key.

**trend.2.explain**: Keep. Matches the dip; step 3 gives the contrasting case.

