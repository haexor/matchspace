# Research: Shirt Numbers from the Video

**Feature**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md) | **As of**: 2026-11-22

All open points of the Technical Context are decided here. The basis is the preliminary experiments on scenes
705 and 722 (local, not checked in) and the existing code.

## R1 Recogniser: own small network instead of ready-made text recognition

- **Decision**: A small convolutional network (around 0.6 million weights) classifies a rectified back crop
  into 100 classes: the numbers 1–99 and "no number legible". It runs with Torch on the existing GPU (RTX
  A2000), on the CPU if necessary.
- **Rationale**: In the Veo video the digits are only around 12–20 pixels high. Ready-made text recognition is
  trained on documents and signs: TrOCR-base read about 4 of 16 backs correctly in the preliminary experiment,
  TrOCR-small does not load because of its tokenizer. One class per number instead of a digit sequence turns
  the voting over the track (R4) and the restriction to the squad (FR-012) into simple arithmetic with
  probabilities. The class "no number" catches front views, occlusions and blur, instead of forcing them into
  a number (FR-003).
- **Alternatives considered**:
  - TrOCR/general OCR: too weak at this size, large and slow.
  - Two digit heads (tens, units, length): recognises partial occlusions more finely, but makes voting and the
    squad filter more complicated; only needed if R1 misses the targets.
  - External services: ruled out (FR-002, data of minors).

## R2 Training data: synthetic, without Veo numbers

- **Decision**: Training is on artificially generated back crops. Numbers are drawn in bold sans-serif fonts
  that the system already ships (DejaVu Sans Bold, Liberation Sans Bold, Noto Sans Bold, condensed variants of
  DejaVu and Open Sans; found at runtime via `fc-match`, no path in the code). The digits are set individually,
  often narrow and tall (width 0.45–1.1), as on shirts. In addition:
  - random shirt and number colours with minimum contrast, also dark numbers on light fabric (FR-010);
  - fabric folds as brightness waves, slant and perspective (±25°), rotation, position and size on the back;
  - downscaling to 20–44 pixels of crop height (that is how large real read backs are), scaling up again,
    motion blur, noise and JPEG compression (quality 25–80) as in the video stream;
  - occlusion by arm or body stripes and cut-off digits. If less than 80 % of the number is visible (66 turns
    into only a 6), the example is labelled "no number": the network should not guess;
  - examples of "no number": empty shirt areas, front sides and pitch edges. They also come from our own
    videos: crops of players who face the camera. The joint keypoints recognise this, Veo is not needed for it.
  - Crops exist only in memory during training. The model goes to `models/jersey-digits.pt` (not checked in).
    Fixed random seed, training repeatable.
- **Rationale**: FR-001 demands that Veo does not influence the result. If training were on Veo numbers, Veo
  would be inside the recogniser. Synthetic data exists in any quantity and with all the colours that will
  occur later with our own cameras and other opponents.
- **Alternatives considered**:
  - Training on Veo numbers: violates FR-001, and the measurement (FR-008) would no longer be independent.
  - Hand-labelled backs: independent of Veo and permissible, but costs time. Fallback if the synthetic data
    do not suffice (see R9).
  - Public shirt-number datasets (e.g. from professional leagues): licence unclear, download needed, different
    image quality; not needed as long as R2 suffices.

## R3 Crops: back from the joint keypoints

- **Decision**: The crops come from the joint keypoints that already exist per detection
  (`{det}.keypoints.npz`, ViTPose, COCO-17).
  - **Back to the camera**, when both conditions hold:
    - the left shoulder is to the left of the right one in the image (`lShoulder.x < rShoulder.x − 2 px`);
    - shoulders and hips are confident (≥ 0.3).

    The condition "nose unconfident", originally planned, is dropped: ViTPose reports the nose with high
    confidence even from behind (median 0.78). The shoulder position alone separates reliably, as crop sheets
    of both scenes show: backs with a number on one side, front sides without on the other.
  - **Crop**: along the torso axis from 15 % of the torso height above the shoulder line to 5 % below the hip
    line. The half width is the larger of 0.7 × shoulder distance and 0.45 × torso height. The number sits in
    the lower part of the back, which is why the crop extends to the hip. It is rectified upright to 40×32
    pixels (height × width), as grayscale, and the contrast is normalised per crop.
  - **Minimum size**: shoulder–hip ≥ 18 pixels. Below that, nothing is read; between 18 and 28 pixels the
    reading counts for less (R4). Measured on the joint keypoints, the torso height of the backs is mostly at
    10–23 pixels. From 18 pixels there are around 3500–4000 backs per scene, from 24 pixels only around
    1300–1700.
  - **Frames**: Every second frame of the scene is read. The video is opened only once for this. Lens geometry
    and frame access come from `tools/veo_looks.py` and `track_players.track_hues`.
- **Rationale**: In the preliminary experiment, numbers were legible to the eye from about 28 pixels of back
  height. The joint keypoints fix the back more precisely than the box and allow front views to be sorted out
  immediately. Grayscale with normalised contrast makes the network colour-independent (FR-010).
- **Alternatives considered**:
  - Whole box to the network: more background, worse for players 55 pixels tall.
  - Own number detector: unnecessary, because the joint keypoints already deliver the back.

## R4 Voting per track

- **Decision**:
  - **Single reading**: delivers probabilities p over 1–99 and "none". It counts only if p(none) < 0.5.
  - **Dependent readings**: Neighbouring frames are hardly independent. Therefore only the best reading counts
    per time window of 0.4 s.
  - **Track score per number**: k = Σ w · log(p_k + 0.01). The weight w rises with the back height
    (18 px → 0.3; ≥ 28 px → 1).
  - **Squad**: If it is given, numbers outside the squad are dropped before normalising (FR-012).
  - **Assignment**: A number is assigned only if all four conditions hold:
    - the normalised confidence of the best number is ≥ 0.9;
    - in at least 3 windows it is the best reading;
    - between the first and last of these windows there is ≥ 1 s;
    - it is the best reading in at least 60 % of the counting windows (agreement). The sum of the logarithms
      alone becomes very confident with many readings, even if every third reading says something different
      (66 against 6, 15 against 5).

    Otherwise the number stays unknown (FR-003, SC-002).
  - **Tuning and checking**: The thresholds are tuned on scene 705 and checked on scene 722, so that they are
    not tailored to one scene.
- **Rationale**: Better unknown than wrong (SC-002 ≤ 5 %). Similar digits (6/9, 1/7, 3/8) spread their
  probability over two numbers and thus fall below the threshold on their own.
- **Alternatives considered**:
  - Majority vote over the single readings: throws away the confidence and is vulnerable to series from
    neighbouring frames.
  - Smoothing with a hidden Markov model: unnecessary, because a track carries only one number in the scene.

## R5 No duplicate number, merging

- **Decision**:
  - **Merging** (FR-005): Tracks of a team with the same number that do not overlap in time become one player.
    The gap must be physically feasible: distance ÷ gap ≤ 8 m/s, measured from end to start. If it is not, the
    number stays with the more confident track.
  - **Duplicate numbers** (FR-004): Per team, the tracks are assigned greedily in descending order of
    confidence. A track gets its best number if no track overlapping in time already has it. Otherwise it gets
    the second best, if that also meets the threshold from R4, and otherwise no number (SC-004).
  - **Gaps**: Between the pieces of a player, bridging goes only as far as today (`OWN_GAP`, 1 s). Longer gaps
    do not show the player, but he keeps his identity.
  - **Without number**: Referees (team `referee`) are not read at all (FR-006).
- **Rationale**: Numbers are personal within a scene, even with substitutions. A track gets a second number
  only if that one also meets the threshold from R4; this way the conflict produces no wrong number, only an
  unknown one. Greedy by confidence is deterministic and suffices with around 20 tracks per team.
- **Alternatives considered**:
  - Optimal assignment over all tracks (integer optimisation): no measurable gain at this size, more code.
    Ceiling as a `ponytail:` comment.
  - Merging also via appearance (video texture): could connect unknown pieces, but is a topic of its own; only
    if SC-003 is missed (see R9).

## R6 Measurement against Veo, separate from the result

- **Decision**: A tool of its own, `tools/jersey_eval.py`, measures. It reads only finished outputs (scene
  meta and track positions) and Veo's data under `data/raw/veo/`. It writes a report to `data/work/…`, never
  into the scene.
  - **Matching**: Own players are matched to Veo players via the mean ground distance in common frames.
    `track_players.compare_veo` already does this (reuse, do not rewrite).
  - **Figures per team**:
    - right, wrong, unknown, relative to players with at least one clearly visible back
      (≥ 28 px, back to the camera);
    - identities per Veo player (SC-003);
    - frames with a duplicate number (SC-004);
    - runtime (SC-005).
- **Rationale**: FR-008 demands that the reference does not change the assignment. This is safest if the
  evaluation does not import Veo at all and the measurement runs only afterwards.
- **Alternatives considered**:
  - Building the measurement into `veo_scene.py`: Veo code in the production path, a risk for FR-001.

## R7 Integration into the scene evaluation and splitting of `veo_scene.py`

- **Decision**:
  - **Move out first** (commit `refactor:`): The parts for operation without Veo move from `veo_scene.py`
    into a new module `tools/own_scene.py`. These are `own_identities`, `own_ball`, `attach_ball` and their
    constants, around 100 lines.
  - **Then integrate**: After tracking, `own_identities` calls the reader (`tools/jersey_reader.py`) and the
    assignment (`tools/jersey_identity.py`).
  - **Cache**: The readings land as `{det}.numbers.npz` next to the other intermediate results in `data/work/`
    (only probabilities and times, no images).
  - **Without a model**: If `models/jersey-digits.pt` is missing, the evaluation continues as today, all
    numbers unknown, with a notice.
  - **What remains afterwards**: `veo_scene.py` then still has around 900 lines. The justification and the
    splitting plan are in [plan.md](plan.md) under Complexity Tracking.
- **Rationale**: The constitution demands splitting files over 500 lines or naming a plan. It also demands
  separating refactoring from behaviour changes. Moving code out creates the room without the numbers making
  the file grow further.
- **Alternatives considered**:
  - Breaking up all of `veo_scene.main` (600 lines) into stages now: a large refactor unrelated to the
    feature, belongs in a feature of its own.

## R8 Tests

- **Decision**: Tests with `unittest` from the standard library under `tests/` (`test_*.py`), invoked with
  `.venv/bin/python -m unittest discover -s tests`. The pure logic gets unit tests:
  - voting, assignment, merging;
  - back detection and quadrilateral from joint keypoints;
  - generating synthetic crops (shape, value range, repeatability);
  - counting in the measurement.

  The end-to-end check on real scenes is in [quickstart.md](quickstart.md), because the data are not checked in.
- **Rationale**: The project has no test tool yet, and pytest is not installed. The constitution demands tests
  in their own files and no new dependency without need.

## R9 Fallbacks if targets are missed

Order, only on a measured gap:

1. **SC-001 missed**:
   - Self-training: retrain with very confident track numbers (≥ 0.98) as labels of real crops. This is still
     without Veo.
   - After that, label a small set of backs by hand, locally.
2. **SC-002 missed**: raise the thresholds from R4.
3. **SC-003 missed**: split tracks at contradictory readings (impure tracks); merging via appearance as a
   follow-up feature of its own.
4. **SC-005 missed**: read only every third frame, crops in batches on the GPU.

The results of each step go into the measurement report.

## Status after implementation (2026-11-23)

Measured with `tools/jersey_eval.py` against Veo, only as a reference.

**Approach:**
- **Training**: first only artificial. With three adaptations to the real backs, the number of correct numbers
  rose clearly, and no wrong ones remained:
  - narrow digits;
  - shirt-style 1 with a leading stroke;
  - crops as large as in the video.
- **Retraining (R9 stage 1)**: on the own confident readings from scene 705. Scene 722 stayed unseen.
- **Thresholds (tuned on 705)**:
  - agreement 70 %;
  - at least 5 windows.
- **Overlap and reachability**:
  - Two pieces count as simultaneous only when they are seen together for longer than 0.5 s (handover in
    tracking).
  - Reachability is checked at every change (8 m/s plus 1.5 m measurement noise).
  - Weaker pieces join a player who has already been recognised confidently.

**Result (per scene):**

| Target | 705 | 722 |
|---|---|---|
| SC-001 correct with clearly visible back | 4/6 (67 %) | 4/6 (67 %) |
| SC-002 wrong numbers | 0 | 0 |
| SC-003 identities per player | 2.24 | 2.17 |
| SC-004 frames with duplicate number | 0 | 0 |
| SC-005 time for reading | 5 s | 6 s |

**Missed:**
- **SC-001**: The opponent's 15 and 11 fluctuate between similar readings (75, 71, 37) and stay unknown.
- **SC-003**: Most track pieces never show the back legibly; numbers alone cannot connect them.

**Next steps:**
- R9 stage 1 with both scenes and one more round;
- R9 stage 2 (label some backs by hand);
- for SC-003, stage 3 (merging via appearance and path) as a feature of its own.
