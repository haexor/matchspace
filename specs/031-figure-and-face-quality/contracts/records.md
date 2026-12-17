# Contract: `inventory.md` and `steps.md`

## `inventory.md`

Sections, in order: **Method** (distances, players, scenes, builds, date); **Measurements** (a table per distance: player height px, head height px, face map size, mesh and texture sizes); **Weaknesses**
(one block per `W` id: where seen as gallery shot ids, distances, cause, place of cause, expected gain, effort, how it will be judged, owner mark); **Ranking** (the order of steps with the reason, replaced by
the owner's order once marked); **What the video can supply** (per distance, from the render-next-to-video check); **Open from the start** (weaknesses that look resolution-bound).
Constraint: no image, no face, no name; players are the ids the scene data uses; paths are relative (`data/work/figure-face-031/...`), never absolute.

## `steps.md`

One block per step in the order done: **S<nn> title**, weaknesses answered, switch, files, gates before the round (fidelity, console, tests, frame time as a pass/fail without the means), the blind round
(pair counts per distance, controls and their answers), the owner's verdicts, the decision, **then** the numbers (fidelity delta, frame time, changed-pixel share), the commit or PR. A closing section
**Result** (final blind round, verdicts, decision) and **Left open** (each open weakness with reason and what would fix it).
