# ADR 0003: Own reference instead of Veo

**Status**: accepted

**Date**: 2026-11-23

**Reference**: [specs/003-own-reference](../../specs/003-own-reference/spec.md),
[ADR 0001](0001-shirt-numbers-without-third-party-data.md), [ADR 0002](0002-identity-without-third-party-data.md)

## Context

Up to feature 002, Veo was the truth for every measurement. There were three problems with that:
- Veo is not always reliable.
- Veo only knows players to whom it has given a number itself.
- The measurement had to factor out a depth offset of about 0.9 m between scene and Veo across the board, without
  knowing who is right.

In addition, operation without Veo still depended on the Veo base match (match periods, clock, teams) and started the
camera calibration at Veo's camera position. With own cameras there is no Veo data.

## Decision

1. **Truth from own answers**:
   - The reference is the assignment of the evaluation, corrected at disputed spots. Disputed are occlusions,
     track ends in the middle of the pitch, splits and merges, numbers and contradictions with Veo.
   - The user decides only these spots, in a local review tool with short video clips.
   - For each scene, 5 random control spots are added. They estimate how many errors remain undetected outside the disputed
     spots.
2. **Deliberate trade-off**:
   - The user wants to rework only disputed spots. At inconspicuous spots the reference therefore follows the
     own evaluation.
   - The report states the coverage (open, unclear, orphaned) and the estimate from the control spots.
3. **Measuring per detection**: Identity is measured on detections, not on the position of the scene. The blanket
   depth offset is dropped.
4. **Position from the pitch geometry**:
   - If a foot stands on a pitch line, the true position is known. Every position source is checked against it.
   - Result for 705 and 722: The finished scene is accurate to 0.1–0.4 m at the central lines. The box bottom edge
     and Veo place the players about 1 m too close to the camera.
   - The offset from feature 002 was therefore mostly Veo's error.
5. **Veo only as a second opinion**:
   - Veo appears only with `--veo`, as a second column and as a list of contradictions.
   - Without `--veo`, no Veo code is loaded.
6. **Operation entirely without Veo**:
   - An own match description (`match.json`, without personal names) replaces the Veo base match.
   - The calibration starts from a grid of possible camera positions instead of at Veo's camera position or Veo's corners.
   - A check run with an audit hook proves that no Veo file is opened.
7. **Lens data remain an input**: Focal length, distortion and position of the lenses are properties of the camera and
   come with the recording. Own cameras need their own lens calibration for this (a feature of its own).
8. **Data protection**:
   - The review tool runs only on `127.0.0.1` and loads nothing from outside.
   - The reference contains only frame, lens, box, role, neutral identifier, number and answer, no images and no
     names.

## Consequences

- Measured values from features 001 and 002 that were determined against Veo are re-classified against the own reference
  (research.md).
- After every new evaluation, `review_spots.py` recreates the spots. Decided spots are found again via their
  boxes; only new ones are open.
- At most 3 people per question; larger crowds become several questions: 77 and 103 spots per 25-second scene.
  That is a lot for 10 minutes; the occlusion threshold is adjustable.
- Results with the same camera are bit-identical without Veo to the run with the Veo base match.

## Rejected alternatives

- **Marking every sample** (every person every 2 s): more reliable, but rejected by the user as too much manual work.
- **Ready-made review tools** (CVAT, Label Studio): large, own data storage, oversized for 60 questions per scene.
- **Checking position against Veo**: Veo itself is offset by about 1 m; the pitch geometry is the independent yardstick.
- **Replacing Veo's lens data**: only worthwhile with own cameras.
