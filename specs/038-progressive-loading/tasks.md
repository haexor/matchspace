# Tasks

- [x] T001 Read byte ranges, with a whole-file answer handled once (`read-file.ts`, `splat/stream.ts`) and tests
- [x] T002 Figures from parts: levels that may be missing, movement in blocks (`splat/files.ts`) and tests
- [x] T003 Draw the finest present level, ask for the wanted one (`figure.ts`, `crowd.ts`, `sort-worker.ts`)
- [x] T004 The clock waits for movement; note in the page (`photoreal-scene.ts`, `photoreal.vue`, `i18n/locales`)
- [x] T005 Measure transfer before the first picture and compare pictures with `main` on all three scenes

## Measured (2026-12-27, software WebGL, 1600x900)

| | main | this branch |
| --- | --- | --- |
| Transferred before the first picture, recording camera | 307 to 311 MB | 28 to 32 MB |
| The same, follow camera (finer levels already on the way) | 307 to 311 MB | 46 to 52 MB |

With the line limited to 50 Mbit/s, veo-4928 in the follow camera was ready after 5.8 s with 28.7 MB and played through without waiting
for movement. Pictures of the three scenes, once everything had arrived, showed no visible difference from main (PSNR 37 to 41 dB; the
grain of the ground is random).
