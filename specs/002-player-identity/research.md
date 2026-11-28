# Research: One Identity per Player across the Whole Scene

**Feature**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md) | **As of**: 2026-11-23

Measurements on scenes 705 and 722 (local, Veo only as a reference); the basis is the state after
feature 001.

## R0 Finding: Where identity breaks today

| Scene | Identities per player | wrongly assigned time | identity switches ≥ 1 s | Tracks | without reference |
|---|---|---|---|---|---|
| 705 | 2.24 | 6.5 % | 7 | 38 | 7 |
| 722 | 2.17 | 5.7 % | 7 | 44 | 11 |

Most break points are **not gaps but identity switches**: A track first follows player A in a scrum, then
player B. The pieces of a real player therefore often overlap for a long time; an example is own 15 in
scene 705 with 5 pieces and up to 495 shared frames. Real gaps (the piece ends, another begins) occur
only about 5–8 times per scene: 0–13 s long, 1.5–25 m wide, with 0–8 candidates of the same team nearby.
This gives the spec addition FR-011: first split identity switches, then link all pieces.

**Baseline on the finished scene** (T003, `jersey_eval.py`, report `scene_S.identity-before.json`):

| Scene | Identities per player | wrongly assigned time | Switches ≥ 1 s | Depth offset to Veo |
|---|---|---|---|---|
| 705 | 2.22 | 6.9 % | 9 | +0.89 m |
| 722 | 2.11 | 5.7 % | 5 | +0.96 m |

The finished scene places the players, via the foot points of the joint points, about 0.9 m further from
the camera than Veo on median (the raw tracks lie 0.3 m next to Veo). Without correction, neighbours in a
scrum would thereby count as a swap: 10.3 % and 11.2 % wrong time. The measurement therefore removes this
fixed offset. Which position is closer to reality is a separate question of position accuracy and not
part of this feature.

## R1 Appearance: a weak feature at 55 pixels

**Measurement** (AUC: 0.5 = chance, 1 = perfect separation between "same person" and "other teammate",
pieces of the same team):

| Feature | 705 | 722 |
|---|---|---|
| Colour of shirt (median Lab) | 0.45 | 0.55 |
| Colour of shorts | 0.50 | 0.67 |
| Colour of socks | 0.45 | 0.55 |
| Colour of skin (forearm) | 0.51 | 0.59 |
| Colour of hair | 0.64 | 0.62 |
| Body height (shoulder to ankle, relative) | 0.64 | 0.68 |
| Image features DINOv2-small (whole box, averaged) | 0.60 | 0.70 |

- **Decision**: Appearance is not a main feature for gaps of seconds. It enters the link as a weak,
  cautiously weighted feature:
  - image features from DINOv2-small, local, Apache-2.0, weights under `models/hf`, not checked in;
  - body height.

  When detecting identity switches, on the other hand, it compares frames from the same second (same
  lighting, similar size in the frame). Whether it carries there is decided by the first implementation
  step with a fixed criterion (R3).
- **Rationale**: The measurement shows that colours hardly distinguish anything with uniform shirts and
  55 pixels of player height. A strong weight would result in wrong links (against SC-002).
- **Alternatives considered**:
  - Fixed colour classes: violates FR-010 and does not separate teammates.
  - Dedicated person re-identification model (OSNet or similar): trained on pedestrians of 128–256 pixels,
    weights only via third-party sources; only if DINOv2 is not enough for switches.
  - Training a re-identification model of our own with pairs from reliable track pieces: conceivable as
    later self-training as in feature 001, but only after measurement.

## R2 Running path and number as main features

- **Decision**: For gaps, mainly path and number decide.
  - **Reachability**: distance at most 8 m/s × gap + 1.5 m measurement noise; already so in feature 001.
  - **Expected position**: From the end of one piece, the last speed is extrapolated, with an
    uncertainty that grows with the gap. Costs result from the distance of the new start to the expected
    position in units of uncertainty.
  - **Number**: Different reliable numbers prohibit a link (FR-003). The same reliable number lowers the
    costs strongly; already today via `merge_by_number`.
  - **Uniqueness (FR-004)**: An end is only linked to a start if its cost lies clearly below that of the
    second-best candidate (ratio test), and vice versa. Otherwise both stay separate.
- **Rationale**: The break points with a gap often have zero or one candidate. There the path decides
  reliably; with several candidates the ratio test prevents guessing.
- **Alternatives considered**: Global assignment over all pieces (network flow with minimal cost): better
  with many simultaneous gaps, but without built-in caution. Greedy with a ratio test is enough for 5–8
  gaps per scene. Ceiling as a `ponytail:` comment.

## R3 Detecting identity switches (FR-011)

- **Decision**: Candidates are contact points. These are frames in which a track comes closer than 1.5 m
  to another track or detection of the same team. Around each contact point it is compared whether the
  track afterwards resembles its own past or that of the counterpart more. Three pieces of evidence:
  1. **Motion**: If the running direction before the contact is extended, does it fit the path afterwards
     better than the swapped assignment?
  2. **Number**: Different reliable readings before and afterwards (from the back readings of 001, voted
     per part).
  3. **Appearance**: Image features per 1 s before and after the contact, compared with the features of
     the counterpart in the same time.

  A split happens only if the evidence together clearly points to a switch; in case of doubt not.
- **First implementation goal**:
  - First evaluate the 7 known switches per scene and about 100 contacts without a switch, with the Veo
    reference only for measuring.
  - **Criterion**: at least 5 of 7 switches detected with at most 1 false split per scene.
  - If this is not reached, splitting remains limited to cases with number evidence, and SC-002 is openly
    reported as missed.
- **Rationale**: Switches happen almost only on close contact. This keeps the number of check points
  small, and long quiet stretches are never split. Frames from the same second compare better than across
  a long gap (R1).
- **Alternatives considered**:
  - Break point detection over the whole feature sequence (change point): too many false alarms with
    weak appearance.
  - New tracking with appearance already at the assignment: the more fundamental way, but a rebuild of
    `track_players.py`. For later, when own cameras supply higher resolution.

### Result of the measurement checkpoint (T011)

Measured at all contact points (under 1.5 m) of the raw tracks, against the switches according to the
reference. A swap of two tracks counts as one event.

| Evidence | 705 (about 7 switches, 101 contacts) | 722 (3 switches, 115 contacts) |
|---|---|---|
| Number before/after | 0 detected: no part around a contact has a reliable number on both sides | 0 |
| Appearance (DINOv2, per 1 s before/after, with counterpart) | Swap score mostly around 0, only 2 of 7 positive | not discriminating |
| Motion (running direction straight versus swapped) | Sign mostly wrong: the players run together at the switch | inconsistent |
| **Colour per detection** (new) | 3 detected, 1 false alarm | 2 detected, 4 false alarms according to the reference |

Many switches cross team boundaries: A track "us" follows an opponent in a scrum (example 705:
`own-1002` wears opposing shirts from frame 510). The colour class of each detection shows this, even
though the track as a whole has one team. The "false alarms" in 722 also clearly wear the other shirt;
the reference does not see them because it only knows players with a Veo number.

- **Decision**: No evidence meets the criterion (5 of 7, at most 1 false split).
  - Splitting happens at stretches of foreign shirt colour (from 1 s, colour smoothed over 0.4 s). A
    track in a foreign shirt surely no longer follows its person; that is not a weak hint but a
    contradiction. The foreign stretch becomes a piece of the other team, unless a track of this team is
    already running there (then it is a duplicate and is dropped).
  - In addition, the number remains: different reliable numbers before and after a contact of the same
    team.
  - Appearance and motion do not check switches. Appearance stays for linking, where it prevents a wrong
    link (722) and enables a correct one (705).
- **Effect on the raw tracks** (before linking):

  | Scene | wrong time | Switches | Identities |
  |---|---|---|---|
  | 705 | 6.4 % → 5.4 % | 7 → 5 | 2.17 → 2.28 |
  | 722 | 5.9 % → 2.8 % | 7 → 2 | 2.06 → 2.00 |

- **Limit**: Switches between two players of the same team without a legible number remain undetected.
  That is the largest remainder in 705. Only sharper images (own cameras, several viewpoints) help here,
  see ADR 0002.

## R4 Numbers over merged players

- **Decision**:
  - The back readings of all pieces of a player are voted on together: `jersey_identity.vote` per player
    instead of per track.
  - Afterwards `assign` (no number twice) and `merge_by_number` (anchor) apply as before, now at player
    level.
  - Identity switches also split the readings: Each part has only its own readings.
- **Rationale**: Today players remain unknown because each piece has too few windows on its own (for
  example the opposing 15 with 46 % agreement because the track contains two people).

## R5 Flow, cache and modules

- **Decision**:
  1. `tools/appearance.py` (new): image features and height per detection, single video pass.
     Cache `{det}.appearance.npz` per detection (frame, lens, box), like `{det}.numbers.npz`:
     independent of track formation. No images, only feature vectors (384 + 384 numbers). They describe
     a person only within this scene and are not carried over into the viewer data.
  2. `tools/identity_link.py` (new, pure logic): contact points, switch check, splitting, linking with
     ratio test.
  3. `tools/own_scene.py`: flow `own_identities` → load features and readings → split → link → numbers
     per player. The return shape stays `{(team, number|1000+k): (colour, goalkeeper, {frame:
     row})}`, `veo_scene.py` does not notice.
  4. `tools/jersey_eval.py`: The report additionally counts the share of wrongly assigned player time
     (SC-002) and identity switches.
- **Rationale**: The separation into video access, pure logic and integration makes the logic testable
  without video. The cache per detection proved itself in 001.

## R6 Viewer

- **Decision**: no change needed.
  - A player with several pieces is one entity. Gaps up to 1 s are bridged (`OWN_GAP`), longer ones hide
    the figure, after which it returns as the same one (FR-007).
  - The spot checks for SC-004 run via `?player=…&mode=follow` at former break points.

## R7 Tests

- **Decision**: `unittest` as in 001. Pure logic in `identity_link.py` with artificial tracks:
  - gap reachable or not; ratio test with two candidates;
  - different numbers prohibit; teams separate; goalkeeper separate;
  - swap of two tracks at a contact is detected; passing by without a switch remains.

  For `appearance.py` there is a test of the shape and of the cache with a tiny artificial video.

## R8 Measures

Measured with `tools/jersey_eval.py`, Veo only as a reference:
- identities per reference player (SC-001);
- wrongly assigned time over all players (SC-002);
- correct and wrong numbers (SC-003);
- reading time (SC-005).

SC-004 is spot-checked in the viewer (10 former break points per scene).

## R9 Result (T015–T018)

On the finished scene, `jersey_eval.py`, depth offset removed:

| Scene | wrongly assigned time | Switches ≥ 1 s | Identities per player | Numbers |
|---|---|---|---|---|
| 705 | 6.9 % → 5.8 % | 9 → 7 | 2.22 → 2.22 | 7, none wrong |
| 722 | 5.7 % → 2.9 % | 5 → 1 | 2.11 → 2.22 | 7, none wrong |

| Target | Status |
|---|---|
| SC-001 identities ≤ 1.5 | missed: 2.22 in both scenes |
| SC-002 wrong time ≤ 3 % | 722 reached (2.9 %), 705 missed (5.8 %) |
| SC-003 ≥ 7 correct numbers, ≤ 5 % wrong | reached: 7 each, none wrong |
| SC-004 8 of 10 spot checks | missed: 705 about 5–6, 722 4 of 10 |
| SC-005 ≤ 5 min more | reached: about 30 s, on the first run plus 55 s of image features |
| SC-006 no new image data | reached |

- **Spot checks (SC-004)**: Per scene 10 former break points of the raw tracks, crops of the player 1 s
  before and after, viewed in the video. In 705 certainly the same in 4, plausible in 2, lost in 2,
  questionable in 2. In 722 the same in 4, in 6 the figure ends. A jump to a wrong person was not among
  them.
- **Why the identities do not decrease**: Splitting at foreign shirts turns 38 and 44 tracks into 40 and
  51 players. Only 2 and 0 gaps are linked, because the second-best candidate is almost always close.
  This is the intended caution (SC-002 before SC-001), but at 55 pixels of player height it gives too
  little discrimination.
- **Next levers**:
  - own cameras (resolution, several viewpoints), see ADR 0002;
  - using appearance already during tracking;
  - self-training of a re-identification feature on reliable pieces (like the number reader).
