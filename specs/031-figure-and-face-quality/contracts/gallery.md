# Contract: the gallery and the pair renderer

## `specs/031-figure-and-face-quality/gallery.py`

```
.venv/bin/python specs/031-figure-and-face-quality/gallery.py --build <build folder> [--only D0|D1|D2|D2n|D3|D3q] [--scene SCENE] [--gpu intel|nvidia]
```
Run outside `nix develop` (feature 030 note). `--gpu intel` (default) uses the integrated GPU, about 20 s per shot; `nvidia` uses PRIME offload and needs the card free. Distances: D0 wide (follow camera zoom 0), D1 broadcast (zoom 6), D2 close (zoom 12), D2n close neutral pose, D3 face front, D3q face three-quarter (player page). Reads its shot list (built by `build_shots`), renders every shot with `tools/viewer_shot.py` through `tools/blind_pairs.render_shot`, writes images
to `data/work/figure-face-031/gallery/<id>.png` and `gallery.json` (shot id, file, console state, and player/head pixel-height fields explicitly marked pending until measured). A partial rerun preserves entries not attempted in that run and removes failed attempts. It refuses to merge a different build into an existing gallery. Exit 0 when all shots rendered with content; exit 1 when one is blank or the console
shows a problem (the shot is listed); exit 2 for a malformed shot list. Never writes inside the repository tree other than `gallery.json`'s sibling folder under `data/work/`.

## `tools/blind_pairs.py`

```
.venv/bin/python tools/blind_pairs.py --old <build> --new <build> --shots <shots.json> --out data/work/<round> [--only image|clip] [--gpu intel|nvidia] [--base QUERY]
```
Renders each shot with both builds (a shot with `"control": true` also gets a second render of the old build as a control pair; a shot with `"page": "player"|"squad"` shoots that page with its camera in `"query"`; a page that fails once is tried once more), writes `renders/`, `manifest.json` (input of `tools/blind_compare.py build`) and `numbers.json` (changed-pixel share, mean
difference; opened only by `reveal`). Same exit codes as `blind_compare.py` build (0 ok, 1 refusal, 2 malformed input). Feature 030's `render_pairs.py` calls it and must produce the same files as before.

## `tools/frame_time_pair.py`

```
.venv/bin/python tools/frame_time_pair.py --old <build> --new <build> --scene SCENE [--windows 5] [--rounds 3] --out data/work/<round>/numbers-frame.json
```
Alternates the builds (old, new, old, new, ...), each run `--prime --headed --no-vsync` with `--windows` 5 s windows, writes a JSON with every run (`build`, `ms`, `exit`, `gpu`) and prints only
whether the runs are valid (never the means before the verdicts, spec FR-006 applies to what the owner judges; frame time is read at the gate after the verdict).
