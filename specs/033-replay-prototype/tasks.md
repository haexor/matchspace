# Tasks — Five-second replay prototype

## Phase 1 — Setup
- [X] T001 Confirm assets, ignored output and dependencies per specs/033-replay-prototype/quickstart.md.

## Phase 2 — Foundations
- [X] T002 Extract shared surface deformation in tools/avatar_mesh.py with a parity check in tests/test_replay_skin.py.

## Phase 3 — US1 Judge one real play (P1, MVP)
Check the original at the start, contacts and end.
- [X] T003 [US1] Validate inputs and hash them in tools/replay_export.py with tests/test_replay_export.py. “The interval is half open. It must fit the source and pose data and avoid filled ball samples.”
- [X] T004 [US1] Export synchronized dual-lens footage and event evidence in tools/replay_export.py.

## Phase 4 — US2 See the movement change (P1)
Compare support drift, flight and joint limits at fixed indices.
- [X] T005 [US2] Exercise grounded and running cases in tests/test_replay_motion.py.
- [X] T006 [US2] Implement bounded corrections in tools/replay_motion.py. “Only the subject may change. The same original heel or toe and support frame pairs drive both measurements.”
- [X] T007 [US2] Validate paired motion, clearances and contacts in tools/replay_export.py.

## Phase 5 — US3 Judge the picture (P1)
Inspect three angles and a full HD still for complete figures and plausible contact.
- [X] T008 [US3] Bake visible template surfaces with tools/replay_export.py. “Validate finite arrays, index bounds and scale.”
- [X] T009 [US3] Build lights, materials, pitch, figures and cameras in tools/replay_render.py and inspect pilot frames.
- [ ] T010 [US3] Render films and matched comparison in data/work/replay-033/. “The same time index drives camera, ball and all characters. Incomplete frames cannot count as a finished clip.”

## Phase 6 — Polish
- [ ] T011 Verify timings, images, hashes and tests and record results in specs/033-replay-prototype/quickstart.md.

## Dependencies and implementation strategy

T001 → T002 → US1 → US2 → US3 → T011. Verify the source clip first. US1 can check camera and track metadata in parallel. US2 can measure drift and range separately. US3 can render independent cameras concurrently within available memory.
