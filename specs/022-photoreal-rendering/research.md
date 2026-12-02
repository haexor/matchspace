# Research: Photorealistic Rendering of the Reconstructed Scenes

Decisions for [plan.md](plan.md). Viewer: Nuxt 4, three.js 0.170.0 (`web/package.json`), WebGL 2. Reference device: the owner's laptop,
Intel UHD 770 plus NVIDIA RTX A2000 8 GB Laptop GPU (this machine, chassis "laptop").

## R1 Frame-time baseline on the laptop

- **Decision**: Measure before any change, at the three levels, with `tools/viewer_shot.py --frame-time`. Run it outside the devShell,
  so Chromium uses the machine's GPU instead of Mesa's software renderer. Use a window of the display's native size with device pixel
  ratio 1 (`--width/--height` = native resolution), three runs per level, the median kept. Cross-check once in the owner's own browser,
  full screen. For that, add a frame-time readout in the scene info panel: `meter=1` in the address, i18n label, read from the existing
  `<html data-frame-ms>`.
- **Browser for the GPU run**: Outside the devShell, the Playwright client in `.venv` has no browser of its own: a run on 2026-12-02
  failed with "Executable doesn't exist at …/ms-playwright/chromium_headless_shell-…". Inside the devShell it renders in software. So
  step 0 first provides a browser that uses the GPU: `.venv/bin/python -m playwright install chromium` for the client's version, run
  headed (`--headed`) so the compositor and the GPU are the ones the owner's browser uses. Check `data-gpu` for the NVIDIA renderer
  string before taking any number.
- **Rationale**: The headless measurement is repeatable and scriptable for every story (FR-010, SC-006). The readout proves that it
  matches what the owner sees in full screen (clarification: full screen, native resolution). The frame meter (5 s windows) exists already.
- **Alternatives**: Only the owner reading numbers by hand: not repeatable after every story. The devShell's software WebGL: measures
  the CPU, not the GPU (8–20× slower, says nothing about SC-006).
- **Hybrid graphics**: The browser may run on the Intel GPU. The baseline records which GPU served the page (`WEBGL_debug_renderer_info`
  in the readout and the tool output). SC-006 applies to the NVIDIA GPU; Intel measurements do not count toward that target.

## R2 Sky light (US1)

- **Decision**: A procedural sky scene with a CIE sky luminance model is turned into the scene's environment light (pre-filtered for
  diffuse and glossy reflection) once per scene and quality level:
  - overcast: brightness (1 + 2 sin θ)/3, from horizon to zenith;
  - sun: a clear-sky gradient plus a soft sun glow around the measured direction;
  - colour from the video backdrop's sky when the scene has one, the default sky otherwise;
  - lower hemisphere: turf colour × turf albedo, as ground bounce.

  The hemisphere light goes away in the match view. The directional sun stays for shadows and the key light. Intensities are scaled so
  the irradiance on the pitch stays what it is today, the same invariant as `measuredIntensities`, so the pitch's colour difference to
  the video does not move (FR-012).
- **Rationale**: Image-based light gives direction (lighter from above, darker beneath) and reflections from one source. It works on
  the materials that are already physical, and it costs one cube texture, nearly nothing per frame. It needs no asset: no photographs
  of real places (FR-013).
- **Alternatives**: Hemisphere light tuned per scene: no reflections and only two directions. Ready-made sky images: purchased or of
  real places (FR-013). Light probes per position: no gain on an open pitch.
- **Studio pages**: The player and squad pages keep their lights (clarification B). The skin, hair and eye shading (R3–R5) also works
  without an environment: their terms use the existing lights.

## R3 Skin: light entering the skin (US2)

- **Decision**: Shader extension of the existing physical skin material (`fabric.ts` SKIN, through `onBeforeCompile` like `face.ts`),
  with two terms:
  1. **Wrapped diffuse** with a reddish wider wrap for the red channel. This is a pre-integrated skin approximation: N·L shifted by a
     per-channel wrap of about R 0.35, G 0.15, B 0.10, normalised so the total diffuse energy under uniform light is unchanged. That
     keeps the albedo (`skinVideo`) and the skin's order intact (FR-004, SC-003).
  2. **Transmission** for thin parts lit from behind: the view-dependent back-light term (L·−V)^p × thickness weight × a warm
     scattering colour.

  The thickness weight is computed once per template at load time from skin weights and head-local position:
  - vertices bound mostly to finger bones;
  - ear vertices: head-local lateral distance beyond the cheek;
  - nose tip and alae.

  It is a vertex attribute and needs no rebuild of the templates.
- **Rationale**: It works at 12–20 px faces and in close-ups alike, costs a few shader instructions, and needs no extra pass. The face
  recolouring in `face.ts` runs on the map colour before lighting, so it stays intact.
- **Alternatives**: Screen-space subsurface blur (separable diffusion profile): an extra full-screen pass and a skin mask. It costs
  more than the gain at broadcast distance; it remains an option for the high level if close-ups need it after the owner's judgement.
  Three.js `transmission`: meant for glass and refraction, wrong look, and expensive (it renders the scene again).
  Thickness maps baked in Blender: a rebuild of every template outside the devShell for the same information.

## R4 Hair (US3)

- **Decision**: The hair cards' material becomes physical with three.js `anisotropy` (GGX, since r153). Its direction runs along the
  strand: the card's UV v axis, checked on the MPFB hair assets. A second, tinted and shifted highlight is added in the shader
  (Marschner-like TRT lobe, cheap form). The base colour is darkened from root to tip by the card's v coordinate, and the
  self-shadowing is approximated by the density of the alpha.
- **Rationale**: The built-in anisotropy gives the highlight moving along the head as on real hair (US3 scenario 1). The second lobe and
  the dark roots remove the matte-helmet look. Alpha-to-coverage cards stay, so no sorting and no flicker (US3 scenario 3).
- **Alternatives**: Kajiya-Kay written by hand: the same look, more own code. Strand geometry: a new hair model (out of scope) and far
  too costly. Deep shadow maps: an extra pass per light for a small gain.
- **Check in the plan**: Card UV orientation per hair asset (root at v = 0 or v = 1). A wrong direction shows as a highlight along the
  wrong axis, and a test pins it.

## R5 Eyes (US3)

- **Decision**: The eye material gets a clear coat (`clearcoat` 1, `clearcoatRoughness` about 0.05). It reflects the environment (R2) or
  the studio lights as a small wet highlight. A darker limbal ring and a small parallax offset of the iris by the view angle give depth,
  in the existing `eyeMaterial` shader extension.
- **Rationale**: The highlight follows light and view by itself (US3 scenario 2) and costs nothing measurable.
- **Alternatives**: A separate cornea mesh: not in the templates, and it needs a rebuild. Refraction through the cornea: expensive, and
  invisible below close-up scale.

## R6 Camera look (US4)

- **Decision**: The camera look consists of post-processing passes in `postfx.ts`. Order:
  1. render
  2. ambient occlusion
  3. depth of field (BokehPass, focus at the view target; in linear light)
  4. bloom (UnrealBloomPass with a high threshold: only bright kit and sky glow; in linear light)
  5. tone mapping (output)
  6. grade
  7. edge smoothing
  8. lens softness (small separable blur, strength from the video's sharpness)
  9. grain (luminance noise, seeded per frame, strength from the video's noise)
  10. vignette

  Grain and softness come after edge smoothing, which would otherwise wipe them out. Motion blur is the mean of K sub-frames over the
  camera's shutter time, with the poses sampled at the sub-frame times:
  - high: K = 4;
  - offline clips: K = 8;
  - standard: off.

  Every strength comes from `meta.cameraLook`. A new tool `tools/camera_look.py` measures the video at the report moments:
  - sharpness: gradient energy on pitch lines and turf edges;
  - noise: standard deviation of flat turf after removing its texture;
  - blur length: along fast-moving limbs and the ball (known speeds);
  - corner falloff.

  The tool sets the strengths so the render matches (SC-004).
- **Rationale**: Each part is a separate pass with its own switch (FR-007) and is off by default outside the broadcast view (FR-008).
  The sub-frame blur is exact for skinned figures, which have no velocity buffer in three.js. It is affordable on high and in offline
  clips, which matter for vereinsfunk posts.
- **Alternatives**: A velocity-buffer motion blur: needs previous-frame skinning matrices for every figure. Much code for a real-time
  standard level that does not need it. Film-grain textures: an asset, and they repeat; procedural noise is enough.
- **Fidelity and ids**: `fidelity=1` forces the camera look off (FR-008). The page stays a pure function of the frame, since the grain
  seed is per frame and is not used there anyway.

## R7 Soft shadows (US5)

- **Decision**: PCSS (percentage-closer soft shadows) replaces the PCF lookup through a shadow-chunk override. The light size comes from
  the measured penumbra (`meta.light.softness.penumbraM`); without a measured sun the default gives the overcast look. Samples: 16 on
  high, 8 on standard. Low keeps today's PCF. Contact shadows (`contact-shadows.js`) stay; under overcast they carry the feet (US5
  scenario 2).
- **Rationale**: Edge width grows with the distance between caster and ground, as with a real sun (SC-005). Only the shadow lookup
  changes.
- **Alternatives**: VSM: light bleeding between legs. A fixed PCF radius: it cannot follow the measured penumbra.

## R8 Quality levels and weak devices

| Effect | low | standard | high | offline clip |
|---|---|---|---|---|
| Sky light (R2) | off (today's lights) | on | on | on |
| Skin (R3), hair (R4), eyes (R5) | off | on | on | on |
| PCSS (R7) | off (PCF) | 8 samples | 16 samples | 16 samples |
| Bloom, softness, grain, vignette (R6) | off | on | on | on |
| Depth of field (R6) | off | off | on | on |
| Motion blur (R6) | off | off | K = 4 | K = 8 |

Low stays as today (FR-010). Weak devices are served by the existing slow-frame hint. Choosing a level automatically by device is
left to the vereinsfunk integration.

## R9 Owner judgement material

- **Decision**: A tool `tools/look_compare.py` builds the comparison sheets for SC-001:
  - the render at the owner's 10 moments in the broadcast view, next to the video frame;
  - close-ups of the four own players in the match view;
  - each "before" (main at the start) and "after".

  It writes PNG sheets and a JSON of numbers under `data/work/look/<scene>/` (git-ignored). For the "before" pictures it uses a stored
  build of main. It reuses `viewer_shot.py`, `fidelity_video.read_region` and the camera's views.
- **Rationale**: The same sheets after every story make the owner's judgement comparable. The numbers (SC-003 to SC-005) go into
  `checks.md`, the pictures stay local (FR-014).
- **Graphify**: Before naming `camera_look.py`, `look_compare.py` and the new scene modules, the graph is consulted for existing
  candidates (constitution).

## R10 Measurement guard

- **Decision**: After each story, the fidelity report runs against the 019 baseline (`--against baseline`): no measure worse beyond
  its tolerance (FR-012, SC-002). The camera look is off there. The sky light changes shading, so it is the story most likely to move
  colour measures, and it gets the report before the owner sees it.
