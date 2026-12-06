# Feature Specification: Natural body

**Feature Branch**: `027-natural-body`

**Created**: 2026-12-06

**Status**: Draft

**Input**: User description (owner, 2026-12-06). Looking at a player in the viewer: "die Fußstellung sieht sehr ungesund aus. generell
sehen die Körperbewegungen eher wie Zombies aus". When an ankle-only fix was offered: "ich will nicht nur ein natürliches Sprunggelenk,
sondern natürliche Körper ÜBERALL. die Arme, Beine, Füße, Hände, Kopf usw. außerdem soll die Körperbewegung beim Laufen natürlich
aussehen. die Spieler wirken teilweise wie Zombies, wenn sie sich über den Platz bewegen".

## Background

The players' poses come from one video camera. The pose chain keeps some body limits: the knee bends only one way, the hip and the trunk
lean stay in range, bones keep their length, a turn cannot be faster than a person can turn, the body stays on the grass. The motion check
of a scene tests these rules and reports none broken on the demo scene. Yet the owner sees bodies that no person could hold, and players
who move across the pitch like zombies.

What the rules leave out:

- **Feet**: the foot is set level and pointing ahead, whatever the shin does. When the shin leans far back, as for the rear leg of a long
  stride, the toes are folded up against the shin. Nothing limits the ankle.
- **Hands, elbows, shoulders, head**: they have no range of their own. The viewer derives the hands and the turn of the head from the
  joints it gets.
- **Gait**: nothing checks whether walking and running look human. For example: is the standing leg nearly straight, does the front foot
  land on the heel, does the rear foot push off over the toes, do the arms swing against the legs, is the body crouched all the time?

### Measured (2026-12-06)

Ankle angle beyond what a human ankle allows: toes pulled up more than 30° towards the shin. A human ankle manages about 20–30°.

| Scene and motion | Feet beyond 30° | Player-frames with such a foot | Knee bend, median |
|---|---|---|---|
| demo scene, motion of the unmerged branch of 023 US2 | 20.4 % | 37 % | 30° |
| demo scene, motion of 018 (shown again since 2026-12-06) | 1.9 % | 4 % | 20° |
| scenes 722, 705, nah2-ki, 4928-luft (not built with 023 US2) | 14–18 % | 25–31 % | 15–17° |
| scenes nah-foto, nah-ki-018 | 2 % | 4 % | 20–21° |

Under the 023 US2 motion, in 29 % of the frames in which a player moves, both knees are bent more than 30°. The 14 older motion rules
report three violations on that motion (bone spin, balance, and body part in body part); the new joint-range and crouch rules make the
folded feet and crouch measurable directly.

The demo scene was showing the motion of 023 US2, which was never merged; its toes were folded onto the shins and its knees were bent all
the time. On 2026-12-06 the demo scene was set back to the 018 motion, with the overlap correction of 026 run again; the 023 US2 motion is
kept aside locally.

## Clarifications

### Session 2026-12-06

- Q: Is an ankle limit enough? → A: No. The owner wants natural bodies everywhere (arms, legs, feet, hands, head and the rest), and
  natural motion when players walk and run.
- Q: The demo scene showed the unmerged 023 US2 motion. Should it go back? → A: Yes, back to the 018 motion, with the 026 correction run
  again (done on 2026-12-06).
- Q: In the US1 clips the owner saw legs passing through each other, a forearm vanishing in the belly and players that seem to float.
  None of the rules caught them. Should they be measured? → A: Yes (2026-12-06): "Legs crossed", "Arm in shirt" (against the trunk with
  its garment, not the bare body) and "Gliding" (standing feet slip, share of time a foot stands) join the motion check (FR-017, SC-011).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See where bodies and gait are not natural (Priority: P1)

For a scene, the owner gets one measurement of how natural the bodies are. It has two parts:

- **Joint range**: for every player and every joint of the body (ankle, knee, hip, spine, shoulder, elbow, wrist and hand, neck and
  head), how often the pose leaves the range a human body allows, and how far.
- **Gait**: for walking and running, by speed, the measures that make a gait look human, compared with published human values.

The ranges come from one model of the whole body. The same model is later used to build the poses. The measurement is part of the scene
build output and of the motion report. It is the baseline every later step is judged against.

**Why this priority**: today the motion check finds nothing while the owner sees unnatural bodies. Without a measurement that sees what
the owner sees, a fix cannot be judged or kept from coming back.

**Independent Test**: run the measurement on the real scenes. The output names, per scene, joint and player, the frames outside the
range and the gait measures beside their human range. The toes folded onto the shin (above) show up as ankle violations.

**Acceptance Scenarios**:

1. **Given** a built scene, **When** the measurement runs, **Then** it lists, per joint and player, the frames outside the human range,
   the largest excess in degrees, and the share of frames.
2. **Given** a scene with walking and running players, **When** the measurement runs, **Then** it reports per speed band the gait measures
   (listed under FR-004) with the human range next to each, and the share of steps inside it.
3. **Given** the 023 US2 motion kept aside and the current motion of the demo scene, **When** both are measured, **Then** the 023 US2
   motion shows clearly more ankle violations and more crouching than the current one (about 20 % against 2 % of feet).
4. **Given** the same input twice, **When** the measurement runs, **Then** the numbers are identical.

---

### User Story 2 - Every pose stays within the human body's range (Priority: P1)

When a scene is built, every joint of every player stays within the range of the body model:
- the ankle does not fold;
- the foot turns no further against the knee than a leg allows;
- the elbow and the knee do not bend backwards;
- the wrist and the hand stay within their range;
- the shoulder does not turn beyond its range;
- the head does not turn or tilt further than a neck allows.

Where the video shows a detail clearly, the pose keeps it inside the range. Where it does not (feet and hands are a few pixels in the
image), the detail gets a natural position that fits what the rest of the body does.

**Why this priority**: an impossible joint is the most visible fault (the owner's first remark), and it is the base for a natural gait.

**Independent Test**: rebuild the real scenes. Joint range violations drop to the target of SC-001, and the scene still matches the video
(SC-006). The owner looks at the clips of the worst cases before and after.

**Acceptance Scenarios**:

1. **Given** the rear leg of a long stride, **When** the scene is built, **Then** its foot points along the leg with the heel lifted (a
   push-off), not folded up against the shin.
2. **Given** a foot the video does not show clearly, **When** the scene is built, **Then** it gets a position that fits the step it is in
   (landing, standing, pushing off, swinging), within the range.
3. **Given** an arm, hand or head that the reading puts beyond its range, **When** the scene is built, **Then** it is brought back to the
   nearest pose inside the range, without a jump from one frame to the next.
4. **Given** a kick, a slide tackle or a fall, **When** the scene is built, **Then** the large but human movements stay (the ranges allow
   athletes), and nothing beyond them.

---

### User Story 3 - Walking and running look human (Priority: P2)

When players move across the pitch, their gait looks like a person walking or running at that speed:
- The standing leg carries the body. It is nearly straight when walking and bent only as far as a runner's knee is at that point.
- The front foot lands on the heel. A fast runner may land further forward on the foot.
- The rear foot pushes off over the toes.
- The swinging leg folds and swings through.
- The arms swing against the legs.
- The trunk leans with the speed.
- Steps are as long and as frequent as the speed needs.
- Nobody moves crouched all the time.

**Why this priority**: the owner's second remark, the zombie impression. It needs the ranges of User Story 2 underneath.

**Independent Test**: rebuild the real scenes. The gait measures reach the target of SC-003 and SC-004. The owner judges the clips of
walking, running, turning and kicking players.

**Acceptance Scenarios**:

1. **Given** a player walking or running steadily, **When** the scene is built, **Then** the gait measures of their steps lie within the
   human range for their speed.
2. **Given** a player whose legs the video shows clearly, **When** the scene is built, **Then** the steps keep the timing and the
   placement of the feet the video shows. The gait does not overwrite what is seen.
3. **Given** a player who stops, turns, or changes from walking to running, **When** the scene is built, **Then** the change looks
   natural: no snap from one gait to the other, and no step that slides.
4. **Given** a player standing or walking slowly, **When** the scene is built, **Then** the legs are not bent all the time.

---

### User Story 4 - The viewer figure follows the same ranges (Priority: P3)

The figure in the viewer adds its own detail on top of the scene's poses: the turn of the hands, the turn of the head, the feet on the
figure's boots. It follows the same body model, so it adds nothing beyond the range. The viewer's figure check reports it with the same
measure as User Story 1.

**Why this priority**: what the owner sees is the figure. A correct scene pose can still look wrong if the figure's hands, head or feet
are turned beyond the range in the viewer.

**Independent Test**: run the viewer's figure check on the rebuilt scenes. The figure's hands, head and feet stay inside the range in
every frame.

**Acceptance Scenarios**:

1. **Given** a rebuilt scene, **When** the viewer plays it, **Then** no hand, head or foot of a figure leaves the range of the body model.
2. **Given** the figure check, **When** it runs, **Then** it reports joint range violations of the figure with the same measure as the
   scene build.

---

### Edge Cases

- **Falls, slide tackles, lying players**: the ranges must allow them. A body on the ground must not be pulled into a standing posture.
- **Goalkeepers**: dives and jumps must not get worse. Making them natural is not part of this feature.
- **Kicks and long passes**: the kicking leg swings far and the ankle is stretched. These are inside the range and must stay.
- **Players far away or half hidden**: their readings are rough. They get a natural gait from the rest of the body and their speed,
  never an impossible joint.
- **Very quick real movements, such as a feint or a sudden stop**: they must survive. A gait pattern must not flatten them.
- **Two players in a duel, holding or clinching**: the gait must not pull them apart or break a grip. Contact between players is not part
  of this feature, but holding and clinching must stay possible.
- **Gaps without readings (filled-in motion)**: they get a natural gait that fits the speed and the steps before and after.
- **The 026 overlap correction and the 025 cloth**: they keep working on the new poses. No body part may pass through another again.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST hold one model of the human joint ranges for the whole body:
  - ankle: up, down, and turn against the knee;
  - knee: a hinge;
  - hip;
  - spine;
  - shoulder;
  - elbow;
  - wrist and hand;
  - neck and head.

  The ranges MUST come from published human ranges and allow athletes: kicks, slide tackles, falls. Each range MUST note its source.
- **FR-002**: The same model MUST be used when poses are built, in the motion check of a scene, and in the viewer's figure check. There
  are no separate copies with their own values.
- **FR-003**: The system MUST measure, per scene, player and joint, the frames outside the range: the count, the share, and the largest
  and typical excess in degrees.
- **FR-004**: The system MUST measure the gait per player and speed band (walking, jogging, running, sprinting). Each measure MUST be
  reported with its published human range and the share of steps inside it. The measures:
  - knee bend of the standing leg at mid-stance;
  - how the foot lands (heel first or further forward) and how it leaves the ground (over the toes);
  - the foot pointing along the leg;
  - the swing leg folding;
  - arm swing against the legs, as timing and size;
  - trunk lean against speed;
  - step length and step rate against speed;
  - share of time crouched.
- **FR-005**: The measurement of FR-003 and FR-004 MUST be part of the scene build output and of the motion report, before and after a
  change. It MUST be repeatable: the same input gives the same numbers.
- **FR-006**: The motion check MUST get rules for the joints and gait measures of FR-001 and FR-004. A joint pose MUST count as a broken
  rule when its measured excess is greater than the range table's `tolerance` (3° in this revision); smaller excesses are within the
  measurement tolerance. Gait rules use the thresholds in SC-003–SC-005.
- **FR-007**: When a scene is built, every joint of every player MUST stay within the range of FR-001. A pose beyond it MUST be brought to
  the nearest pose inside, smoothly over time: no jump from one frame to the next, as in feature 026.
- **FR-008**: Where the video shows a body detail clearly, the built pose MUST follow it within the range. Where it does not (small feet
  and hands, hidden parts), the detail MUST get a natural position that fits the gait phase and the rest of the body. It MUST NOT be a
  fixed position that ignores the leg.
- **FR-009**: When players walk and run, the built motion MUST reach the gait ranges of FR-004 for their speed wherever a measure can
  be adjusted without changing timing or placement clearly shown in the video. Step rate and length are derived from that timing and
  placement, so they MUST be reported and MUST NOT be changed to fit a range; they are excluded from SC-003's pass/fail count.
- **FR-010**: All information MUST come from the video plus general knowledge of human motion: published ranges and gait norms. There
  is no motion capture of real people and no bought animation. External tracking data may at most be a second opinion.
- **FR-011**: Standing feet MUST stay planted. Bone lengths, the ground, the 026 overlap correction and the existing limits MUST keep
  holding. None of them may get worse in the measures that track them.
- **FR-012**: The viewer figure's own detail (turn of hands and head, feet on the boots) MUST stay within the range of FR-001.
- **FR-013**: A scene MUST keep its previous motion next to the new one until the owner accepts the change, so both can be compared on
  the comparison page (as in 018).
- **FR-014**: For each story, the system MUST produce clips of the worst and most typical cases for the owner: before and after, slow
  motion, several camera angles, with walking, running, turning and kicking players.
- **FR-015**: All real scenes MUST be rebuilt with the new pose chain once the owner accepts a story. The demo scene MUST show only merged
  motion.
- **FR-016**: Texts in the viewer, if any are added, MUST be available in German and English.
- **FR-017**: The measurement MUST also show what the eye sees on the clothed figure: legs crossing while moving, a forearm or hand inside
  the shirt or shorts (the body plus its garment), and feet gliding over the grass instead of standing (slip of standing feet, share of
  time a foot stands per speed band). The built motion MUST bring them within SC-011.

### Key Entities

- **Joint range model**: per joint of the body, the allowed range in each direction, with its source. It is used by the pose build, the
  motion check and the viewer.
- **Joint range violation**: a player, a frame, a joint, the direction, and how far beyond the range.
- **Gait measure**: per player and speed band, the measured value (for example the stance knee bend), the human range, and the share of
  steps inside it.
- **Gait phase**: where a leg is in its step (landing, standing, pushing off, swinging). It decides the natural position of a foot the
  video does not show.
- **Naturalness report**: per scene, the violations and gait measures before and after, as part of the build output and the motion report.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In every rebuilt real scene, at most 0.5 % of player-frames have a joint outside its range, and no joint is more than 5°
  beyond. Today up to 20 % of feet have toes folded more than 30° towards the shin.
- **SC-002**: The motion check sees what the owner saw. On the 023 US2 motion kept aside, it reports the folded feet and the crouch;
  the 14 older rules report nothing on the 018 motion and three rules on the 023 US2 motion.
- **SC-003**: For walking and running players, at least 90 % of steps lie within the human range of each adjustable gait measure for
  their speed. Step rate and length remain measured and reported, but are excluded from this threshold because FR-009 preserves step
  timing and placement.
- **SC-004**: Moving players are crouched (both knees bent beyond the human range for their speed) in at most 5 % of their frames.
- **SC-005**: The arms swing against the legs in at least 90 % of the strides where the arms are not doing something else (for example
  holding off an opponent or reaching for the ball).
- **SC-006**: The scenes still match the video: the fidelity report against the video is at most 2 % worse than before. Standing feet
  slide no more than before, and bone lengths hold.
- **SC-007**: The 026 overlap measure is no worse than before on every rebuilt scene.
- **SC-008**: The viewer figure's hands, head and feet stay within the range in 100 % of frames of the figure check.
- **SC-009**: The owner judges the clips of each story as natural, with no zombie-like walking, before the next story starts.
- **SC-010**: Building a scene takes at most 1 minute longer than today.
- **SC-011**: In every rebuilt real scene, legs cross in at most 0.5 % of player-frames, a forearm or hand is inside the garment in at
  most 1 %, and the standing feet of every moving player slip at most 0.05 m/s (median, the 023 target). Today: 0.6–9 %, 5–19 % and
  feet gliding in 47–78 % of player-frames.

## Assumptions

- The ranges and gait norms are taken from published biomechanics for healthy adolescents and adults playing football: ranges of motion,
  and gait at walking and running speeds. Where youth values differ, the youth values are used. Sources are noted in the research.
- Where the video and the gait norms disagree and the video is clear, the video wins within the range. Where the video is unclear, the
  norm fills in. Only one camera is available; more cameras later will show more, so the method must not be tuned to this single view.
- The unmerged 023 US2 work ("steps carry the body") is not continued as it is. Its ideas may be reused where they help User Story 3, but
  its motion stays aside.
- The measurement extends the existing motion check and motion report. It does not replace them.
- Contact between players, goalkeeper actions beyond not getting worse, a physics body, faces, hair and cloth are not part of this
  feature.
- Footage, renders and figures of minors stay local. Only numbers go into documents and pull requests.
- Each story is delivered as its own pull request. The owner judges each story's numbers and clips before the next one starts.
