# Feature Specification: Three r187 Upgrade

**Feature Branch**: `030-three-r187-upgrade`

**Created**: 2026-12-13

**Status**: Draft

**Input**: User description: "Move the web viewer from three 0.170.0 to 0.187.0, as decided by feature 029 (records/three-r187.md, decision ADOPT). Keep every test green, remove deprecated-API warnings, review the lighting change the new version brings, keep soft shadows, keep frame time, add no dependency."

## Background

Feature 029 measured the upgrade in a throwaway copy and decided ADOPT. What it found: all 575 viewer tests pass after one fix, the type check passes after
three API fixes, one lighting patch needs to be adapted, the post-processing hook needs a rewrite, one soft-shadow setting is removed by the new version,
and the other ten files with custom shader code keep working. Frame time on the NVIDIA card is equal (13.46 to 13.26 ms, noise 0.2 ms). The picture changes
slightly: skin and fabric come out a little brighter and a little less contrasty (jersey green 37.8/112.5/69.4 becomes 40.5/113.4/71.1), under 0.1 % of
pixels change by more than 24 levels, mean absolute difference 0.33 to 0.47 of 255. No geometry, shadow, outline or shader-error changes were seen.

The upgrade is also the precondition for the Spark splat stadium (feature 029 record `spark-splat-stadium`), which needs a newer three version.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - The viewer runs on the new version without regressions (Priority: P1)

The owner opens the viewer on the scenes used in earlier features and sees the same scene as before: same geometry, outlines, shadows, cloth, camera
behaviour and controls. Nothing is broken and the browser console shows no warnings about removed or deprecated three features.

**Why this priority**: Without this the upgrade cannot be merged; it is the minimum slice and carries all the risk.

**Independent Test**: Run the full automated checks (tests, type check, lint, static generation), open two fixed scenes at fixed times with the viewer's
screenshot tool, compare against the same shots from the old version, and read the browser console.

**Acceptance Scenarios**:

1. **Given** the upgraded viewer, **When** the automated checks run, **Then** all tests, the type check, lint and static generation pass with the same number of
   tests as before or more.
2. **Given** a fixed scene and time rendered by the old and the new version with film grain and cloth off, **When** the images are compared, **Then** no
   geometry, outline, shadow or shader-error difference is visible and the changed-pixel figures stay within the ones feature 029 measured (under 0.1 % of pixels
   above 24 levels).
3. **Given** the viewer running on any scene for one minute, **When** the browser console is read, **Then** it holds no warning or error from a removed or
   deprecated three feature.
4. **Given** the cloth, outline, id and stadium effects, **When** each is switched on and off, **Then** each still works on its own (constitution X).

---

### User Story 2 - The owner judges every visible change blind (Priority: P1)

Every visible change the upgrade brings is shown to the owner as a blind comparison: pairs (and short clips) of old and new rendering of the same scene, time and
camera, in random left/right order, without any label, number or filename that reveals which is which, and without any statement from the assistant about which is
better. The owner judges each pair for themselves ("A better", "B better", "no difference") and may add a note. Only after the owner has judged all pairs are the
answers revealed together with the key and the measured numbers. The owner's verdicts decide what ships: for each change the owner either accepts the new look or has the
old look restored by a deliberate re-tune.

**Why this priority**: The look was approved by the owner in features 021 and 022. A measured brightness shift or a softer or harder shadow is a judgement about
appearance, and the owner wants to form it without being steered. The measured numbers help only after the owner has judged.

**Independent Test**: Build the blind set for the reference scenes, give it to the owner, collect the verdicts, then reveal the key. The pairs, the random order and the key
are stored so the result can be reproduced and checked.

**Acceptance Scenarios**:

1. **Given** a set of changes (skin and fabric lighting, shadows, anti-aliasing and ambient occlusion, any other change the comparison finds), **When** the blind set is built,
   **Then** every change appears as at least one pair at the same scene, time, camera and zoom, with film grain and cloth off for stills, plus a short clip for anything that
   moves (shadow flicker, edge crawl).
2. **Given** the blind set, **When** the owner views it, **Then** nothing in the pictures, names, order of files, page text or metadata reveals which side is old or new, and the
   owner records "A", "B" or "no difference" per pair.
3. **Given** a few pairs where old is compared with old (identical renderings), **When** the owner judges them, **Then** the answers show whether the owner can tell identical
   pictures apart (a control that tells how much a "difference" is worth).
4. **Given** the owner has judged every pair, **When** the key is revealed, **Then** the report lists per change: the owner's verdict, which side was new, and only then the
   measured numbers (fidelity colour difference to the video, pixels changed, console warnings).
5. **Given** a change the owner prefers in the old rendering, **When** the look is restored, **Then** the restoring re-tune is a global adjustment, not a per-image fit
   (constitution VII), stays switchable (constitution X), and the owner is shown a second blind round for that change.

---

### User Story 3 - Soft shadows keep their quality (Priority: P2)

The soft-shadow filter used today is removed by the new version, which silently falls back to a harder filter. The replacement is chosen so that, in the owner's blind
judgement (User Story 2), shadows are not worse than today: same softness, no new artefacts such as banding or noisy edges.

**Why this priority**: Shadows are visible in every frame; a quiet fallback would degrade the picture without any test failing.

**Independent Test**: Render a close player shadow on the reference scene with the old and the new version at the same time and compare edge softness and artefacts.

**Acceptance Scenarios**:

1. **Given** a close view with a player shadow on the pitch, **When** old and new version are compared blind, **Then** the owner does not rate the new one worse, and no
   banding, acne or flicker appears over a short clip.
2. **Given** the new version, **When** the viewer starts, **Then** the removed soft-shadow setting is no longer used and no console warning remains.

---

### User Story 4 - Frame time and dependencies stay as they are (Priority: P2)

The viewer runs at the same speed on the NVIDIA card and the project gains no dependency.

**Why this priority**: These are the conditions under which feature 029 decided ADOPT; if they fail the decision changes.

**Independent Test**: Frame-time windows with the viewer's screenshot tool on the NVIDIA card (old and new build interleaved) and a diff of the dependency files.

**Acceptance Scenarios**:

1. **Given** old and new build measured interleaved on the NVIDIA card, **When** the means over at least five windows each are compared, **Then** the new one is not
   worse than +10 % (feature 029 measured -1.5 %).
2. **Given** the change, **When** the dependency files are compared with the base, **Then** the only changes are the two version numbers for three and its type
   package and their lock entries.

---

### Edge Cases

- The adapted text match in the skin-light patch stops matching in a future three version: this patch must fail loudly (a test that notices) rather than silently do nothing.
- Quality settings below "high" (lower shadow, ambient occlusion, anti-aliasing tiers) must keep working on the new version, not only the high setting used for the
  comparison images.
- The post-processing chain's visibility hook relied on a public field that no longer exists: it must keep hiding what it hid (garment shells, helper objects)
  from the ambient-occlusion pass; hidden objects must not leak darkening into the picture.
- Developers using an older cached build or old lock file must get a clear failure or the new version, not a silent mix of old and new three packages.
- The owner can tell identical pictures apart at times (rendering noise, film grain): the control pairs in the blind set show how much a "difference" verdict is worth.
- The assistant must not preview or characterise a pair before the owner has judged it, in chat or in the report; the numbers come after the verdicts.
- Several changes combined can look different from each change alone: the blind set includes the full new-versus-old picture as well as pairs for single changes.
- The viewer is embedded in a later product (vereinsfunk): no browser-only or version-specific shortcut may be added that breaks switching effects off (constitution X).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The viewer MUST run on three 0.187.0 with the matching type package at 0.187.0.
- **FR-002**: All existing automated checks (tests, type check, lint, static generation) MUST pass; no existing test may be removed or weakened to pass.
- **FR-003**: The physical-lighting patch for skin MUST be adapted to the new light formula and its transmission term, and MUST be covered by a test that fails if the
  matched shader text changes again.
- **FR-004**: The post-processing visibility hook for the ambient-occlusion pass MUST work with the new pass internals and keep hiding the same objects as before.
- **FR-005**: The removed soft-shadow setting MUST be replaced deliberately by a documented equivalent; the viewer MUST NOT rely on the silent fallback.
- **FR-006**: The viewer MUST emit no console warning or error caused by a removed or deprecated three feature on the reference scenes.
- **FR-007**: Every visible change the upgrade causes MUST be put to the owner as a blind comparison (User Story 2) before anything is decided about it; the shipped look
  for each change MUST follow the owner's verdict, and the fidelity colour measure to the video MUST NOT be worse than the old version's beyond noise unless the owner chose it.
- **FR-008**: The blind set MUST hide which side is old or new in pictures, file names, order and page text, MUST randomise the side per pair with the key stored apart, MUST include
  identical-versus-identical control pairs, and MUST reveal the key and numbers only after all verdicts are in. Any re-tune that restores the old look MUST be a global adjustment,
  not a fit to individual images (constitution VII), and MUST stay switchable (constitution X).
- **FR-009**: Frame time on the NVIDIA card MUST NOT be worse than +10 % against the old version, measured interleaved with at least five windows per build.
- **FR-010**: The change MUST add no dependency; only the two version numbers and their lock entries change.
- **FR-011**: The feature MUST record before and after images, the fidelity numbers and frame-time numbers in its own folder so the owner can review them.
- **FR-012**: Spark, pmndrs post-processing, N8AO and every other library from feature 029 MUST stay out of this change.
- **FR-013**: The assistant MUST NOT state or hint which side of a pair is better, or describe a measured difference, before the owner has recorded the verdict for it.

### Key Entities

- **Reference shots**: fixed scenes and times (the two used in feature 029: `veo-szene-nah-ki` at 3.2 s and `veo-szene-722` at 8.0 s, film grain and cloth off) rendered by old and new
  build; the basis for every visual comparison.
- **Blind set**: the pairs and short clips, their random order, the control pairs and the stored key; delivered without labels.
- **Verdict**: the owner's answer per pair ("A", "B", "no difference", optional note), recorded in the feature folder; the look decision for each change follows from it.
- **Patched shader text**: the skin-light shader text match adapted by this feature. Its guard test notices when the match stops applying; unchanged shader patches are outside
  this feature's scope.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: All automated checks pass on the upgraded viewer with no fewer tests than before (575 at the start).
- **SC-002**: Browser console shows zero warnings or errors from removed or deprecated three features during a one-minute run of each reference scene.
- **SC-003**: For every visible change, the shipped result matches the owner's blind verdict (new accepted, or old restored); the owner's control-pair answers are recorded next to the verdicts.
- **SC-004**: The fidelity colour difference to the video for shirt, shorts and skin is not worse than the old version's by more than the measure's noise unless the owner
  chooses to accept that worsening.
- **SC-005**: Mean frame time on the NVIDIA card is within +10 % of the old version (expected equal; feature 029 measured -1.5 %).
- **SC-006**: Dependency files differ from the base only in the version numbers and lock entries of three and its type package.
- **SC-007**: The owner has judged the complete blind set before the key was revealed, and no verdict was influenced by a statement from the assistant.

## Assumptions

- The owner judges blind and decides; until the verdicts are in, nothing about the look is decided and nothing is said about which side is better. If the owner records "no difference", the new look ships.
- The blind set is a local page or file set the owner opens on their machine (no upload; scenes show minors, so nothing leaves the machine); how it is built is for the plan.
- The upgrade is done in one step to 0.187.0, the version feature 029 measured, not to a later release.
- Quality settings other than "high" are checked with the existing tests and a spot check, not with a full image comparison.
- The measuring tools exist and are reused: the viewer screenshot tool (images and frame time) and the fidelity colour measure; no new measuring tool is needed.
- Out of scope: the Spark splat stadium (separate follow-up that needs this change first), pmndrs post-processing and N8AO (decided KEEP OWN), any other library from feature 029,
  and any change to the figures, cloth or camera behaviour beyond what the upgrade forces.
