# Replay feasibility

## Time and action

**Decision** Use scene `veo-szene-nah2-ki`, track `opponent-66`, frames 68 through 192 inclusive. Source file `nah2_4928.mp4` starts with this scene. Select the nearest source frame at 30000/1001 fps for each scene time.

**Rationale** The two lenses show the player controlling the ball at the touchline, cutting inside, accelerating and releasing it. Contact candidates at 108 and 188 have confidence 1.00 and 0.47. The precise release frame is uncertain. The ball is already moving away by frame 192. The scene's filled ball ranges are 0–58 and 193–248. Keep the end of the move visible in both source lenses when judging the timing.

**Alternatives considered** Frames 90–214 include 22 filled ball samples after the release. The first close scene is a less distinct change of direction. Do not invent a recipient.

## Motion

**Decision** Record support and flight candidates from the original full track, then adjust the final poses of the subject only. Limit horizontal pivot compensation to 5 cm, taper corrections, use existing leg IK, and protect contact windows. Reject a correction that worsens joint limits, floor clearance or drift. Add a short gravity-based vertical arc across plausible gaps between alternating supports during running. Keep measured vertical motion outside these intervals.

**Rationale** The final body build grounds the lowest body point. A bounded translation after that step preserves the measured joint angles during flight. The trial calculation on 34 consecutive support pairs reduced summed planar travel from 30.4 to 12.8 cm but added a joint violation at 191. That trial is unsuitable for delivery. Compare on identical original pairs including skipped corrections and separately report the six pre-existing violation frames. Measure sole drift and transitions again after retargeting.

**Alternatives considered** The full replacement of strides in 023 US2 worsened crouch and ankle angles (see `specs/027-natural-body/spec.md`). Changing the shared scene pipeline would affect unrelated scenes before the experiment is judged.

## Image

**Decision** Use the viewer's dressed template and its existing pose driver. Export visible geometry, UVs and per-frame bone transforms to a private cache. Use Blender Cycles for the still and offline views. Start with a short benchmark and use different sampling budgets for film and still. Use the same frozen scene and camera for the movement comparison. Use the calibrated camera centre with a rectilinear framing for the recording angle and retain the actual source separately.

**Rationale** Blender 5.2.3 starts in background mode. The local youth template shares one skin across its body and garments. The scene has an appearance atlas and pitch imagery, with no individual face records. The web stage can report ready before the figures exist. Verify all participating meshes. The source lens changes near midfield, so one unmodified lens crop loses part of the action.

**Alternatives considered** A full engine migration would prevent a cheap comparison. The old avatar bake only follows one legacy skin. The interactive capture uses a different shading path and cannot establish the attainable offline result. A new measured 3D environment would require more captures.
