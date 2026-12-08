# Feature Specification: Natural body, the remaining gaps

**Feature Branch**: `028-natural-body-gaps`

**Created**: 2026-12-08

**Status**: Draft

**Input**: Follow-up to feature 027 (natural body), proposed on 2026-12-08 after its last pull request (#98) was merged. 027 brought the
joint ranges, the gait shaping and the viewer figure into the scenes and rebuilt all real scenes. It left these open: the largest
joint excess and its share on two scenes (027 SC-001), the constant crouch (SC-004), the push-off over the toes (SC-003), the arm swing
(SC-005) and the figure's joint range in the viewer (SC-008). Two further gaps showed up during 027: hands have no grip pose, and a
running body sometimes faces against its direction of travel. The owner's goal of 027 still holds: "natürliche Körper ÜBERALL" and no
players that move "wie Zombies".

## Background

Feature 027 measured how natural the bodies are and brought most of it into range. After the rebuild of all real scenes (2026-12-08,
motion report before 027 → merged):

| Measure | 027 target | Merged, over the real scenes |
|---|---|---|
| Player-frames with a joint beyond its range | at most 0.5 % | 0.21–1.04 %; above the target on nah2-ki (1.04 %) and 4928-luft (0.69 %) |
| Largest excess beyond a range | at most 5° | 10–65° on every scene |
| Moving player-frames crouched (both knees bent beyond the band's limit) | at most 5 % | 5.1–12.4 % |
| Gait measures with 90 % of steps in the human range | all adjustable measures | 2–8 of 18–24 |
| Strides with the arms swinging against the legs | at least 90 % | 75–90 % |
| Viewer figure frames with a joint beyond its range | 0 % | 0.1–1.0 % |
| Viewer figure frames with an arm in the trunk | (not a 027 target) | 0.7–5.0 % |

What lies behind these numbers:

- **Feet turned in**: nearly all joints beyond the range are feet turned in against the knee. The knee's bending plane is poorly defined
  while the knee is nearly straight, and the foot follows it. A knee overstretched by up to 16° and single frames of a hip turned too
  far add to it. The viewer figure shows the same faults: they come from the scene data, not from the figure.
- **Crouch**: walking players crouch more than running ones. The hip height comes from the video, and a pushed-off foot lifts the
  ankle under it, so the knees bend.
- **Push-off**: the heel does not rise at toe-off as far as a person's does (the running range in the existing table is 11–32°); it stays near 0° in every speed band.
  The foot rolls only as far as the leg reaches.
- **Landing shin**: the shin of the left leg turns in one frame from pointing forward at the end of the swing to bent back at landing.
  It makes the "bone spin" rule count more frames than before 027 (705: 7 → 21, 722: 2 → 13).
- **Hands**: the viewer gives every hand a relaxed palm. A hand on the knee hangs beside it; a hand on the hip presses its fingers into
  the shorts (nah2-ki own-1003 stands like that in 75 % of its frames). A hand that holds the ball, as at a throw-in, has no grip either.
- **Body against travel**: in the demo scene, running players (above 2 m/s over 0.4 s) face more than 120° away from their travel in
  6 of 1113 player-frames (0.5 %), all one player around 3.3 s; before 027 it was 2 of 1112 (0.2 %). Rare, but clearly visible from
  the front or back. The other scenes are not yet measured.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Feet point along the leg, knees do not overstretch (Priority: P1)

Every foot points the way its leg allows, also while the knee is nearly straight. A standing knee does not bend backwards beyond what a
knee allows. A landing shin swings forward and down into the step, without turning over in one frame.

**Why this priority**: the largest joint excesses (up to 65°) and the share above the target come from these feet. It is the owner's
first remark of 027 ("die Fußstellung sieht sehr ungesund aus"), and the viewer figure shows the same faults.

**Independent Test**: rebuild the real scenes. The share of player-frames beyond a range and the largest excess reach SC-001. The
viewer's figure check finds no joint beyond its range (SC-002). The owner looks at clips of the worst feet before and after.

**Acceptance Scenarios**:

1. **Given** a standing or running leg whose knee is nearly straight, **When** the scene is built, **Then** its foot points along the
   leg's direction of travel within the range, not turned in.
2. **Given** a foot the video shows clearly turned out or in (within the range), **When** the scene is built, **Then** it keeps that
   turn. The fix does not straighten every foot.
3. **Given** a stance leg read overstretched, **When** the scene is built, **Then** the knee stays within its range, and the hip and the
   foot stay where the video puts them.
4. **Given** a swinging leg landing, **When** the scene is built, **Then** the shin swings down into the step without turning faster
   than the "bone spin" rule allows.

---

### User Story 2 - Nobody moves crouched all the time (Priority: P1)

Walking and running players carry themselves upright: the standing knee is nearly straight when walking and bent only as far as a
runner's knee is at that point. A deep crouch stays where the player really crouches: a lunge, a duel, a turn, waiting for the ball.

**Why this priority**: constant bent knees are a main part of the zombie impression, and the target was missed on every scene.

**Independent Test**: rebuild the real scenes. Crouch reaches SC-003. The owner judges clips of walking players, of the scenes with the
most crouch, and of a real lunge (027's 4928-luft own-1009) that must stay.

**Acceptance Scenarios**:

1. **Given** a player walking steadily, **When** the scene is built, **Then** the standing knee is nearly straight at mid-stance, and
   the body is not lowered to make it fit.
2. **Given** a player who really crouches or lunges in the video, **When** the scene is built, **Then** the crouch stays.
3. **Given** a crouch that only comes from the pose chain (for example a pushed-off foot lifting the ankle), **When** the scene is
   built, **Then** the hip rises with the push-off instead of the knees bending.

---

### User Story 3 - The rear foot pushes off, the arms swing against the legs (Priority: P2)

When a player walks or runs, the rear foot rolls over the toes and the heel rises at toe-off as far as a person's does at that speed.
The arms swing against the legs, in time with the steps, unless they are doing something else.

**Why this priority**: push-off and arm swing finish the gait 027 started. They are less visible than feet and crouch, so they come
after them.

**Independent Test**: rebuild the real scenes. The push-off reaches its human range (SC-004) and the arm swing SC-005. The owner judges
clips of jogging and running players from the side.

**Acceptance Scenarios**:

1. **Given** a player running at a steady pace, **When** the scene is built, **Then** the heel of the rear foot rises at toe-off within
   the human range for that speed, and the foot leaves the ground over the toes.
2. **Given** a stride where the arms are free, **When** the scene is built, **Then** each arm swings forward with the opposite leg.
3. **Given** an arm the video shows doing something else (holding off an opponent, reaching for the ball, throwing in), **When** the
   scene is built, **Then** the arm keeps what the video shows.

---

### User Story 4 - A running body faces where it runs (Priority: P2)

A player who runs faces the direction of travel, or turns the upper body to watch the ball, as people do. The hips do not stand turned
against the travel while the legs run forward. Walking backwards or sideways stays possible where the video shows it.

**Why this priority**: rare (0.5 % on the demo scene), but clearly visible as a body running backwards. It must first be measured on
all scenes.

**Independent Test**: the measurement reports, per scene, the running player-frames facing more than 120° from the travel. After the
rebuild they reach SC-006. The owner looks at the cases before and after.

**Acceptance Scenarios**:

1. **Given** a built scene, **When** the measurement runs, **Then** it lists the running player-frames whose hips face more than 120°
   from the travel, by player and time.
2. **Given** a running player read facing against the travel, **When** the scene is built, **Then** the hips face the travel and the
   turn back happens over a natural time, not in one frame.
3. **Given** a player who really runs backwards or sideways (for example a defender backing off), **When** the scene is built,
   **Then** that stays.

---

### User Story 5 - Hands rest on the body and hold the ball (Priority: P3)

A hand resting on the knee or the hip lies on it, with the fingers on the surface: not beside the knee, not pressed into the shorts. A
hand that holds the ball, as at a throw-in, closes around it. Everywhere else the hand stays relaxed as today.

**Why this priority**: hands are small in the picture, and the fault is seen in close views only. The rest of the body comes first.

**Independent Test**: run the viewer's figure check on the rebuilt scenes. Arms and hands in the trunk reach SC-007, and the figure
check reports hands that rest on the body or hold the ball. The owner looks at close stills of a hand on the knee, on the hip, and on
the ball at a throw-in.

**Acceptance Scenarios**:

1. **Given** a player standing with the hands on the hips, **When** the viewer plays the scene, **Then** the hands lie on the hips with
   the fingers on the shorts, not inside them.
2. **Given** a player bent forward with the hands on the knees, **When** the viewer plays the scene, **Then** the hands lie on the
   knees, not beside them.
3. **Given** a throw-in, **When** the viewer plays the scene, **Then** both hands close around the ball from the time the player picks
   it up until it leaves the hands.
4. **Given** a hand that touches nothing, **When** the viewer plays the scene, **Then** it is relaxed, as today.

---

### Edge Cases

- **Kicks, slide tackles, falls, lying players**: the large but human movements of 027 stay. A fix of the feet or knees must not pull a
  lying or falling body into a standing posture.
- **Turning on the spot, feints, sudden stops**: the feet may turn far for a moment. They must stay within the range, but not be
  straightened into a forward foot.
- **Players far away or half hidden**: their readings are rough. They get the natural default of 027, never an impossible joint.
- **A real crouch while moving**: a defender in a low stance, a player shielding the ball, a lunge. The crouch measure counts them, so
  the clips show whether they stay.
- **Watching the ball while running**: the upper body and head turn towards the ball; only the hips must not run backwards.
- **Hands near the body without touching**: a hand swinging past the hip is not a hand on the hip. A grip must not stick a hand to the
  body.
- **Holding and clinching between players**: not part of this feature, but nothing here may make it impossible later. A hand on another
  player's shirt keeps what the video shows.
- **Goalkeepers**: catching, holding and throwing the ball must not get worse. Making them natural is not part of this feature.
- **The 026 overlap correction and the 025 cloth**: they keep working on the new poses.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The base is feature 027: the one joint range table, the motion check with its rules, the motion report, the gait shaping
  and the viewer's figure check. This feature MUST extend them and MUST NOT add a second copy of a range or a rule.
- **FR-002**: When a scene is built, a foot MUST point within the range against its leg also while the knee is nearly straight. Where
  the video shows the foot's turn clearly, the built foot MUST follow it within the range.
- **FR-003**: When a scene is built, a knee MUST NOT overstretch beyond its range, and a landing shin MUST NOT turn faster than the
  existing "bone spin" rule allows.
- **FR-004**: When a moving player is built, the knees MUST bend no further than the human range for their speed and gait phase, unless
  the video clearly shows a deeper bend (a lunge, a crouch, a turn). The body MUST NOT be lowered or raised against what the video shows
  to make a knee fit.
- **FR-005**: At toe-off, the rear foot of a walking or running player MUST roll over the toes with the heel rising within the human range
  for the speed.
- **FR-006**: In a stride where the arms are free, the arms MUST swing against the legs. An arm the video shows doing something else MUST
  keep what the video shows.
- **FR-007**: The measurement MUST report, per scene and player, the running player-frames whose hips face more than 120° from the travel
  over the last 0.4 s, in the motion report and as a motion check rule.
- **FR-008**: When a scene is built, a running player's hips MUST face the travel within the human range for running; the upper body and
  head MAY turn further. Walking players and players the video clearly shows moving backwards or sideways MUST keep what the video
  shows.
- **FR-009**: The viewer figure MUST give a hand that rests on the body (knee, thigh, hip) a pose lying on that surface, and a hand that
  holds the ball a pose closed around it. Any other hand MUST keep today's relaxed pose. A hand MUST NOT stick to the body when it only
  passes near it.
- **FR-010**: The viewer's figure check MUST report hands resting on the body and hands holding the ball, beside the arm-in-trunk measure
  of 027.
- **FR-011**: All information MUST come from the video plus general knowledge of human motion: published ranges and gait norms. There is
  no motion capture of real people and no bought animation.
- **FR-012**: Standing feet MUST stay planted. Bone lengths, the ground, the 026 overlap correction, the 027 measures that met their
  targets (legs crossed, arm in shirt, gliding) and the existing rules MUST keep holding. None of them may get worse.
- **FR-013**: A scene MUST keep its previous motion next to the new one until the owner accepts the change, so both can be compared on
  the comparison page.
- **FR-014**: For each story, the system MUST produce clips of the worst and most typical cases for the owner: before and after, slow
  motion, several camera angles. User Story 5 MAY use close stills instead of clips.
- **FR-015**: All real scenes MUST be rebuilt once the owner accepts a story that changes the poses (User Stories 1–4). The demo scene
  MUST show only merged motion.
- **FR-016**: Texts in the viewer, if any are added, MUST be available in German and English.

### Key Entities

- **Joint range table** (from 027): per joint, the allowed range in each direction, with its source. Unchanged unless a source shows a
  value is wrong.
- **Facing against travel**: a player, a frame, the angle between the hips' forward direction and the travel over the last 0.4 s, and
  the speed.
- **Hand contact**: a figure, a frame, a hand, and what it rests on or holds (knee, thigh, hip, ball), or none.
- **Naturalness report** (from 027): per scene, the violations and gait measures before and after, now with facing against travel.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In every rebuilt real scene, at most 0.5 % of player-frames have a joint beyond its range, and no joint is more than 5°
  beyond (today 0.21–1.04 % and 10–65°). The "bone spin" rule counts no more frames than before 027.
- **SC-002**: The viewer figure's joints stay within the range in 100 % of the frames of the figure check (today 0.1–1.0 % beyond).
- **SC-003**: Moving players are crouched in at most 5 % of their frames (today 5.1–12.4 %), and the longest real crouch of 027 (4928-luft
  own-1009, 31.0–33.4 s) stays.
- **SC-004**: At toe-off, the heel rises within the published human range for the speed in at least 90 % of the steps of walking and
  running players (today near 0° in every band).
- **SC-005**: The arms swing against the legs in at least 90 % of the strides where they are free (today 75–90 %).
- **SC-006**: In every rebuilt real scene, running players face more than 120° from their travel in at most 0.1 % of their frames (demo
  scene today 0.5 %), apart from frames the owner accepts as real backward running.
- **SC-007**: In the viewer's figure check, an arm or hand lies inside the trunk in at most 1 % of figure frames (today 0.7–5.0 %), and
  every hand at rest on the body or holding the ball is reported.
- **SC-008**: The scenes still match the video: the fidelity report is at most 2 % worse than before, standing feet slip no more than
  0.05 m/s (median), and the 026 overlap measure is no worse on any rebuilt scene.
- **SC-009**: The owner judges the clips (or stills) of each story as natural before the next story starts.
- **SC-010**: Building a scene takes at most 1 minute longer than today, and the viewer's frame time grows by at most 1 ms.

## Assumptions

- Feature 027 is merged and is the base: its range table, motion check, motion report, gait shaping, figure check and the rebuilt scenes
  (2026-12-08).
- The push-off and stance ranges are the published ones 027 already uses (heel rise at toe-off 11–32° for running). Where youth values
  differ, the youth values are used.
- Where the video and the norms disagree and the video is clear, the video wins within the range. Only one camera is available; the
  method must not be tuned to this single view.
- The grip pose is a matter of the viewer figure: the scene data has no fingers. Which hand rests on what is decided from the scene's
  joints and the ball.
- Contact and holding between players, goalkeeper actions beyond not getting worse, a physics body, faces, hair and cloth are not part
  of this feature.
- Footage, renders and figures of minors stay local. Only numbers go into documents and pull requests.
- Each story is delivered as its own pull request. The owner judges each story's numbers and clips before the next one starts, and may
  stop the feature after any story.
