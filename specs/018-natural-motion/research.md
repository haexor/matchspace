# Research: Natural motion and body feints

## R1: Where motion is lost today (findings, 2026-11-30)

- Data: 20 joints per player and frame (no rotations, no spine). Body readings from SAM 3D Body: 70 MHR points per person and frame
  (`*.det.json.body.npz`: `kp3d`, `kp2d`, `box`, `cam_t`), among them both acromions (67, 68) and the neck (69); no spine points, no
  per-point confidence.
- `pose_limits.smooth_directions`: per bone a forward/backward rate limit and a 2nd-order Butterworth applied zero-phase; trunk (neck)
  and pelvis (Hip) 6 rad/s and 3 Hz, shoulders 8 rad/s and 3 Hz, head 10 rad/s and 4 Hz, limbs 15-30 rad/s and 5-6 Hz.
- `pose_limits.limit_directions` (3-4 times): lean ≤ 35°, hip line forced perpendicular to the trunk (no pelvis tilt of its own),
  shoulder girdle twist ±45° and tilt ±20°, shoulders rebuilt with a fixed 18° droop (no shrug).
- `limit_turn`: whole-body yaw ≤ 540°/s.
- Path: `track_limits.physical` (8 m/s² averaged over 0.4 s), `smooth_track` (depth ≈ 0.3 Hz, sideways Savitzky-Golay 15/2),
  `refine_position` (Gaussian σ 5 frames).
- Viewer: hips frame from the hip line, chest frame from the shoulder line, both with one shared "up" (pelvis→neck); spine bones slerped;
  clavicles copy the chest; linear interpolation between frames.
- Body model reads the nearest of 29.97 video frames per 25 fps scene frame (one video frame in six unused).
- The demo scene `veo-szene-nah-ki` has body readings (`data/work/veo-2026-11-01/nah/nah.det.json.body.npz`); the foul scene
  `veo-szene-722` has none (motion from the keypoint fit with running patterns).

## R2: How to measure liveliness

- **Decision**: per player and body part an angle (or offset) series: trunk lean sideways and forwards (pelvis→neck against vertical, in
  the body's heading frame), trunk twist (shoulder line yaw minus hip line yaw), pelvis tilt (hip line against horizontal), shoulder tilt
  (shoulder line against horizontal), sideways body shift (pelvis position across the heading, after removing the path's 0.5 s mean).
  For the raw reading (body model, rotated into the world, before any smoothing or limit) and for the shown motion (the scene's poses).
  Band of human movement 0.5-6 Hz, jitter above 6 Hz (25 fps: up to 12.5 Hz). **Kept share** = least-squares gain of shown onto raw in the
  band (how much of the measured movement the figure makes, 1 = all, phase-aligned), plus the band-limited correlation (does it make it at
  the same time). **Jitter** = RMS of the shown series above 6 Hz (deg or cm). Feint candidates: peaks of the band-passed raw angular
  speed of trunk, pelvis and shoulders and of the sideways shift's acceleration, ≥ 0.4 s apart, sorted by size, with video time.
- **Rationale**: gain and correlation separate "smaller than measured" from "late or different"; the band split separates motion from
  noise without trusting either series fully. Same numbers on repeat (deterministic).
- **Alternatives**: amplitude ratio alone (rewards noise); comparing with Veo (not allowed as truth); judging only by eye (no baseline).

## R3: Smoothing that trusts good readings

- **Decision**: (a) outlier rejection: a reading counts as a single-frame jump when it differs from the median of its ±2 neighbours by
  more than a body-part threshold and the neighbours agree with each other; it is replaced by the interpolation of the neighbours.
  (b) a fixed-lag Rauch-Tung-Striebel smoother per angle series with a constant-acceleration model: process noise from the human limit
  of angular acceleration of that body part; measurement noise per frame from the reading's quality: player height in the image (pixels;
  noise ∝ 1/height²), the reading's agreement with its neighbours, occlusion (share of the box overlapped by another player), and lying
  (unchanged handling). (c) rate caps at physical limits (trunk and pelvis 15 rad/s, shoulders 20 rad/s) instead of 6/8.
  Limbs keep today's filter in the first step and move over once the measurement shows the trunk works.
- **Rationale**: a fixed 3 Hz cut-off removes a 0.2 s shoulder drop (energy at 2-5 Hz); a quality-weighted smoother keeps it where the
  reading is clear and smooths hard where the player is small or hidden. The RTS smoother is zero-phase in effect (forward and backward),
  like today's filtfilt, so timing does not shift.
- **Alternatives**: raising the Butterworth cut-off for all (brings noise of far players back); 1€ filter (causal, lags; we process
  offline); learned motion prior (no training data, opaque).

## R4: Pelvis, back and shoulders from the data

- **Decision**: pelvis frame from the hip line and the pelvis→neck "up" made orthogonal to the hip line (instead of the hip line forced
  orthogonal to the trunk): the pelvis may tilt up to ±20° against the trunk (hip drop of standing on one leg and of feints is 5-15°).
  Chest frame from the shoulder line and the neck: its own "up" (shoulder line→neck), so lower and upper back can bend differently; the
  shoulder girdle keeps its twist ±45° and tilt ±20° as today. Shoulder lift: the droop of the shoulder joints of the reading against the
  chest's up gives the clavicle elevation, limited to 0-30°; the shoulder joint is no longer rebuilt with a fixed droop where a reading
  exists. The 20-joint format stays: the chest frame and the clavicle lift are derived from the existing shoulder joints and the neck, and
  the viewer derives Spine/Spine1/Spine2 from pelvis and chest frames and lifts the clavicle bones.
- **Rationale**: these are the degrees of freedom a feint uses; all three come from points the body model already delivers.
- **Alternatives**: storing the body model's internal joint rotations (spine) — needs a new run of the body model on all scenes and a
  different reader; deferred until the measurement shows it is needed.

## R5: Weight shifts in the path

- **Decision**: split the path into a component along the heading (calm, as today) and across it. The sideways component takes the
  body model's pelvis offset relative to the feet (the body leans and shifts over the standing foot) where readings exist, smoothed with
  the same quality-weighted smoother as R3 (σ by image size); the acceleration limit across the heading rises to the human value for
  lateral pushes (about 12 m/s² over 0.2 s instead of 8 m/s² over 0.4 s). Straight runs stay as calm because their sideways component is
  near zero; the measurement checks the jitter (SC-002).
- **Alternatives**: loosening the path smoothing as a whole (brings back detector jitter).

## R6: Running patterns with follow-through (FR-013a)

- **Decision**: from the path alone (no readings): arm swing amplitude grows with speed (the clips already carry it at their speed; add
  counter-rotation of shoulders against pelvis proportional to cadence), trunk bounce vertical with step phase, lean into curves
  (tan θ = v²/(g r), capped at 25°), lean forward with acceleration, sideways shift of the pelvis over the stance foot (2-4 cm at a jog).
  Values from the biomechanics of running; no feints.
- **Alternatives**: more motion clips (none are licensed for us beyond the current one), procedural feints (rejected by the owner:
  nothing invented).

## R7: Rebuilding poses of an existing scene and keeping the previous motion

- **Decision**: `tools/motion_update.py SCENE --run <the veo_scene.py arguments>` runs the scene pipeline into a temporary folder,
  checks that entities and frames match the target scene, moves the target's `poses/` and `tracks.bin` into `motion.previous/` (once,
  with a note of the date and the code version) and copies the new ones in; `meta.json` gets `motion: { version, previous }`. Looks,
  faces, kit and the rest of the scene stay untouched. Derived scenes (`veo-szene-nah-ki` from the `nah` run) are rebuilt from the run
  they came from.
- **Alternatives**: re-running the whole scene (overwrites looks and AI data); a viewer switch between two pose files only (no rebuild).

## R8: Comparison page and clip

- **Decision**: `/compare?match=SCENE&player=ID&from=S&to=S&speed=0.25`: the figure plays the current motion; the previous motion is the
  same figure as a translucent ghost (shared materials with opacity 0.35, no depth write); the original video at the same time beside it
  (existing reference video component); loop over the range. Clip export: `tools/viewer_shot.py --page compare --clip OUT.mp4` steps the
  page frame by frame (page hook `window.__compare.setFrame`, awaited per frame through `window.__compare.poseReady`) and encodes with
  ffmpeg; written under `data/work/` (minors).
- **Alternatives**: side by side (owner chose overlay); browser-side recording (MediaRecorder gives variable frame rate, harder to judge).
