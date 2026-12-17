# Research: Figure and Face Quality

## R1. Making room in `template.ts`

Decision: before any visible step, move the material setup of the template figure (`eyeMaterial`, `browColour`, the hair material passes, the skin material hookup, `typicalColour`) from
`web/app/lib/scene/template.ts` (exactly 500 lines, the project's limit) into `web/app/lib/scene/template-materials.ts`, behaviour unchanged. A render of the start build and of the split build
must be pixel-identical within rendering noise (compared with the control method of feature 030), and `pnpm test` keeps its test count.
Rationale: every probable step (eyes, hair, skin) lands in this setup; growing the file past the limit is not allowed, and splitting during a visible step would hide a regression inside it.
Alternatives considered: put new eye/hair code into new files only and leave `template.ts` at 500 (rejected: it still has to call them, which needs lines; the limit is hard).

## R2. Moving the pair loop and the frame-time run out of feature 030

Decision: `tools/blind_pairs.py` takes a shot list (name, group, scene, time, player, zoom, quality, extra query, distance label) and two build folders and writes renders, a `manifest.json` for
`tools/blind_compare.py build` and a private `numbers.json`; `tools/frame_time_pair.py` alternates two builds, five windows each at least. Feature 030's scripts become thin callers.
Rationale: the loops are not feature specific (the reuse check found only the shot lists are), and every step of this feature runs a round; copying a 123-line script per step would drift.
Alternatives considered: copy `render_pairs.py` into this feature (rejected in the reuse check); extend `viewer_shot.py` (rejected: it is a single-shot tool at 477 lines).

## R3. Viewing distances of the gallery

Decision: four fixed distances, each recorded with the measured pixel height of the player and of the head so every later statement says where it holds:
- **D0 video lens**: the viewer from the real camera position (`fidelity_camera`), the picture next to the video crop. Panorama scene about 61 px per player, close scene 85 to 140 px (feature 009/029 notes).
- **D1 broadcast**: the match viewer's default follow camera.
- **D2 close**: waist up, the viewer zoomed in (`--zoom`), for the squad and player story.
- **D3 face**: the player page at face distance (`--page player`, `--scale 3`), the face filling the frame; used for faces only.
Players: about 8 per scene, chosen to cover both teams, light and dark skin, hair colours, a goalkeeper and a player with long sleeves; standing (the squad page, T-pose neutral) and moving (the compare/match view over a short range).
Rationale: the owner sees the replay at D0/D1 mostly and judges faces at D2/D3; one finding can differ by distance (spec FR-014), so the distance is part of every record.
Alternatives considered: one distance for everything (rejected: at 61 px most face detail is invisible, so a face step would be mis-ranked).

## R4. How the inventory finds and ranks weaknesses

Decision: three inputs, in this order.
1. Look: the gallery contact sheets, read by me against a fixed checklist (skin shading and texture, eyes, hair, brows, face shape, ears, neck seam, head size and silhouette, proportions, hands, feet, shirt fabric and folds,
   edges and anti-aliasing, how the figure reads at D0), each finding written with the picture id where it is seen. These are my observations, offered for the owner to confirm; they carry no claim of quality.
2. Measure what can be measured: pixel height of player and head per distance, size of the face map and the skin maps, vertex and triangle counts of head, hair and garments, texture sizes, number of materials and draw calls per
   figure, which maps exist (normal, roughness, specular, subsurface), the video's own pixel supply at each distance (crop of the real video next to the render).
3. The owner's marks: seen / not seen / seen but different, per weakness and per distance. The ranking is the product of expected gain (how many of the owner's marks and how many distances it touches) and effort; ties go to
   faces.
Rationale: "looks like bad computer graphics" is a perceptual verdict; the only valid ground truth is the owner's eye, and the written list exists to make that verdict actionable.
Alternatives considered: an automatic realism score (rejected: none exists for this; it would optimise a number, spec says the owner's verdict is the measure).

First hypotheses to test in the inventory (not conclusions; read from the code, to be confirmed or dropped): eyes are the MakeHuman eye texture recoloured, opaque, without wet gloss or depth (the planned 022 tasks were never built);
hair is cards with two alpha passes and no strand highlight; skin has wrapped diffuse and transmission but a plain roughness; the face map is a warped AI image whose resolution and seam at the face edge are unknown; the head mesh
density is unknown; the body is a MakeHuman youth preset with generic hands and feet; fabric has a knit normal map and folds.

## R5. How a step is judged (the rule for "ships")

Decision: a blind round per step with 8 to 12 real pairs spread over the distances where the step can show and over at least four players of different skin tones and teams, plus 2 control pairs (old against a second old
render), clips for any step touching shading, hair or cloth. A step ships when, for its real pairs, the owner rates the new side better in more than half of them, rates the old side better in none of a distance group,
and the controls were answered "no difference" (if a control was answered as a difference, that pair's weight is discounted and the round is repeated with more controls). Everything else: drop or rework and a new round.
This is a provisional rule for the first rounds; the owner may change it after seeing how the controls behave (spec Assumptions).
Rationale: it is strict enough that "no difference" does not ship a change and simple enough to read from the verdict file.
Alternatives considered: a fixed percentage such as 70 % (not chosen: with 8 to 10 pairs the share jumps in steps of 10 percent, and the owner's own control answers are a better calibration).

## R6. The final comparison

Decision: after the last step, build the start build (frozen in Phase 0) against the end build on a fresh shot list: stills at D1 and D2 and D3 for faces, and 3 to 5 clips of moving players, each with controls. The owner's verdicts decide
whether the feature met its goal (spec SC-002); the record states the result either way.
Rationale: steps can interact, and motion shows shimmer that a still hides (spec User Story 4).

## R7. Privacy of the material

Decision: every image, contact sheet, crop and clip lives in `data/work/figure-face-031/` (git-ignored); `inventory.md` and `steps.md` carry text, ids like `own-6` and `opponent-1004`, pixel sizes and numbers, no embedded
image; no tool in this feature calls an external service with a face image; the AI image tools stay as they are. Nothing is attached to a pull request.
Rationale: spec FR-012 and the owner's rule; the repository check `git grep` for `data/work` content and for image files under `specs/031-*` is a gate of every commit series.

## R8. What would change the plan

Decision: if the inventory finds that the main weakness is the video resolution at D0 (nothing in the figure can supply more), the plan says so, ranks the figure-side weaknesses that still show at D1 to D3, and lists the
resolution-bound ones as open weaknesses for a closer or second camera (spec edge cases); it does not chase them with AI up-scaling (closed dead end in the avatar decisions).
Rationale: the honest outcome of the feature may be "clearly better at D1 to D3, bounded at D0", and the owner should hear that from the inventory, not at the end.
