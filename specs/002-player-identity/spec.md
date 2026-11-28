# Feature Specification: One Identity per Player across the Whole Scene

**Feature Branch**: `002-spieler-identitaet`

**Created**: 2026-11-23

**Status**: Implemented. SC-001 and SC-004 are missed, SC-002 in scene 705; swaps within a team without legible numbers are not detected (FR-011 only in part), see [research.md](research.md) R3 and R9.

**Input**: User description: "Player identity across the whole scene without Veo: merge track pieces of the same person, even if their back was never legible. Today a real player breaks up over a 25-second scene into about 2.2 identities on average (a figure disappears and reappears as a new player). Merge based on appearance from the video (shirt, shorts, socks, skin and hair colour, body height), running path (where could the player get to during the gap) and existing reliable shirt numbers as anchors; team membership stays. Better to keep apart than to turn two different players into one. Merged players collect the back readings of all their pieces so that more players get their number. All local, no images sent out, Veo only for cross-checking. In the viewer a figure stays the same across gaps."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Follow one player across the whole scene (Priority: P1)

A coach selects a player in the viewer and follows them through the scene. If the player is briefly
occluded (duel, scrum) or lost by the tracking, they reappear afterwards as the same player. They remain
the same entry in the selection, and the camera stays with them, instead of the figure disappearing and a
new, nameless player appearing.

**Why this priority**: Today a real player breaks up into about 2.2 identities on average over 25
seconds. Anyone following a player loses them several times along the way. Every later per-player
analysis, such as running paths or ball contacts, needs a stable identity.

**Independent Test**: For a reference scene, count how many separate identities each real player breaks
up into, before and after. In addition, follow individual players in the viewer across their former break
points as a spot check.

**Acceptance Scenarios**:

1. **Given** a player is occluded in a duel and then detected again, **When** the scene is evaluated,
   **Then** the part before and the part after the occlusion are one player.
2. **Given** two track pieces of the same team whose gap the player could not have covered on foot, e.g.
   40 m in one second, **When** the scene is evaluated, **Then** they are not merged.
3. **Given** two track pieces that are visible at the same time in different places, **When** the scene
   is evaluated, **Then** they never become one player.

---

### User Story 2 - Better apart than swapped (Priority: P2)

If it is unclear whether two pieces belong to the same person, e.g. two teammates in the same shirt who
cross paths in a scrum, they stay apart. A player must not unnoticeably become another player, because a
wrong link distorts running paths and numbers worse than a gap does.

**Why this priority**: A wrong link is hard to spot in the viewer and poisons everything downstream: the
figure jumps to a different place, and the number migrates to another player.

**Independent Test**: In the reference scenes, measure how much of each player's time belongs to a real
person other than their main person. Today that is 6.5 % and 5.7 %, because the tracking jumps from one
player to another in a scrum (about 7 switches per scene).

**Acceptance Scenarios**:

1. **Given** two teammates in the same shirt run close past each other and the tracking loses both,
   **When** appearance and path do not allow an unambiguous assignment, **Then** the pieces remain
   separate players afterwards.
2. **Given** two pieces with different shirt numbers that have been read, **When** the scene is
   evaluated, **Then** they are never merged.
3. **Given** two pieces of different teams, **When** the scene is evaluated, **Then** they are never
   merged.
4. **Given** the tracking jumps in a scrum from one player to another of the same team and then follows
   the other one, **When** the scene is evaluated, **Then** the track is split at that point, and both
   parts are assigned to their correct players or remain separate players.

---

### User Story 3 - More players with a number (Priority: P3)

A merged player collects the back readings of all their pieces. Players whose back was visible too rarely
in every single piece get their number this way. Known numbers become anchors: a piece that belongs to a
player with a number carries that number afterwards.

**Why this priority**: Today players with a clearly visible back remain unknown because each of their
pieces has too few readings on its own. This depends on P1 and improves the result from feature 001.

**Independent Test**: In the reference scenes, compare the number of players with the correct number
before and after. The number of wrong numbers must not increase.

**Acceptance Scenarios**:

1. **Given** a player with three pieces that each have too few back readings on their own, **When** the
   pieces are merged, **Then** the player gets their number, provided the readings together are clear.
2. **Given** a player with a reliable number and a piece without a legible back that belongs to them by
   appearance and path, **When** the scene is evaluated, **Then** the piece carries this number in the
   viewer.

### Edge Cases

- **Same shirt, same height:** Two teammates look hardly different at about 55 pixels of player height.
  Appearance alone is then not enough; path and number must decide, otherwise the pieces stay separate.
- **Substitution:** One player leaves the pitch, another arrives in the same shirt at a similar place.
  These are two people.
- **Goalkeeper:** They wear a different shirt from their team and stay in the penalty area for long
  periods. They are not linked with outfield players.
- **Referee:** Two referees in the same clothing do not become one person.
- **Long gap:** A player is not visible for a long time because they are at the edge of the frame outside
  the camera view or occluded for a long time. The longer the gap, the more places are possible and the
  more cautiously pieces are linked.
- **Identity switch in both directions:** Two tracks swap their players in a scrum. Both tracks are split
  at the same point, and the parts are re-linked crosswise.
- **Brief contact without a switch:** Two players run close past each other and the tracking stays
  correct. Then nothing is split.
- **Duplicate tracks:** Two track pieces briefly follow the same person. That is one person, not two at
  the same time.
- **Lighting:** Shadows and backlight change the colours of a shirt between two pieces.
- **Lying players:** A fallen or lying player looks different from a standing one; this must not prevent
  a link.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST merge track pieces of the same person within a scene into one player and
  use only video frames, camera calibration and data derived from them to do so. Third-party data (Veo
  positions, Veo identities, Veo numbers) must not influence the result.
- **FR-002**: The system MUST take appearance (clothing, skin and hair colour, body height), path (can
  the gap be covered on foot) and shirt numbers that have been read into account for a link.
- **FR-003**: The system MUST NOT link pieces that are visible at different places at the same time,
  that belong to different teams, that carry different reliable shirt numbers, or whose gap cannot be
  covered on foot.
- **FR-004**: The system MUST refrain from uncertain links. If appearance, path and number allow several
  assignments about equally well, the pieces stay separate.
- **FR-005**: The system MUST use the back readings of all pieces of a merged player together for number
  assignment. The rules from feature 001 remain: no number twice at the same time per team, and better
  unknown than wrong.
- **FR-006**: Goalkeepers, outfield players and referees MUST remain separate groups; no links are made
  across these boundaries.
- **FR-007**: The viewer MUST show a merged player as one figure with one entry in the player selection.
  Over short gaps the figure continues to move plausibly; over long gaps it may be hidden, but returns as
  the same figure.
- **FR-008**: The system MUST provide a measurement that determines against a reference:
  - identities per real player;
  - the share of wrongly linked time;
  - the number of players with a correct and a wrong number.

  The reference must not change the result.
- **FR-009**: Images and image crops MUST stay local. No new image data beyond the existing video
  textures reaches the viewer data.
- **FR-010**: Linking MUST work independently of specific shirt colours; it compares pieces with each
  other instead of with fixed colours.
- **FR-011**: The system MUST detect places where a track jumps from one person to another (appearance or
  the number read changes significantly, usually on close contact between two players). It MUST split the
  track there; the parts are then re-linked like all pieces. In case of doubt it does not split if
  appearance and number before and after the point match.

### Key Entities *(include if feature involves data)*

- **Track piece**: a continuous piece in which the tracking followed one person. It has team, time
  range, position per frame and back readings; this already exists.
- **Appearance description**: a summary per track piece of how the person looks in the video:
  - colours of shirt, shorts, socks, skin and hair;
  - body height;
  - how reliable the description is, i.e. how many frames and how good a frame set it comes from.
- **Link**: decision that two pieces are the same person, with its reasoning (appearance, path, number)
  and confidence.
- **Player**: one or more linked pieces, with team and number (or unknown); this already exists from
  feature 001.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A real player breaks up into at most 1.5 identities on average in both reference scenes
  (today 2.24 and 2.17).
- **SC-002**: At most 3 % of player time belongs to a real person other than the player's main person
  (wrongly linked; today 6.5 % and 5.7 % due to identity switches in the tracking). It is measured over
  all players of a scene.
- **SC-003**: At least as many players as today carry their correct number (7 per scene), ideally more.
  At most 5 % of players carry a wrong number.
- **SC-004**: In 10 spot checks per scene, where a player is followed in the viewer across a former break
  point, the camera stays with the correct player in at least 8 cases.
- **SC-005**: Evaluating a 25-second scene takes at most 5 minutes longer than today.
- **SC-006**: The viewer data contain no new image data of players, and no connection carrying image data
  goes out during evaluation.

## Assumptions

- **Basis:** The state from feature 001 applies: own tracking without Veo, shirt numbers that have been
  read with confidence, video textures per player. This is built upon.
- **Scope:** Linking happens only within a scene of about 25 seconds, not across several scenes or a
  whole match. That would be a feature of its own.
- **Reference scenes:** the scenes from video second 705 and 722 of the home match of 2026-11-01. Veo's
  tracks serve only as a reference and are not free of errors themselves. Deviations are spot-checked
  against the video.
- **Target 1.5 instead of 1.3:** The original target from feature 001 was 1.3. 1.5 applies here
  deliberately, because some players leave the visible area entirely or are occluded for a very long time
  and a link would then be a guess. Where there is a choice between 1.3 and more wrong links, SC-002
  takes precedence over SC-001.
- **Visibility:** If a player is not visible at all for a while, the figure does not have to be visible
  during the gap. What matters is that it returns afterwards as the same one.
- **Small players in the frame:** The players are only about 55 pixels tall in the video. Faces are
  neither detected nor used; only coarse colours and height matter.
- **No names:** No names and no biometric features that would make a person recognisable outside the
  scene are stored.
