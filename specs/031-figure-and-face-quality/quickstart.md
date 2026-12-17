# Quickstart: Figure and Face Quality

Prerequisites: the repository checked out in its worktree, `nix develop` for node and pnpm, `.venv` for the Python tools, the main checkout's `web/data` and `web/models` (the worktree links or copies them,
as in feature 030: a private copy of the two reference scenes so baselines do not touch the owner's), the NVIDIA card for stills.

1. Checks (in `nix develop`): `pnpm test`, `pnpm typecheck`, `pnpm lint`, `pnpm generate` in `web/`; `.venv/bin/python -m unittest discover -s tests -t .`. Expected: all green, test count not lower than at the start.
2. Start build: `pnpm generate` in `web/`, copy `web/.output/public` to `data/work/figure-face-031/builds/start`.
3. Gallery (outside `nix develop`):
   `env -u PLAYWRIGHT_BROWSERS_PATH -u PLAYWRIGHT_GL_LIBRARY_PATH .venv/bin/python specs/031-figure-and-face-quality/gallery.py --build data/work/figure-face-031/builds/start --prime --headed`
   Expected: one image per shot in `data/work/figure-face-031/gallery/`, `gallery.json` with measured pixel heights, exit 0.
4. Inventory: read the contact sheets, fill `inventory.md` as in `contracts/records.md`, give it to the owner to mark.
5. A step round: build the step (`new` build), then `tools/blind_pairs.py --old .../start --new .../new ...`, `tools/blind_compare.py build`, `serve` for the owner, `reveal` after all verdicts; record in `steps.md`.
6. Gates for a step: `fidelity_report.py --against baseline`, `tools/frame_time_pair.py`, `viewer_shot.py --penetration`, `tools/check_motion.py`, console check; all pass before the round is built and are read after the verdicts.
7. Privacy check before every commit: `git status` shows nothing under `data/`; `git grep -n "/home/" -- specs/031-figure-and-face-quality tools web/app` finds nothing; no image file is staged.
