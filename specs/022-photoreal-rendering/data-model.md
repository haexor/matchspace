# Data Model: Photorealistic Rendering

Only one stored block is new: `meta.cameraLook`. The other entities are derived at runtime or kept locally.

## CameraLook (`meta.json` → `cameraLook`, written by `tools/camera_look.py`)

| Field | Type | Range / rule | Meaning |
|---|---|---|---|
| `softness` | number | 0 … 2 (px at 1080 lines) | radius of the lens-softness blur that brings the render's sharpness to the video's |
| `noise` | number | 0 … 0.1 | standard deviation of the luminance grain, display units 0..1 |
| `bloom` | `{ threshold, strength, radius }` | threshold 0.8 … 1.5 (linear), strength 0 … 1, radius 0 … 1 | glow around bright kit and sky |
| `vignette` | number | 0 … 0.5 | corner darkening, share of brightness lost in the corner |
| `shutter` | number | 0 … 1 / fps (s) | exposure time per frame for motion blur; from the blur length of moving limbs and the ball |
| `focus` | `{ apertureMm, maxBlurPx }` | ≥ 0 | depth of field at the view target (high and offline only) |
| `measured` | `{ frames, sharpness: { video, render }, noise: { video, render }, blurPx: { video, render } }` | numbers | the evidence behind the values, for `checks.md` and SC-004 |
| `source` | string | `video` \| `default` | `default` when the video had too few usable spots; values are then the constants of `camera-look.ts` |

Validation: values outside their range are clamped when read. A missing block means the defaults. The viewer never fails on it.

Lifecycle: the tool writes the block once per scene, or again after a viewer change that alters the render's own sharpness or noise.
Like every other meta write, the scene's previous meta is backed up first.

## Sky light (runtime, `sky-light.ts`)

Derived from `meta.light` (source, sun azimuth and elevation, ambient share, softness) and `meta.pitch.backdrop.sky` when present. It is
not stored. Fields of the derived value: `model` (`overcast` | `clear`), `zenith` and `horizon` colours (linear), `sunDir`, `sunGlow`,
`groundAlbedo` (from the turf colour), `scale` (keeps the pitch irradiance of today's lights). Rebuilt when the scene or quality level
changes.

## Skin thickness (runtime, `skin-light.ts`)

Per template figure: a vertex attribute `thickness` 0..1:
- 1 on fingers, ear rims, nose alae and tip;
- 0 on the torso and limbs.

It is computed once at load from skin weights and head-local position. The figure's measured skin tone (`skinVideo`, image-AI skin)
stays its albedo.

## Look settings (viewer, local storage)

Per viewer: the camera look's parts `softness`, `dof`, `motionBlur`, `grain`, `bloom`, `vignette`. Each is `on`, `off` or `auto`, where
`auto` follows the quality level and the page default (FR-008). The address can override them (contracts/viewer.md). They are never
sent anywhere.

## Judgement material (local, `data/work/look/<scene>/`, git-ignored)

- `moments.json`: the owner's 10 moments (frames) and the four close-up players.
- `before/` and `after-<story>/`: PNG sheets with render and video side by side, close-ups.
- `numbers-<story>.json`: frame times per level, skin colour difference (SC-003), sharpness, noise and blur ratios (SC-004), shadow
  edge width against penumbra (SC-005).

Only these numbers are copied into `specs/022-photoreal-rendering/checks.md`.
