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

### User Story 2 - The owner decides the look of skin and fabric (Priority: P1)

The new version changes how direct light falls on skin and fabric. The owner looks at skin and fabric side by side (old, new, video) and decides: accept the
new look, or have the old look restored by a deliberate re-tune. Whatever is chosen, the colour match to the video must not get worse than today.

**Why this priority**: The look was approved by the owner in features 021 and 022; a silent brightness shift in the main figures is a visible change to an
approved result and needs the owner's judgement.

**Independent Test**: Render the same scene, time and player with old and new version, measure the figure colour against the video with the project's fidelity
colour measure, and show the owner the side-by-side images.

**Acceptance Scenarios**:

1. **Given** the same scene and moment in old and new version, **When** the fidelity colour measure runs on shirt, shorts and skin, **Then** the colour
   difference to the video is not worse than the old version's by more than the measure's noise.
2. **Given** the side-by-side images, **When** the owner reviews them, **Then** the owner picks "new look" or "old look" and the shipped result matches the pick.
3. **Given** the owner picks the old look, **When** the lighting is re-tuned, **Then** the mean colour of jersey green on the reference scene lies within the noise of
   the old value and the re-tune is a global colour adjustment, not a per-image fit (constitution VII).

---

### User Story 3 - Soft shadows keep their quality (Priority: P2)

The soft-shadow filter used today is removed by the new version, which silently falls back to a harder filter. The owner sees shadows with the same softness
and no new artefacts such as banding or noisy edges.

**Why this priority**: Shadows are visible in every frame; a quiet fallback would degrade the picture without any test failing.

**Independent Test**: Render a close player shadow on the reference scene with the old and the new version at the same time and compare edge softness and artefacts.

**Acceptance Scenarios**:

1. **Given** a close view with a player shadow on the pitch, **When** old and new version are compared, **Then** edge softness is equivalent and no banding, acne
   or flicker appears over a short clip.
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

- A text match in the lighting patch stops matching in a future three version: the patch must fail loudly (a test that notices) rather than silently do nothing.
- Quality settings below "high" (lower shadow, ambient occlusion, anti-aliasing tiers) must keep working on the new version, not only the high setting used for the
  comparison images.
- The post-processing chain's visibility hook relied on a public field that no longer exists: it must keep hiding what it hid (garment shells, helper objects)
  from the ambient-occlusion pass; hidden objects must not leak darkening into the picture.
- Developers using an older cached build or old lock file must get a clear failure or the new version, not a silent mix of old and new three packages.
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
- **FR-007**: The change in skin and fabric lighting MUST be shown to the owner side by side with the old version and the video, and the shipped look MUST follow
  the owner's pick; the fidelity colour measure MUST NOT be worse than the old version's beyond noise.
- **FR-008**: Any re-tune that restores the old look MUST be a global adjustment, not a fit to individual images (constitution VII), and MUST stay switchable (constitution X).
- **FR-009**: Frame time on the NVIDIA card MUST NOT be worse than +10 % against the old version, measured interleaved with at least five windows per build.
- **FR-010**: The change MUST add no dependency; only the two version numbers and their lock entries change.
- **FR-011**: The feature MUST record before and after images, the fidelity numbers and frame-time numbers in its own folder so the owner can review them.
- **FR-012**: Spark, pmndrs post-processing, N8AO and every other library from feature 029 MUST stay out of this change.

### Key Entities

- **Reference shots**: fixed scenes and times (the two used in feature 029: `veo-szene-nah-ki` at 3.2 s and `veo-szene-722` at 8.0 s, film grain and cloth off) rendered by old and new
  build; the basis for every visual comparison.
- **Look decision**: the owner's pick between "new look" and "old look", with the numbers shown, recorded in the feature folder.
- **Patched shader text**: the places where the viewer rewrites three's built-in shader code by text match (eleven files; one needs adapting). Each must be guarded by a
  test that notices when the match stops applying.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: All automated checks pass on the upgraded viewer with no fewer tests than before (575 at the start).
- **SC-002**: Browser console shows zero warnings or errors from removed or deprecated three features during a one-minute run of each reference scene.
- **SC-003**: On the reference shots, no more than 0.1 % of pixels differ from the old version by more than 24 levels (of 255) after the owner's look decision is applied,
  or the remaining differences are the ones the owner chose.
- **SC-004**: The fidelity colour difference to the video for shirt, shorts and skin is not worse than the old version's by more than the measure's noise.
- **SC-005**: Mean frame time on the NVIDIA card is within +10 % of the old version (expected equal; feature 029 measured -1.5 %).
- **SC-006**: Dependency files differ from the base only in the version numbers and lock entries of three and its type package.
- **SC-007**: The owner has seen the side-by-side skin and fabric images and made the look decision before the change is merged.

## Assumptions

- The owner reviews the side-by-side images and decides the look; until then the default is to keep the approved old look unless the numbers show the new one is closer to the video.
- The upgrade is done in one step to 0.187.0, the version feature 029 measured, not to a later release.
- Quality settings other than "high" are checked with the existing tests and a spot check, not with a full image comparison.
- The measuring tools exist and are reused: the viewer screenshot tool (images and frame time) and the fidelity colour measure; no new measuring tool is needed.
- Out of scope: the Spark splat stadium (separate follow-up that needs this change first), pmndrs post-processing and N8AO (decided KEEP OWN), any other library from feature 029,
  and any change to the figures, cloth or camera behaviour beyond what the upgrade forces.
