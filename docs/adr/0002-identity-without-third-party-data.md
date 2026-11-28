# ADR 0002: One identity per player without third-party data

**Status**: accepted

**Date**: 2026-11-23

**Reference**: [specs/002-player-identity](../../specs/002-player-identity/spec.md),
[ADR 0001](0001-shirt-numbers-without-third-party-data.md)

## Context

Without Veo, one real player fell apart into about 2.2 players of our own over a 25-second scene, and 6–7 % of the
player time belonged to the wrong person. The measurement showed why: there are hardly any real gaps. Mostly,
a track in a crowd first follows player A and then player B, often across the team boundary.

The players are about 55 pixels tall in the video. Colours, size and general image features distinguish
teammates only weakly at this resolution (AUC 0.45–0.70, research.md R1). The recordings show
minors; images must not leave the machine.

> Note (2026-11-28): "images must not leave the machine" was the reasoning for this decision, not a
> project-wide requirement. The owner confirmed that no "everything local" rule exists; the image AI of
> [feature 011](../../specs/011-player-appearance/spec.md) sends crops to an external service by design.

## Decision

1. **Split first, then merge**:
   - If a track wears the shirt of the other team for at least 1 s, it no longer follows its
     person there; it is split. Such a section becomes a piece of the other team, unless a track of that team
     is already running there.
   - If the backs before and after a contact between two teammates read as different confident numbers, the track is
     split as well.
2. **Path and number before appearance**: Pieces are merged by running path (reachable, close to the
   expected position); the same confident shirt number counts strongly, different ones forbid. Appearance and size
   only contribute to the decision.
3. **When in doubt, split**: Pieces are merged only if the best candidate is clearly better than the
   second best (ratio test), in both directions. A figure that disappears and reappears is
   better than one that jumps to the wrong person.
4. **Image features only local and per scene**: The general image model DINOv2-small (Apache-2.0) is located locally
   under `models/hf` and is not checked in. Only feature vectors and sizes per
   detection are stored (`{det}.appearance.npz` under `data/work/`), no images. They apply only within one scene
   and do not go into the viewer data.
5. **Veo only for measuring**: `tools/jersey_eval.py` measures wrongly assigned time and identity switches against Veo; operation
   without Veo reads nothing from Veo.

## Measurement point on switch detection

Before the build-in, all contact spots of both scenes were checked against the known identity switches (research.md R3):

- Appearance from the same second and the running direction do not detect identity switches reliably. The players
  run together during the switch, and the image features barely distinguish teammates.
- The number rarely applies, because the parts around a contact are too short for a confident number.
- The shirt colour of each detection reliably indicates identity switches across the team boundary.

Appearance therefore stays in the merging step only.

## Result

Measured against Veo, with the fixed depth offset of the scene (about 0.9 m) factored out:

| Scene | wrongly assigned time | identity switches ≥ 1 s | identities per player | numbers |
|---|---|---|---|---|
| 705 | 6.9 % → 5.8 % | 9 → 7 | 2.22 → 2.22 | 7, none wrong |
| 722 | 5.7 % → 2.9 % | 5 → 1 | 2.11 → 2.22 | 7, none wrong |

- The wrong time drops clearly, in 722 below the target of 3 %; 705 misses it (identity switches among teammates).
- The identities per player do not drop (target 1.5): Splitting creates new pieces, and hardly any gap
  is unambiguous enough to merge.
- In the viewer, the figure stays with the right player at 4–6 of 10 former break points (target 8). A jump
  to a wrong person was not seen in the samples; mostly the figure ends.

## Consequences

- **Identity switches within a team** without a legible number stay undetected. This is the largest remainder.
- **With own cameras** this gets better:
  - Several viewpoints separate players who occlude each other from one direction (triangulation), so
    tracks in a crowd switch less often.
  - Higher resolution makes numbers legible more often and appearance more discriminative.
  - Then it is worth using appearance already during tracking instead of only afterwards.
- **Model**: DINOv2-small has to be downloaded locally once; if it is missing, tracks are split and merged
  without appearance (with a notice).
- **Computing time**: about 55 s per scene for the image features (once, then cached).

## Rejected alternatives

- **Colour means per track as the main feature**: With uniform shirts they do not separate teammates (AUC around 0.5).
- **Dedicated re-identification model (OSNet or similar)**: trained on pedestrians of 128–256 pixels, weights only
  from third-party sources; only worthwhile if general image features are not enough at higher resolution.
- **Global assignment of all pieces (network flow)**: better with many simultaneous gaps, but without built-in
  caution; not needed with 0–5 clear gaps per scene.
- **Appearance already during tracking**: the more fundamental way, but a rebuild of `track_players.py`; only with
  own cameras.
