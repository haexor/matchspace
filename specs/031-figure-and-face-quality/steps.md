# Steps of feature 031

## S01 Softer edge of the face image (weakness W01) - dropped

- Answers: W01 (hard edge of the face patch). Switch: `FACE_EDGE_BLUR` in `web/app/lib/scene/template-materials.ts`, value 0 is the previous look.
- What it did: the alpha of the face image is averaged over a 5 x 5 grid of neighbouring taps and only lowered by it, so the hard rise at the forehead side of the face image becomes a ramp. A first try that faded the alpha at the border of the face rectangle changed almost nothing (the hard edge is inside the rectangle) and was replaced before the round.
- Gates before the round: web tests 591 pass, typecheck and lint clean. Fidelity colour and frame time were not run, because the round came first and the step was dropped.
- Blind round: 15 pairs (11 real pairs over D3 x 5 players, D3q x 3, D2 x 3 on players with a face image; 2 controls with one more old render each; build `s01-face-edge`).
- Owner's verdicts: "no difference" in all 13 real pairs; both controls "no difference".
- Numbers, read after the verdicts: changed-pixel share above 24 levels 0.002 % to 0.17 % per real pair, the controls 0.003 % to 0.014 %: the change is in the picture but too small to see.
- Decision: dropped (rule of research R5: new better in more than half of the pairs; here in none). Code reverted, record kept.
- What it taught (owner's notes on the pairs): the owner looks at the whole face, not at the edge. Seen and named: eyes look creepy (W03), the neck looks like a bull's neck (new W11), the eyebrows are not recognisable and the whole forehead is dark, like one brow (new W12, together with W06), a slight green cast in the face (W05), and in the moving D2 shots a posture "like a T-rex" (arms held bent in front of the chest; a pose matter, out of this feature's scope, written down in "Left open").

## S02 Wet eyes (weakness W03) - shipped, reworked in S02b

- Answers: W03 (eyes look creepy, flat, dark). Switch: only with the physical shading (`fx`, quality standard and high); low quality keeps the old eyes. Files: `web/app/lib/scene/template-materials.ts` (`eyeMaterial`, `prepareMaterials`), tests in `template-materials.test.ts`.
- What it does: the eye material becomes a physical material with a clear coat; the white of the eye is a warm off-white lit from itself (it lay grey-blue in the shade of the brow), the border of the iris is darkened (limbal ring), and a small catchlight sits upper left in view space.
- Gates before the round: web tests 591 pass, typecheck and lint clean. Fidelity colour and frame time not yet run (see Left open).
- Blind round: 18 pairs (16 real: face front x 7, face at 35 degrees x 3, scene 722 faces x 3, D2 and whole body x 3 (the two control shots count as real pairs too); plus 2 control pairs), build `s02-eyes`. No clips: the eyes show only close up, and the clip page shows the whole scene.
- Owner's verdicts: new better in 13 of 16 real pairs, "no difference" in 3 (the distant ones: "aus der Entfernung ist kein Unterschied zu erkennen"), old better in none; both controls "no difference". Rule R5 met: ships.
- Owner's remark on the pairs: better, but still much too dark, "only black eyes", pupil and iris cannot be told apart.
- Numbers, read after the verdicts: changed-pixel share per real pair 0.003 % to 0.17 % (the eyes are a few hundred pixels of the picture).
- Decision: ships as the base; reworked as S02b because of the remark.

## S02b Iris and pupil apart (weakness W03) - below the rule, kept

- What changed against S02: the texture's iris (dark red-brown) and pupil (black) are both lifted 5.5 times in the brown tone, the pupil darker still, and the iris is lit from itself by half of its colour like the white.
- Round: 13 pairs, old = S02, new = S02b, close-ups only, 2 controls.
- Owner's verdicts: new better in 6 of 13 real pairs, "no difference" in 7, old better in none; both controls "no difference". Remark: "a little better, but not clearly; one has to look very closely". Notes on the pairs: one player looks as if squinting and has very short eyebrows; eyebrows partly too dark (belongs to W06/W12).
- Decision: the rule (more than half) is not met, but no pair went the other way and the owner asked for darker-eyed players to be lifted; kept as part of S02, to be said openly to the owner. The eyes are done for now; the squint (a gaze direction of the eye mesh) is added to the list as W13.

## S03 Pale skin of the face image shifted to the measured tone (weakness W05) - dropped

- Answers: W05 (patchy tone on dark skin). Switch: `FACE_SKIN_NEAR` and `FACE_SKIN_FAR` in `web/app/lib/scene/face.ts` (0.06 and 0.2 are the old values). The tone shift of the face image reached only pixels close to the face's skin chromaticity; pale patches on cheeks, forehead and nose bridge lie farther away and were darkened only in part, which left light blotches on dark skin. The range was widened to 0.10 and 0.28 (whites of the eyes, at about 0.33, stay out).
- Gates before the round: web tests pass, typecheck and lint clean; fidelity colour and frame time not run (the step was dropped).
- Blind round: 17 pairs (15 real: seven players with a measured skin tone, front face x 7, 35 degrees x 3, follow view x 3 plus the two control shots; 2 controls), build `s03-skin-tone`.
- Owner's verdicts: new better in 1 of 15 real pairs, "no difference" in 14, old better in none; controls "no difference". Notes: two pairs showed a player from behind ("one sees no eyes from behind, what is this picture for?").
- Decision: dropped by the rule of R5; code reverted. What it taught: the blotches show in the probe at full size but do not carry the owner's judgement; and the follow-view pairs must show the face (a front or three-quarter view), never the back: the shot list for follow views now picks players facing the camera.

## S04 Brows and forehead of face-image players (weaknesses W12, W06) - shipped after two reworks

- Answers: W12 (the forehead reads as one dark brow) and, for face-image players, W06 (brows). Owner's decision (way A, 2026-12-18): the template brows are drawn over the AI face, and the AI image is changed at one place only, over the eyes. Files: `web/app/lib/scene/template-materials.ts` (`withFace`, `eyebrowMaterial`, constants `FACE_BROW_*`, `FACE_FADE_*`, `BROW_SOFT_*`), `template.ts` (the `Eyebrows` mesh is no longer dropped when a face image exists), a test in `template-materials.test.ts`. Switch: `FACE_BROW_LIFT = 0` leaves the image as it was; the soft brows are used only for face-image players.
- Cause found: the image carries its own brows as one wide dark smear over the whole forehead side, and its top edge steps from alpha 0 to 1 within a few pixels with a dark fringe, which gave the seam.
- What it does: over the brow zone the image is lifted to at least 0.9 of its skin colour (tapering out over the eyes), its alpha rises over a wider range at the forehead edge, and the template brows are drawn lighter (15 % towards the skin) and more translucent (alpha factor 1.8 instead of 2.2).
- Gates before the rounds: web tests 592 pass, typecheck and lint clean. Fidelity colour and frame time not run (NVIDIA busy).
- Round 1 (old = S02b, 16 real pairs of 18, build `s04c`): new better in 11, no difference in 5, old better in none, controls "no difference": met R5. Notes: the forehead still carries a dark line/edge; the brows are too smooth, marked, artificial; one face "like a zombie" in skin tone (W05).
- Round 2 (old = round 1 version, build `s04e`, forehead alpha fade and softer brows): new better in 12 of 16, no difference in 4, old better in none, controls fine. Notes: transition from forehead to the rest of the face too hard; one pair "brows far too short" (W06, shape of the template brows).
- Round 3 (old = round 2 version, build `s04f`, lift tapering out over the eyes): new better in 11 of 16, no difference in 5, old better in none, controls fine; no remarks.
- Decision: ships. Open from it: brow shape (too short on some players) and the greenish shade around the eyes, W05.
