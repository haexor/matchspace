# Research: Body collision

All decisions for [plan.md](plan.md). Measurements on the demo scene `veo-szene-nah-ki` (20 players, 250 frames) unless stated.

## R1 Existing artifacts (graphify, 2026-12-05)

The fork-point graph (`graphify-out/graph.json`, 9293 nodes) was queried for collision, contact, clearance, overlap and fit.

| Artifact | What it does | Use here |
|---|---|---|
| `tools/pose_selfcontact.py` | arms and hands out of the own trunk (oval cylinder) and head (sphere), hand-set sizes; elbow and wrist turned outwards per frame | replaced in US2 (FR-011) |
| `web/app/lib/scene/head-clearance.ts` | arms out of the figure's skull in the viewer, per frame | replaced in US3 |
| `tools/body_volumes.py` | head sphere and 11 capsules with hand-set radii, `segment_distance`, `overlap`; for contact between players (023) | its `segment_distance` is reused; the volumes stay for contact between players (out of scope) |
| `tools/check_motion.py` | "movements a human cannot make", run at the end of every scene build; rule "Arm in trunk" uses `pose_selfcontact` | its "Arm in trunk" rule becomes "Body part in body part" with the new model (US1) |
| `tools/foot_planting.py` | `contacts(ankle, body, fps)`: frames in which a foot stands; `plant_feet` | reused for standing feet (R6) |
| `tools/pose_limits.py` | `directions_of`, `build`, `limit_directions`: bone directions, lengths, joint limits | reused (R5, R7) |
| `web/app/lib/scene/pose-driver.ts` | fits the figure to the player (uniform scale k from the leg, hip and shoulder width, limb bones set to the player's joint distances) | the body model follows the same fit (R3) |
| `web/app/lib/scene/figure-check.ts`, `penetration.ts` | garment check of the viewer | gets the self-collision measure (US1, US3) |
| `tools/body_girth.py` | girth class per player, sets `entities[].figure` after the scene build | decides which body model a player gets (R8) |
| `tools/motion_update.py`, `/compare` | recompute the motion of a finished scene, keep the previous one as a ghost | before/after clips (FR-014) |
| cloth capsules of 025 (dropped before merging; `specs/025-cloth-motion/research.md` R4, R11) | capsule fit per bone from the template body's weighted vertices (percentile of the distance from the bone), stored in glb extras and `presets.json` | the pattern for the body model's fit and storage (R2) |

No artifact models the whole body with fitted volumes or checks leg against leg.

## R2 Body model: shapes and fit

**Decision**: per preset, a set of part volumes fitted to the template's body mesh in the template build, from the full body before the
build removes the faces under the garments. Every part is a *chain*: a radius per station and a tapered capsule between neighbouring
stations (one station is a sphere).

- **Limbs** (upper arm, forearm, hand, thigh, shin, foot; left and right): stations along the segment between two joints of the 20-joint
  skeleton (thigh and shin 4, arms and foot 3, hand 2). Each station is moved to the middle of the limb's cross-section, as an offset in
  the limb's frame (R3): the calf lies behind the shin bone, the thigh's flesh around the femur is not centred on it.
- **Trunk**: three capsules across the body (pelvis, waist, chest), each from left to right at its height, with the radius of half the
  body's depth there: side by side they give the oval section that a single round capsule cannot (a round trunk capsule as wide as the
  body stood out of the belly by up to 8 cm in 025).
- **Head**: an upright capsule around the skull (the hair is not body), anchored at the neck as the viewer hangs the head on the spine.

Fit: the vertices weighted mostly (weight ≥ 0.5) to the part's bones; at each station the radius is the 70th percentile of their distance
from the station (the head's 60th). At rest the template's skin does not pass through itself, so two parts that may not touch and overlap
at rest shrink there until they only touch. The fit is reported per part (FR-005, SC-007): the share of its skin within 1 cm of the
volume's surface and how far the volume stands out of the skin (95th percentile).

Measured on youth-14-male (share within 1 cm / outward), each step kept because it helped:

| Step | Thigh | Shin | Head |
|---|---|---|---|
| one tapered capsule per limb, head sphere, 85th percentile | 0.58 / 3.1 cm | 0.43 / 3.4 cm | 0.42 / 3.5 cm |
| chains of 3–4 stations, head capsule | 0.58 / 3.3 cm | 0.42 / 3.9 cm | 0.65 / 2.7 cm |
| station offsets in the limb's frame | 0.70 / 2.6 cm | 0.92 / 0.8 cm | 0.65 / 2.7 cm |
| 70th percentile (head 60th) | 0.72 / 1.5 cm | 0.93 / 0.5 cm | 0.61 / 2.3 cm |

For a collision model, standing out of the skin is the worse error (it reports contact that is not there and would push limbs apart for
nothing), so the lower percentile was kept. Hand, chest, pelvis and head still stand out by 2.4–3.6 cm at the 95th percentile (checks.md);
SC-007 is met by the forearm only.

**Rationale**: spheres, capsules and tapered capsules (and compounds of them) are the shapes game physics engines use for ragdolls (Jolt
has sphere, capsule, tapered capsule and compound shapes), so a later body physics feature can use the model unchanged (FR-015). Distance
between two of them is the closest-point distance of two segments minus the interpolated radii: exact enough, fast and differentiable,
which the solver needs (R4). Fitting from the template body keeps the sizes of the figure that is shown, per body type, instead of
hand-set radii.

**Alternatives considered**:
- Hand-set radii scaled by stature (`body_volumes.py`, `pose_selfcontact.py`): what the owner called fiddly; they do not follow the
  slim, average and broad presets.
- Ellipsoids: no closed-form distance between two ellipsoids; slow and fiddly to differentiate.
- The skin mesh itself (triangle against triangle): exact but thousands of tests per frame, not differentiable; kept for the viewer's
  garment check, which already works on meshes.
- Convex hulls per bone: a physics engine handles them, but the distance needs an iterative algorithm (GJK) and no smooth gradient.

## R3 The model on a player

**Decision**: the volumes are stored in the template's rest space relative to the 20-joint skeleton and placed on a player exactly as the
viewer fits the figure (`pose-driver.ts`):

- the scale `k` = (player's thigh + shin) / template's thigh + shin, from the player's joint distances; all radii are multiplied by `k`;
- limb volumes lie between the player's own joints (the viewer sets the limb bones to the player's joint distances); their stations move
  in the limb's frame as `pose-driver.ts` turns the limb (forward towards the bend of knee or away from the elbow's, the pelvis's or
  chest's front while the limb is nearly straight);
- the trunk volumes lie in the trunk's frame: pelvis to neck, left from the hip line at the pelvis and from the shoulder line at the chest
  (as the viewer bends the spine between pelvis and chest), their width from the player's hip and shoulder width;
- the upright head capsule follows the neck in the head frame; template figures keep their fitted scale, matching the body-model contract.

**Rationale**: SC-008 asks that the viewer, without its own arm check, shows no part through another: the correction must therefore be
computed on the body the viewer draws. With the joints from the data and the same `k`, the volumes sit where the drawn body is.

**Alternatives considered**: a fixed model per preset, unscaled: off by up to 10 % for small and tall players.

## R4 Solver: a smooth correction over the motion

**Decision**: a sparse nonlinear least-squares problem per player and *window* (the frames with an overlap, widened by one second on each
side, merged where windows meet), solved with `scipy.optimize.least_squares` (trust-region reflective) and an analytic sparse Jacobian.

- **Unknowns**: a correction of every joint position except the pelvis in each frame of the window (the pelvis and the path stay).
- **Residuals** (weighted):
  - *overlap*: for every pair that may not touch, `max(0, r_a + r_b − tolerance − distance)`, high weight;
  - *bone length*: each bone's length minus the player's length, high weight (exact again after the solve, R5);
  - *closeness*: the correction itself, low weight, higher at the trunk, neck and head than at hands and feet (the limbs give way first);
  - *smoothness*: the first and second differences of the correction over time (no jumps, no jerk; SC-002);
  - *standing feet*: during a stand, the correction of ankle, heel and toe is the same in every frame of the stand (the foot may move as a
    whole for the whole stand, never during it; FR-010), and the foot stays on the ground;
  - *window ends*: the correction fades to zero at both ends of the window.
- **Frames without an overlap** (FR-007 against FR-008, settled in the implementation): frames outside the windows stay bit for bit.
  Inside a window the correction may already rise in the frames before an overlap and fall after it. A strict zero for every frame
  without an overlap would force the jump FR-008 forbids: thighs that go from 2 cm apart to 8 cm into each other within two frames
  would need the correction to jump by 6 cm.

**As built (US2, measured on the demo scene)**:
- *Solve*: Levenberg-Marquardt with a direct banded solve of the normal equations. A frame's unknowns couple only with the next two
  frames. `least_squares(method="trf")` with its iterative inner solver took 108 s for one player (38 s in lsmr alone, because the
  overlap weighs far more than the closeness); the banded solve takes 1-16 s per player. Players run in parallel processes with one
  BLAS thread each; with shared threads it was three times slower.
- *Unknowns*: the limb joints below the trunk of the parts near an overlap (elbow, wrist; knee, ankle, heel, toe) and every joint
  hanging below them. Trunk and head stay: the limbs give way, and freeing the trunk triples the unknowns per frame (the banded solve
  then took 0.2 s per step).
- *Derivatives*: finite differences of the body model's placement for every unknown coordinate, batched into one call, then
  analytically through the closest points.
- *Joint limits*: a term of the problem (the distance to the limited pose beyond what the uncorrected pose has), differentiated
  through `limit_directions` by finite differences. With an identity Jacobian the solve chased the limits: legs moved by up to 58 cm.
  With limits only after the solve, the clamp undid the correction: jumps of up to 18 cm.
- *Standing feet*: a hard condition. A foot's correction is one horizontal shift for its whole stand: shared unknowns, solved by a
  Schur complement beside the banded rest. Where a stand reaches past a fixed window end, the foot does not move. After the limits the
  standing foot is planted again: a two-bone knee in its own plane, with the frame's own lengths. As a soft tie the standing foot
  slid by up to 4 cm.
- *Rejected*: solving on the projected pose (limits, lengths and planting inside the residuals) so that what is solved is what comes
  out. The projection's clamps gave the step derivatives too poor for the solve: it stopped with 54 player-frames left instead of 19,
  and was three times slower with steps large enough to converge.

**Rationale**: the measured trial that decided per frame which leg moves and how far jumped by up to 26 cm between frames: discrete choices
per frame switch from one frame to the next. A least-squares problem over the motion makes one continuous choice for the whole window;
smoothness is a term of the problem, not a filter afterwards that would bring the overlap back. Corrections of joint positions keep the
problem small and its derivatives simple; bone lengths are a residual and made exact afterwards. Windows keep it fast: only about 11 % of
player-frames overlap, so the problems are a few thousand unknowns each. `scipy` 1.18 is in the project environment already.

**Alternatives considered**:
- Per-frame projection (the trial; `pose_selfcontact`): jumps (measured).
- Projection followed by a temporal low-pass filter, repeated: the filter brings overlaps back, and standing feet slide.
- Optimising joint rotations: lengths exact by construction, but a chained Jacobian through the skeleton; position corrections with a
  length term are simpler and the lengths are restored exactly after the solve.
- A physics ragdoll that tracks the motion (Jolt): the later body physics feature; for a correction it adds tuning (motors, stability) and
  is not deterministic enough for a build step.

## R5 Bone lengths and joint limits

**Decision**: after each solve, the corrected poses go through `pose_limits.directions_of`, `limit_directions` (the hard limits of the
scene build) and `build` with the player's lengths: bone lengths are exact and the limits hold. Only the change this makes against the
uncorrected pose is taken, so a frame without correction stays bit for bit (rebuilding a stored pose alone moves it by up to 3 mm:
rounding to mm, lengths per frame). If the limits bring an overlap back, the window is solved again (at most three rounds, the pairs
near the new pose added, more clearance for the rows still over); what remains is reported (FR-013, edge case "no correction possible").

**Rationale**: the same limit functions as the rest of the pose chain, so a corrected pose is as possible as any other (FR-009).

## R6 Standing feet

**Decision**: stands come from `foot_planting.contacts(ankle, body, fps)` on the poses as built (ankle height and speed against the body).
The solver ties the foot's correction to one value per stand (R4); the slip measure of the scene build (mean speed of standing feet) is
computed before and after (SC-003).

## R7 Where it runs

**Decision**: a tool on a built scene, `tools/body_collision.py SCENE` (correct, or `--measure` only), called

- at the end of the scene build (`tools/veo_scene.py`, `tools/motion_update.py`), in place of `pose_selfcontact.keep_arms_out`;
- by `tools/body_girth.py` for the players whose figure (and so body model) it changes.

`tools/check_motion.py` measures self-collision with the same model (rule "Body part in body part"), so the build's final check reports
it (FR-004). The viewer reads the body model from `presets.json` and measures in its figure check (US1, US3).

The viewer no longer corrects template figures with a body model: `template.ts` passes no skull for them (`skullFor`), as the build
has already corrected the poses. `head-clearance.ts` and the skull in `pose-driver.ts` stay for the fallback figure (`avatar.js`)
and for presets built before the body model, which have none.

**Rationale**: the girth class, and with it the body model, is known only after the scene build; a tool on a built scene can run at both
points, and on scenes built before (FR-012). The arm correction today runs inside the pose chain; moving it out loses nothing, the poses
are final there.

## R8 Which body model a player gets

**Decision**: the preset of `entities[].figure` when set (girth class), otherwise the team's preset from `presets.json` (as the viewer
chooses, `presets.ts`). A preset without a body model (built before this feature) is reported and its players are skipped.

## R9 Measurement

**Decision**: one module computes, for a pose sequence and a body model, per frame the depth of every forbidden pair; reports per player
and pair the frames above the tolerance (1 cm) and the deepest overlap, and per scene the totals. The same numbers come from the build
check (`check_motion`), the tool's `--measure`, and the viewer's figure check (TypeScript, same formulas). A shared fixture (joints, model,
expected depths) keeps the Python and TypeScript sides equal.

For the correction it also reports: mean and largest joint change, the change between frames (99th percentile, largest), foot slip before
and after, bone-length change, overlaps it could not remove.

## R10 Contact table

**Decision**: parts that meet at a joint may touch: trunk–upper arm (shoulder), upper arm–forearm, forearm–hand, trunk–thigh (hip),
thigh–shin, shin–foot, trunk–head (neck), and the three trunk capsules with each other. Every other pair is checked, left against right
included (thigh against the other thigh and shin, hand against the other hand, foot against foot).

## R11 Clips for the owner

**Decision**: `tools/motion_update.py` keeps the motion before the correction as the previous motion; `/compare` shows it as a ghost next
to the corrected one. Clips: `tools/viewer_shot.py --page compare --clip` at speed 0.25, and the camera turned to four angles, of crossing
steps, arms in front of the body and hands at the head. Clips stay under `data/work/`.
