# Research: Gait and contact

All figures below were measured on the demo scene `veo-szene-nah-ki` (25 fps, 20 players) on 2026-12-03 from the stored motion
(`poses/`, `tracks.bin`). Joint positions are stored grounded: z is the height above the grass, x and y relative to the player's ground
position.

## R1 Why the players glide

- **Decision**: The cause is the feet, not the bounce.
  - While moving faster than 1.5 m/s, the pipeline's own stance rule (`foot_planting.contacts`: ankle below 0.105 m and clearly slower
    than the body) finds each foot planted only 2–38 % of the time (median about 17 %). A jogging person has each foot down about
    35–40 % of the time, a walking one about 60 %.
  - Outside those frames the foot is not held. It travels with the body, because the leg directions come from the body model's reading
    (one camera, players about 55 px tall), which does not keep a foot still.
  - Even inside the detected stance the foot slips 0.10–0.81 m/s (median per player). `plant_feet` holds a foot only within
    `MAX_SLIP` (0.4 m) of the stance's middle and splits longer pieces.
- **Rationale**: The pelvis does bounce (4–13 cm when running faster than 3 m/s, 1.5–4 cm when walking): the first measurement in the
  spec took the lowest foot for the pelvis and was corrected. Step rates are plausible on average but disagree with the pace by up to
  about 40 % for single players.
- **Alternatives**: Tuning the stance thresholds of `contacts`. That would raise the planted share somewhat, but the feet would still
  follow the noisy reading and the stance timing would stay irregular.

## R2 Footfalls: when and where a foot stands

- **Decision**: A new module `tools/footfalls.py` schedules the steps of every moving player (faster than 1 m/s, not on the ground)
  before the feet are planted.
  - **Timing**: a step phase that runs at the step rate of the pace. General gait figures, built in: about 1.9 steps/s at 1.4 m/s,
    2.7 at 3 m/s, 3.3 at 5 m/s, 4.2 at 7 m/s, interpolated.
  - The phase is locked to the video wherever the reading shows a clear stance (ankle low and slow over at least 3 frames, the existing
    `contacts` rule). There the video's timing wins and the rate adapts between such anchors. Without anchors (no reading, or none
    clear) the phase runs on at the pace's rate. The existing `pose_fit.natural_motion` phase is the start value.
  - **Duty factor** (share of a step cycle a foot is down): 0.60 walking, 0.38 jogging, 0.27 sprinting, interpolated by pace.
  - **Footprints**: one per stance, at the body's ground position at mid-stance. The foot is offset sideways by half the step width
    (0.10 m walking, 0.06 m running) and turned to the heading. Where the reading's ankle at mid-stance is clear and within 0.25 m of
    that point, the reading's place is taken.
- **Rationale**: Steps carry the body only when each foot stands long enough and still. The timing and places stay tied to the video
  where it shows them, and to the measured path everywhere (the path is not changed). The figures are general human gait knowledge
  (spec assumption), not recorded motion.
- **Alternatives**:
  - Taking the gait prior's leg motion (`motion_clips`) in place of the reading: it has the right rhythm but loses what the video shows
    (side steps, cuts).
  - A physics-based character controller: out of scope (spec).

## R3 Legs to the footprints, and the bounce

- **Decision**: The legs reach their footprints with the two-bone solve that `plant_feet` already uses (hip, knee in front of the
  hip-ankle line, turned at most 45°). It is extracted into a function of `tools/foot_planting.py` so both use one solve.
  - **Stance**: the ankle is on the footprint, and heel and toe follow the heading.
  - **Swing**: the ankle moves from the last footprint to the next. Its path rises to a lift that grows with the pace (0.08 m walking,
    0.25 m sprinting) and is eased at both ends.
  - **Bounce**: the upper body (pelvis and everything above it) gets a vertical offset per step phase. Running: lowest at mid-stance,
    highest in the flight. Walking: highest at mid-stance, lowest in the double support. The amplitude grows with the pace (3 cm at
    1.4 m/s, 6 cm at 3 m/s, 8 cm at 6 m/s).
  - The offset is limited so the stance leg can always reach its footprint with the knee bent at least 5° (no straight-leg lock). Where
    it cannot, the offset yields, never the footprint.
  - The arms and the upper body keep their directions from the reading or the prior (018 feints untouched).
- **Rationale**: One solve keeps the knee rules the same everywhere. The bounce is added rather than derived from the reading's legs,
  because those legs are what is noisy.
- **Alternatives**: An inverted-pendulum walking model for the pelvis height. It is more exact for walking but adds a model for a few
  centimetres; the phase-based offset meets SC-002.

## R4 Where the gait step sits in the pipeline

- **Decision**: In `tools/scene_poses.fit_poses`, the per-player loop is split into three passes:
  1. **Pose**: directions, positions, smoothing, limits (as today, up to before `plant_feet`).
  2. **Contact**: the body volumes of all players are checked against each other and the positions are shifted (R5).
  3. **Feet**: `footfalls` (moving), `plant_feet` (standing and slow, as today), the final limits, self-contact of the arms, foot fit
     from the image. Then the pose buffer is written.

  The passes move into a new module `tools/scene_feet.py`, so `scene_poses.py` stays well under 500 lines.
- **Rationale**: Contact shifts the positions, and the footprints must be placed on the final path. Doing contact before the feet means
  one pass each and no iteration.
- **Alternatives**: Contact after the feet, then planting again. That runs twice and the second planting can bring the overlap back.

## R5 Contact between players

- **Decision**: A new module `tools/body_volumes.py` gives each player 12 body volumes per frame from the joints: head (sphere), trunk (pelvis
  to neck), upper and lower arms, thighs, shins, feet. Their radii come from the bone lengths (that is, the player's stature) and the
  figure's proportions:
  - head 0.55 × neck-to-head length;
  - trunk 0.85 × half the shoulder width;
  - upper arm 0.045 m, forearm 0.035 m, thigh 0.075 m, shin 0.05 m, foot 0.04 m, each scaled by stature / 1.75 m.

  `body_contact.keep_apart` keeps today's pelvis rule as a first, cheap pass. A second pass, `keep_bodies_apart`, does the rest:
  - for each frame and pair closer than 1.5 m, it finds the deepest capsule overlap;
  - it pushes both players apart horizontally along the overlap's direction, each by half the depth plus 5 mm;
  - the shift is smoothed over time (Gaussian, 3 frames, as today), and pairs repeat for up to 6 rounds;
  - a player is never shifted more than the SC-007 bound (0.15 m) from the measured path. Overlap that remains at the bound is reported,
    not forced.

  Arms: where the only overlap left is an arm in a trunk, the arm turns away at the shoulder by at most 30°. The existing
  `pose_selfcontact.keep_arms_out` turns a player's arms out of their own trunk; the same turn is used against another player's trunk.
- **Rationale**: Capsules are the standard cheap body proxy. The shift keeps the poses the video gave and moves only where the
  positions overlap. Two players in one box are the usual cause (`overlap.weight_factor` already lowers their keypoint weights).
- **Alternatives**:
  - Mesh-based contact on the skinned figures: far more expensive, and the figure is not the person.
  - Bending trunks away from each other: changes what the video shows.

## R6 Jitter

- **Decision**: First measure where it comes from (US1 splits path, legs, arms). Expected and planned:
  - **Legs**: they come out of R2 and R3 smooth by construction (footprints fixed, eased swing). Nothing more is needed.
  - **Path**: today `track_limits.physical` over `smooth_track`. Add a zero-phase low-pass at 3 Hz on the part of the path that the
    reading did not move, and keep the quick sideways part of `body_pose.quick_sideways` as it is (weight shifts are real).
  - **Arms and upper body**: the 018 smoothing stays. If the measurement shows hand jitter above the target, add a zero-phase
    low-pass at 6 Hz on wrists and elbows only (above the 018 band of human movement).
- **Rationale**: The 018 measure guards the quick moves: the kept share in 2–6 Hz may drop by at most 5 points (SC-006).
- **Alternatives**: A stronger global smoothing, which would undo 018.

## R7 Measurement

- **Decision**: Two new helper modules feed `tools/motion_report.py`. It writes them into `motion/report.json` and prints them,
  including the comparison with `motion.previous/`.
  - **`tools/gait_measure.py`**, per player, from the stored motion:
    - steps (from `contacts` per foot) and each foot's planted share by pace band (walk 1–2 m/s, jog 2–4, sprint above 4);
    - slip in stance (median m/s);
    - bounce per step (peak to peak of the pelvis above the lowest foot) and the phase of its extreme within the stance;
    - cadence agreement (stride length × step rate against the speed, the share within 15 %);
    - jitter (RMS of the second difference, cm per frame) of the path, knees, ankles, elbows and hands. This is the gait report's measure
      for both the baseline and later motions; the 018 high-pass jitter remains a separate metric for SC-006's quick-motion safeguard.
  - **`tools/contact_measure.py`**, per pair: frames with a capsule overlap deeper than 1 cm, the deepest one, the parts and the video
    time. It also gives the largest frame-to-frame shift that contact made (from `meta.motion`, see the data model).
- **Rationale**: One report, as in 018. The same scene gives the same bytes.
- **Alternatives**: A separate report tool, which would split the before/after logic of 018.

## R8 Checks against the video and the body

- **Decision**:
  - **Fidelity report** (`tools/fidelity_report.py --against baseline`) after each story: position error and silhouette overlap are
    not worse beyond its tolerance (FR-012).
  - **Path bound**: measured against the positions before `fit_poses` changes them (kept per player in the pose result). At most
    0.15 m per frame and 0.05 m on average (SC-007).
  - **Balance and limits**: the `tools/check_motion.py` checks (balance violations at most 0.66 % on the demo scene, joint limits,
    bone lengths).
  - **Nothing disappears**: the `scene_fill` gap check.
- **Rationale**: Every gate already exists except the path bound, which is one number per player.

## R9 Naming (graphify, constitution)

- **Decision**: The graph (`graphify-out/2026-12-02/graph.json`) was searched for the planned names:
  - `footfall`, `capsule`, `leg_ik`, `two_bone`: no nodes.
  - `step`: `step_plan` and `StepPlanTest` in `foot_planting` (steps when standing). The new module is called `footfalls` so it is not
    confused with it.
  - `contact`: `body_contact` and `pose_selfcontact`. These are extended (`keep_bodies_apart` next to `keep_apart`), and the measure is
    `contact_measure`.
  - `jitter`: `motion_signals.jitter()` remains the 018 high-pass measure; gait jitter uses the second-difference measure defined in R7.
- **Rationale**: Extend before adding; distinct names where a module is new.

## R10 Scenes and rebuild

- **Decision**: Rebuild with `tools/motion_update.py` (it keeps `motion.previous/` for the comparison page) on the demo scene, and for
  US3 also on the foul scene `veo-szene-722`. The viewer does not change: the motion is baked into `poses/` and `tracks.bin`.
- **Rationale**: Owner judgement on `/compare` with the previous motion as a ghost (018).
