# Checks: Natural body, the remaining gaps

**Records**: the numbers of each story before and after, and the owner clips. Clips and stills stay local under
`data/work/natural-body-gaps/`, since they show minors; only numbers are written here.

## Setup

- **Scenes**: they live in the main checkout's `web/data/`, as in 027. Tools take the scene folder as an argument, and `viewer_shot.py
  --web` points at the main checkout's `web/`. The worktree's `.venv` links to the main checkout's.
- **Code graph**: `graphify-out/graph.json` was built on 2026-12-08 at 14:02 when the worktree was created. It is current for the
  reuse check.

## Starting point: merged 027 (2026-12-08)

From `specs/027-natural-body/checks.md`, after the rebuild of all real scenes (#97):

| Scene | Beyond a range | Largest excess | Crouch | SC-003 measures at 90 % | Arms against legs |
|---|---|---|---|---|---|
| nah-ki | 0.48 % | 10° | 7.9 % | 2 of 18 | 75 % |
| nah2-ki | 1.04 % | 35° | 12.4 % | 4 of 23 | 86 % |
| wurf-ki | 0.30 % | 65° | 6.5 % | 2 of 18 | 76 % |
| 705 | 0.21 % | 32° | 5.3 % | 6 of 24 | 89 % |
| 722 | 0.45 % | 34° | 5.1 % | 8 of 24 | 88 % |
| 4928-luft | 0.69 % | 46° | 7.6 % | 4 of 24 | 85 % |

Viewer figure check: joint range 0.1–1.0 % and arm in trunk 0.7–5.0 % of figure frames.

Body turned against travel: in the demo scene, running players face against it in 6 of 1113 player-frames (0.5 %), all own-6 around
3.3 s.

## User Story 1: feet and knees
