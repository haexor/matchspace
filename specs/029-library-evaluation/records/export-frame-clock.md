# Evaluation record: export-frame-clock

## Candidate

- Source: Playwright's fake clock (`page.clock`, in the Playwright version of the Nix devShell) with FFmpeg; and mediabunny
  (https://github.com/Vanilagy/mediabunny, npm `mediabunny`, WebCodecs muxing).
- Pinned versions: mediabunny 1.66.7; FFmpeg n9.1 of the devShell (libx264, libvpx, libvpx-vp9 present; build flags `--enable-gpl`,
  `--enable-version3`); the Chromium of the devShell's Playwright.
- Environment: `data/work/eval/export-frame-clock/` (harness `export_probe.py`, own `node_modules/mediabunny`, results in `results/*.json`,
  frames in `frames/`, clips in `clips/`). Software WebGL (Mesa), no graphics card used.

## Question

Own component: `tools/viewer_shot.py --clip` (`record_clip`: step the compare page frame by frame, screenshot, FFmpeg libx264). Deciding
measure (register, group E): two runs give identical frames, speed not worse, fewer own lines or special cases; plus codec availability.

## Method

`export_probe.py` records the same 13-frame range of scene `veo-szene-nah-ki` (query `player=own-6&from=3.0&to=3.12&speed=0.25&quality=low`,
viewport 480x300, same build) by three routes and hashes everything:

- A: `--clip` as it is (setFrame, wait for the pose, settle, 40 ms, page screenshot, FFmpeg libx264 CRF 20).
- B: frame clock: the same, but the page's clock is Playwright's fake clock, paused, advanced by exact ticks (16 ms steps until the pose is
  there, then 40 ms) from the Python side.
- C: mediabunny: the page's WebGL canvas (created with `preserveDrawingBuffer`) goes to `CanvasSource` (WebCodecs H.264 `avc`, 4 Mbit/s),
  the MP4 is muxed in the browser and handed back; no screenshots.

Each route twice. First with the page's defaults (film grain and cloth simulation on), then with `film.grain=0&cloth=0` added to the query (grain
reseeds on every render and the cloth is time dependent, so these two are expected to break identity for any route). Hashes: SHA-256 of each
screenshot (A, B), of the MP4 file, and of the decoded frames (`ffmpeg -f framemd5`); for the grain-off runs also the pixel differences
between the two runs (screenshots and decoded MP4 frames). Seconds per frame are wall clock on a machine shared with other users and with
some of my own jobs running at the same time, so they only show an order of magnitude.

## Results

Determinism, two runs each:

| Route | grain and cloth on | grain and cloth off |
|---|---|---|
| A (own) | 0 of 13 screenshots identical; MP4 differs | 0 of 13 identical, but the difference is at most 1 level of 255 in 966-1,520 pixels per frame (0.7-1.1 %), inside the 3D canvas under the page's controls; decoded MP4 frames differ by up to 55 levels in about 18,400 of 144,000 pixels per frame (libx264 amplifies the tiny input differences) |
| B (fake clock) | 0 of 13 identical; MP4 differs | 0 of 13 identical: about 9,750 pixels per frame differ, up to 252 levels, in the same place in every frame (the page's `<video>` element showing the original, whose seek the fake clock does not make deterministic); outside that panel 211 pixels differ |
| C (mediabunny) | MP4 differs, decoded frames differ | MP4 differs (24,826 and 24,863 bytes); decoded frames differ by up to 123 levels in about 12,800 of 86,400 pixels per frame |

No route produced identical frames in two runs. Route A's PNG input differs by one level only, which points at software-rendering noise
and video decoding in the page rather than at the timing of the stepping, so the frame clock does not remove the cause.

Speed (seconds per frame, 13 frames, noisy because of machine load): A 11.9 and 12.5 (grain on), 9.9 and 12.8 (off); B 7.0 and 5.6 (on), 6.3
and 3.8 (off); C 4.0 and 3.9 (on), 5.0 and 4.4 (off). An earlier 41-frame run of route A took 14.6 s per frame (`results/A-1-long-41frames.json`).
B and C look faster than A under the same kind of load, but C records only the canvas (480x180 here), not the page, so it is not the same picture.

Codec availability in the Playwright Chromium (WebCodecs `isConfigSupported`): H.264 baseline and high encode and decode supported, also VP8,
VP9, AV1; HEVC not supported; MediaRecorder offers H.264, VP9, VP8. FFmpeg n9.1: libx264, libvpx, libvpx-vp9 present. So both an FFmpeg
H.264 route and a browser WebCodecs H.264 route work here.

## Migration cost

- B: about 20 lines in `record_clip` (install and pause the fake clock, poll from Python instead of waiting in the page) and it keeps FFmpeg; the
  fake clock also freezes the page's own `<video>`, which needs a special case. Dependencies added: 0.
- C: about 40 lines (module serving, `CanvasSource` setup, base64 hand-back) replacing the screenshot loop and the FFmpeg call, but it drops
  the page overlay and `preserveDrawingBuffer` has to be forced on; dependency added: 1 (`mediabunny`, size not recorded).
- Tests: `tests/test_viewer_shot_clip.py` covers the clip helpers; no new test written.

## Decision

KEEP OWN: neither the frame clock nor mediabunny gives identical frames in two runs (own: at most 1 level of difference in about 1 % of the
pixels before encoding; B and C worse), so the threshold "identical frames" is not met; B and C were faster under the same load, which
is not enough to replace working code.

## Licence

- mediabunny: Mozilla Public License 2.0 (`LICENSE`); file-level copyleft, no restriction on using it in our tooling, changes to its own
  files would have to be shared.
- Playwright: Apache-2.0 (devShell package); FFmpeg: the devShell build is GPL v3 (`--enable-gpl --enable-version3`), used as an external
  program only, which is what `viewer_shot.py` does today.
