# Evaluation records

One file per candidate: `records/<id>.md`, in the format of `../data-model.md` (sections `## Candidate`, `## Question`, `## Method`,
`## Results`, `## Migration cost`, `## Decision`, `## Licence`). The first non-empty line under `## Decision` starts with one of
`ADOPT`, `COMPLEMENT`, `KEEP OWN`, `NOT RUNNABLE`, `BLOCKED`, followed by the reason.

A candidate's environment lives under `data/work/eval/<id>/` (git-ignored, never the project `.venv`); its pinned version and
checkpoint hashes go into the record's `## Candidate` section.

## Baseline inputs (all relative to the repository root; `data/` is linked into worktrees)

| Input | Path |
|---|---|
| Metrica sample, match 1 | `data/raw/metrica/game1_Home.csv`, `data/raw/metrica/game1_Away.csv` |
| Detections, scene 705 and 722 | `data/work/veo-2026-11-01/scene_705.det.json`, `data/work/veo-2026-11-01/scene_722.det.json` |
| Camera calibration (own) | `data/work/veo-2026-11-01/camera-eigen.json` (own), `data/work/veo-2026-11-01/camera.json` |
| Veo data for second opinion only | `data/raw/veo/2026-11-01/` |
| Earlier detector and tracker numbers | `README.md`, section "Detector comparison" (2026-11-28, scenes 705 and 722, noise one to two points) |

Spending limit for rented cards or paid services (group C): none approved. Nothing is spent until the owner sets one here.

When no spending limit is approved, keep a blocker record for every group C candidate. Each record names the blocker and the specific
condition that would unblock it; do not treat the territory restriction on `hunyuan-video` as a reason to omit its measurement.
