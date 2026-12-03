# Feature Specification: Gait and contact

**Feature Branch**: `023-gait-and-contact`

**Created**: 2026-12-03

**Status**: Draft

**Input**: User description (owner, 2026-12-03, after 022): "die Bewegungen der Spieler sind immer noch etwas hölzern und wackeln/springen
leicht. Auch die Bewegung über den Platz wirkt teilweise unnatürlich. Man hat den Eindruck, die gleiten über den Boden und bewegen dabei
ihre Beine. Als Mensch federt man immer leicht ab und kommt nur durch seine Schritte vorwärts." Earlier screenshot of the owner: one
player's head inside another player's shoulder.

## Background

Feature 018 made the upper body lively (feints, hip and shoulder drops) and holds planted feet. What still looks wrong is how the body
travels over the pitch. Measured on the demo scene `veo-szene-nah-ki` (25 frames per second, 20 players):

- **Feet that rarely stand**: while a player moves faster than 1.5 m/s, each foot counts as planted only 2–38 % of the time (median
  about 17 %); a jogging person has each foot on the ground about 35–40 % of the time, a walking one about 60 %. The rest of the time
  the foot is not held and travels with the body, and even in the frames counted as planted it slips 0.10–0.81 m/s (median per player).
  Legs and ground speed are not tied: the body glides while the legs swing.
- **Steps that do not fit the pace**: step rate and stride length disagree with the speed by up to about 40 % for single players.
- **Bounce**: the pelvis does rise and fall with the steps (4–13 cm peak to peak when running faster than 3 m/s, 1.5–4 cm when walking),
  but whether its lowest point falls into the stance is not known while the stance itself is hardly there.
- **Jitter**: RMS of the second difference is 1.58 cm per frame for the path, 3.33 cm for knees and 3.43 cm for hands (demo-scene
  medians; checks.md).
- **Bodies inside each other**: only the centres of two players' pelvises are kept 0.30 m apart. Heads, shoulders, arms and legs of
  players in a duel can still pass into each other.

What is already in place and is extended, not rebuilt: the measurement of how lively the motion is (018), smoothing that trusts good body
readings, joint limits and fixed bone lengths, the lowest body point on the grass, planted feet, a gait pattern for players without body
readings, falling and getting up, the minimum pelvis distance, gap filling (nothing disappears), and the before/after comparison of a
previous motion.

## Clarifications

### Session 2026-12-03

- Q: Should the contact between players (story 3) come before the bounce and steps (story 2)? → A: The owner has no preference; the
  order stays by visible gain: steps and bounce first (every running player), contact second.
- Correction while planning (2026-12-03): the first bounce figure (0–3 cm) measured the lowest foot, not the pelvis above it. Measured
  correctly, the pelvis does bounce; the gliding comes from feet that are planted far too seldom and slip when they are. Background, US1,
  FR-001, FR-007, SC-001 and SC-003 were corrected.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Measure gait and contact (Priority: P1)

The owner runs the existing motion measurement on a scene and also gets, per player and for the whole scene:
- the bounce per step against the pace;
- how far a planted foot slips;
- whether stride length and step rate fit the speed over the ground;
- the frame-to-frame jitter of path and joints;
- where and how deep bodies of different players pass into each other.

With a previous motion kept next to the scene, each number is shown before and after.

**Why this priority**: The gliding and the collisions are seen by eye, but only numbers make a change comparable and show where to look.
They are the baseline for every later story.

**Independent Test**: Run the measurement on the demo scene as it is today. It reproduces the numbers of the background section within
their rounding, lists the moments with the deepest interpenetration with their time in the video, and gives the same result on a second
run.

**Acceptance Scenarios**:

1. **Given** a scene with motion, **When** the measurement runs, **Then** for every player who runs or walks it reports the share of the
   time each foot is planted, the median slip of planted feet, the bounce per step against the pace, and the agreement of stride length
   times step rate with the speed over the ground.
2. **Given** the same scene, **When** the measurement runs, **Then** it reports, for every pair of players that comes close, the deepest
   interpenetration of their bodies, the body parts involved, how many frames it lasts and the video time.
3. **Given** a scene with a previous motion, **When** the measurement runs with the comparison, **Then** each number is shown before and
   after.

---

### User Story 2 - Steps carry the body (Priority: P2)

A running or walking player moves over the pitch through their steps. The body rises and falls with each step, by an amount that follows
the pace (small when walking, larger when running). A runner is lowest when the foot is under the body and highest in the flight; a walker
is highest over the upright supporting leg and lowest when both feet are on the ground. The body travels
forward over the planted foot, and stride length and step rate fit the speed, so legs and ground speed agree: no gliding, no running on
the spot, no moonwalk. Changes of speed happen through the steps.

**Why this priority**: This is the owner's main complaint and the most visible defect of the moving scene.

**Independent Test**: Rebuild the motion of the demo scene. On the comparison page, the owner sees a sprinting, a jogging and a walking
player with the previous motion next to the new one and the video. The measurement shows bounce, slip and agreement inside their targets
(SC-002 to SC-004), and the measured positions are kept within the bound (SC-007).

**Acceptance Scenarios**:

1. **Given** a player running faster than 3 m/s, **When** the scene plays, **Then** the body rises and falls once per step by 4–9 cm,
   lowest while a foot is under the body.
2. **Given** a player walking, **When** the scene plays, **Then** the body rises and falls by 1–4 cm per step, highest over the upright
   supporting leg.
3. **Given** a planted foot, **When** the body moves forward, **Then** the foot stays in its place on the grass until it lifts off and the
   body passes over it.
4. **Given** a player who speeds up or slows down, **When** the scene plays, **Then** the change of speed shows in longer or shorter, faster
   or slower steps, not in a body sliding faster over steady legs.
5. **Given** a player without body readings at that moment (gait pattern), **When** the scene plays, **Then** the same bounce and steps
   apply.
6. **Given** a standing player, **When** the scene plays, **Then** they do not bounce.

---

### User Story 3 - Bodies touch but never pass into each other (Priority: P3)

Players in a duel, a shoulder charge or a crowded moment may touch, but no head, trunk, arm or leg passes into another player's body. The
correction is small and smooth in time: no jump, and nothing that looks pushed.

**Why this priority**: The owner noticed a head inside a shoulder at once; it breaks the picture wherever players come close, but less
often than the gliding, which every running player shows.

**Independent Test**: Rebuild the motion of the demo scene. The measurement shows no interpenetration beyond the tolerance (SC-005). The
owner looks at the moment of the screenshot and the three deepest former interpenetrations on the comparison page.

**Acceptance Scenarios**:

1. **Given** two players whose bodies would overlap, **When** the scene plays, **Then** they touch at most, with no body part inside the
   other body beyond the tolerance.
2. **Given** such a correction, **When** the scene plays frame by frame, **Then** neither player jumps: the correction grows and fades
   over several frames.
3. **Given** a correction, **When** positions are compared with the measured ones, **Then** the shift stays within the bound (SC-007).
4. **Given** a player lying on the ground or getting up next to another one, **When** the scene plays, **Then** the same rule holds.

---

### User Story 4 - Steady motion without losing the quick moves (Priority: P4)

Path and joints no longer shake from frame to frame. The quick real movements stay: feints, a sudden stop, a change of direction, a
shot.

**Why this priority**: The jitter is small but makes the figures look nervous and wooden together with the gliding; it is cheap once
stories 1 and 2 stand, and it must not undo 018.

**Independent Test**: Rebuild the motion of the demo scene. The measurement shows the jitter at most half of today's and the quick part of
the movement kept as in 018 (SC-006).

**Acceptance Scenarios**:

1. **Given** a running player, **When** the scene plays frame by frame, **Then** the path and the knees and hands move without a visible
   tremor.
2. **Given** a feint candidate of the 018 measurement, **When** the scene plays, **Then** the feint is as quick and as large as before.

---

### Edge Cases

- A player turns sharply or stops: the steps follow the turn (the outer foot plants), the bounce ends with the stop.
- A player jumps (header, shot): the flight is higher than a running step and the landing bends the knees; the bounce rule does not
  flatten it.
- A player is fouled, falls, lies or gets up: the existing fall and get-up motion applies; bounce does not apply, contact does.
- Two players overlap in the video for many frames (a duel, one hidden behind the other): the contact correction keeps them apart
  without making either drift away from their measured path beyond the bound.
- More than two players crowd together: every pair is kept apart, the corrections stay small for each player.
- The referee counts as a player for contact; the ball and the goal are not part of this feature.
- A player at the edge of the picture or partly hidden (no body reading): the gait pattern takes the steps; contact still applies.
- The step rate of the body reading disagrees with the speed (a misreading): the speed over the ground decides, the steps adapt.
- Very slow movement (shuffling, < 1 m/s): single steps, no bounce, as today.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The motion measurement MUST report per player, for running and walking: the share of the time each foot is planted, the
  median slip of planted feet, the bounce per step (rise and fall of the body above the lowest foot) against the pace, the phase of its
  lowest point within the step, and the agreement of stride length times step rate with the speed over the ground.
- **FR-002**: The motion measurement MUST report the frame-to-frame jitter of the path and of knees, ankles, elbows and hands per player.
- **FR-003**: The motion measurement MUST report, for every pair of players, the interpenetration of their bodies (head, trunk, upper and
  lower arms, thighs, shins, feet as body-part volumes sized to the player): deepest depth, body parts, number of frames and video time.
- **FR-004**: The measurement MUST compare each number with a previous motion when one is kept, and give the same result on every run.
- **FR-005**: A running or walking player's body MUST rise and fall once per step, by an amount that grows with the pace: a runner lowest
  when the supporting foot is under the body and highest in the flight, a walker highest over the upright supporting leg and lowest in
  the double support.
- **FR-006**: The body MUST travel forward over the planted foot. Stride length and step rate MUST fit the speed over the ground, and a
  change of speed MUST show in the steps.
- **FR-007**: Each foot MUST be planted for the share of the step that fits the pace, and a planted foot MUST stay in its place on the
  grass until it lifts off.
- **FR-008**: The same gait rules MUST apply to players and moments whose motion comes from the gait pattern (no body reading).
- **FR-009**: Standing, shuffling (< 1 m/s), jumping, falling, lying and getting up MUST keep their own motion; the bounce applies to
  walking and running only.
- **FR-010**: No body part of one player may lie inside another player's body beyond a tolerance; corrections MUST be smooth in time and
  shared between the players involved.
- **FR-011**: Path and joint jitter MUST drop, while the quick part of the measured upper-body movement (018 feints) MUST stay as large and
  as quick as before.
- **FR-012**: The reconstructed position of every player MUST stay within a bound of the position measured from the video (SC-007); the
  fidelity report (position error and silhouette overlap against the 019 baseline) MUST not get worse beyond its tolerance.
- **FR-013**: Every pose MUST stay physically possible (joint limits, bone lengths, balance), and no player or ball may disappear.
- **FR-014**: Information about the players MUST come from the video only. Gait and contact rules MAY use general human gait knowledge
  built into own procedural models and the existing gait pattern of the figure model; no new recorded motion libraries and no purchased
  animation.
- **FR-015**: Old and new motion MUST be comparable side by side with the video on the existing comparison page, through the kept
  previous motion.
- **FR-016**: Any new viewer switch MUST be labelled through the translation files (German and English) and apply on selection; errors
  show as a toast.
- **FR-017**: Pictures and clips of the scenes MUST stay local; only numbers go into documents and pull requests.

### Key Entities

- **Step**: one foot's contact from touch-down to lift-off and the swing until the other foot's touch-down; has a duration, a length, a
  phase (stance, flight or double support) and the pace at which it is taken.
- **Bounce**: the rise and fall of the body above the lowest foot within a step; has an amplitude and the phase of its lowest point.
- **Body-part volume**: a rounded volume around a bone (head, trunk, upper and lower arm, thigh, shin, foot), sized to the player's
  measured stature; used to find and resolve contact between players.
- **Contact event**: two players' body parts overlapping beyond the tolerance; has the pair, the parts, the deepest depth, the frames and
  the video time.
- **Gait and contact report**: the numbers of FR-001 to FR-004 per player, pair and scene, before and after.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The measurement gives the numbers of the background section for today's demo scene (planted share well below the pace's,
  slip in stance far above 0.05 m/s, steps that disagree with the pace, jitter of path and joints), records them as the baseline in
  `checks.md`, lists every interpenetration deeper than 2 cm with its video time, and is byte-identical on a second run.
- **SC-002**: Runners faster than 3 m/s bounce 4–9 cm per step and walkers 1–4 cm, each in at least 80 % of their steps, with the runners'
  lowest point and the walkers' highest point within the middle third of the stance.
- **SC-003**: Each foot is planted for the share of the time that fits the pace (about 60 % walking, 35–40 % jogging, 25–30 % sprinting)
  within 10 percentage points for every moving player, and planted feet slip less than 0.05 m/s (median per player).
- **SC-004**: Stride length times step rate matches the speed over the ground within 15 % in at least 80 % of the steps.
- **SC-005**: No two players' bodies overlap deeper than 1 cm in any frame of the demo scene and the foul scene `veo-szene-722` where
  that can be resolved within SC-007's 0.15 m path bound; residual overlap at that bound is reported as a miss, and no correction moves a
  player by more than 2 cm from one frame to the next. The path bound takes priority over resolving an overlap.
- **SC-006**: Path jitter and knee and hand jitter are at most half of today's (median per player), and the 018 quick-movement share
  (2–6 Hz, target at least 70 %) drops by no more than 5 percentage points.
- **SC-007**: The reconstructed ground position of every player stays within 0.15 m of the measured one in every frame and within 0.05 m on
  average; the fidelity report's position error and silhouette overlap are not worse than the 019 baseline beyond its tolerance.
- **SC-008**: Balance violations stay at or below the 018 level (0.66 % of frames on the demo scene) and no player or ball disappears.
- **SC-009**: The owner, comparing old and new motion with the video on the comparison page, judges the new one more natural in at least 4
  of 5 moments the owner chooses (a sprint, a jog, a walk, a duel and the moment of the screenshot).

## Assumptions

- The test scenes are the demo scene `veo-szene-nah-ki` and the foul scene `veo-szene-722`, as in 018; other scenes get the new motion
  when their motion is rebuilt.
- Human gait figures (bounce by pace, step rate, stride length, the share of flight in running) are general knowledge and built into own
  procedural rules; they are not taken from recordings of real people.
- The bound of SC-007 (0.15 m per frame, 0.05 m on average) is well inside today's position error of the reconstruction (about 0.55 m
  mean against the video), so it does not trade measured truth for looks.
- Body-part volumes are sized from each player's measured stature and the figure's body proportions; their exact shape is a planning
  question.
- One camera: depth along the viewing ray is uncertain; where the video cannot tell whether two players overlap or stand one behind the
  other, the contact rule keeps them apart without forcing more distance than needed.
- The motion is rebuilt offline (the scene pipeline); the viewer plays it as today. If any part runs in the viewer, it stays within the
  frame-time budget of 022 (NVIDIA: standard below 33 ms, high below 50 ms).
- Physics simulation and players driven by AI for what-if variants stay on the later roadmap.
- Rendering (022), garments, the ball and new camera views are out of scope.
