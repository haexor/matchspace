# MatchSpace Constitution

MatchSpace reconstructs football matches from a single club camera video into an animated 3D
scene shown in a web viewer.

## Core Principles

### I. The Video Is the Only Source of Match Information

Players, shirt numbers, teams, the ball and match events MUST come from the video. What the video
does not show readably MUST stay empty; it MUST NOT be filled from Veo, vereinsfunk or any other
metadata source.

Rationale: the reconstruction shows what the camera saw, and it works for any recording,
including ones without metadata.

### II. Own Tracking, Veo at Most a Second Opinion

Positions, poses and measurements MUST come from MatchSpace's own pipeline. Veo data MAY serve as
a second opinion, but MUST NOT be treated as ground truth, neither as pipeline input nor as the
reference when measuring quality.

Rationale: Veo's data has its own errors; measuring against it would optimise towards them.

### III. Nothing Disappears

Players and the ball MUST NOT vanish abruptly from the scene. Gaps in detection or tracking MUST
be filled, for example by interpolation, so every object moves continuously from its first to
its last appearance.

### IV. Physically Possible Bodies

Every pose MUST be anatomically possible and MUST show a complete body, including players who
fall or lie on the ground. Placeholders, missing limbs or impossible joint angles MUST NOT reach
the viewer.

### V. Contact Between Players Stays Representable

Holding a shirt, clinching and pulling hair MUST remain representable. Collision protection
between players MUST allow such grips instead of pushing the bodies apart.

Rationale: these contacts are often the reason a scene is reviewed at all.

### VI. Quality over Quantity

Work SHOULD push a few scenes to the limit before covering more. For now only home matches are
processed. Tracking from a single camera SHOULD NOT be tuned beyond what that perspective can
deliver; additional cameras are the planned answer to its limits.

### VII. Appearance Comes from the Video

Player appearance MUST be derived from the video. AI-generated images MUST be used unchanged: no
averaging across images and no matching them to the video. The only adjustments allowed take
their values from the video:

- the skin tone, per player
- the kit colours (shirt, shorts and socks), per team and per goalkeeper
- the brightness of the hair, per player
- a global colour adjustment

They change colour and brightness only, never shapes, faces, patterns, numbers or crests.

Rationale: the image AI has its own light, so shirts and hair come out brighter than in the
match. The video shows how they really looked.

### VIII. English Everywhere, Text Through i18n

Code, documentation, file names, switches and data values MUST be in English. User-facing text
MUST go through i18n. The frontend MUST use Nuxt with haex-ui.

### IX. External Services Are Allowed

External services, such as image AI through OpenRouter, MAY be used. "Everything runs locally"
is not a requirement, and using an external service is not a violation of this constitution.

### X. Modular, Switchable Effects

Visual effects MUST be modular and individually switchable, so MatchSpace can later be embedded
in vereinsfunk with only the effects it needs.

## Relation to the spaex Harness

The rules for agents working in this repository live in `.spaex/constitution.md`, which spaex
composes from the molecules in `.spaex/manifest.json`. They apply in addition to this
constitution, which does not repeat them. Planning (`/speckit-plan`) and analysis
(`/speckit-analyze`) MUST check against both documents. Where the two conflict, the conflict
MUST be raised with the owner rather than resolved silently.

## Development Workflow

Features are specified and planned with Spec Kit. A plan's Constitution Check MUST name every
principle above that the feature touches and how it complies. A violation that the owner has
not explicitly accepted blocks the plan.

## Governance

This constitution supersedes conflicting preferences in specs and plans. Amendments MUST land
through a reviewed pull request that the owner approves.

Versioning follows semantic versioning: MAJOR for removing or redefining a principle, MINOR for
adding a principle or materially expanding guidance, PATCH for clarifications and wording.

Every plan and every `/speckit-analyze` run checks compliance with this constitution.

**Version**: 1.1.0 | **Ratified**: 2026-12-07 | **Last Amended**: 2026-12-26
