# Look decision: three r187

Blind comparison of 17 pairs (15 old-against-new pairs, 2 control pairs of two renderings of the same old build), judged by the owner on 2026-12-13
with no labels. Shots: two Veo scenes, standard quality (the viewer's default) plus high quality for two close-ups, 1200x800, grain and cloth off,
two 1 s clips. Images and clips are not committed (they show minors).

## Verdicts

| Change | Pairs | New better | Old better | No difference |
|---|---|---|---|---|
| full picture | 2 | 0 | 0 | 2 |
| edges | 3 (two stills, one clip) | 0 | 0 | 3 |
| lighting (skin, fabric) | 4 | 1 (close-up at 1.2 s of scene nah-ki, standard) | 0 | 3 |
| shadow | 3 (two stills, one clip) | 0 | 0 | 3 |
| occlusion (distance shot) | 2 | 0 | 1 (scene nah-ki at 8.0 s) | 1 |
| quality low | 1 | 0 | 0 | 1 |
| **Total** | **15** | **1** | **1** | **13** |

Controls (two renderings of the same old build): one reported as no difference, one reported as a difference (the edges control).

## Numbers (read after the verdicts)

- Changed pixels (largest channel difference above 24 levels) between old and new: 0 to 0.62 % of the picture, mean absolute difference 0.06 to 0.89 of 255.
  Between two renderings of the same old build: up to 0.17 % of pixels and 0.13 of 255, so the renderer is not bit-exact between runs and
  several old-against-new differences are of that size.
- The pair judged "old better" has 0.26 % changed pixels, the one judged "new better" 0.62 % (the largest of all pairs).
- Fidelity colour difference to the video (scene nah-ki / scene 722, ΔE, lower is closer): all players 17.73 to 17.92 / 16.54 to 16.80, skin 20.78 to 21.30 /
  26.36 to 26.91, shirt 12.10 to 12.20 / 10.17 to 10.17; pitch ΔE 2.78 to 2.80 / 1.33 to 1.32. Differences of 0.1 to 0.5 ΔE, below the noise floor of the
  measure (about 2 for all players).
- Frame time on the NVIDIA card, interleaved runs (3 old, 4 new): 16.83 ms old, 16.73 ms new (-0.6 %), threshold +10 %.
- Console: no warning and no error in 60 s on each of two scenes (old build the same). Tests: 581 pass; typecheck, lint, static generation pass.

## Reading

13 of 15 pairs: no difference seen, so the new look ships for these changes. One pair each way, and one of the two controls was reported as a difference
between identical content, so single verdicts are within the owner's own noise. The one preference for the old look is on the occlusion change
(ambient occlusion in a distance shot).

## Round 2: occlusion re-judged (2026-12-13)

8 more distance shots (both scenes, different times and players, standard quality) and 2 controls, judged blind the same way.

| | New better | Old better | No difference |
|---|---|---|---|
| 8 pairs | 1 | 1 | 6 |
| 2 controls | | | 2 (both as no difference) |

No systematic preference. Looking at the pair judged "old better" afterwards (2.0 % of pixels changed, the largest of all pairs): the difference is a wider glow around
the white pitch lines (near touch line, centre line), not ambient occlusion. Cause found in the three.js source: `UnrealBloomPass` doubled its blur kernel sizes
(`[3, 5, 7, 9, 11]` in 0.170.0, `[6, 10, 14, 18, 22]` in 0.187.0), so bloom spreads wider. The pair judged "old better" in round 1 (0.26 %) is a distance shot with the same
lines. The decision on whether to restore the narrower glow is open (see the pull request description).
