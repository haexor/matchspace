# Contract: viewer

## Figure (`pose-driver.ts`)

- **Hands**: the forearm's turn (pronation and supination) and the wrist are set by `hand-pose.ts`, not copied from the forearm:
  - by default the palm faces the thigh with the wrist straight (a relaxed or running hand);
  - the elbow's bend and the arm's swing decide how far the forearm turns;
  - every value stays within the table's `forearm` and `wrist` entries.
- **Arms out of the trunk** (owner 2026-12-07): the scene's body model keeps the arm off the trunk's skin, but shirt and shorts are cut
  wider. `trunk-clearance.ts` measures stations from the lower upper arm to the fingers, each with the arm's thickness, against the
  trunk's rest profile of shirt, shorts and trunk skin; while one is inside, the whole arm turns about the shoulder just far enough.
- **Elbow**: a forearm bend behind the upper arm's line is dropped (a nearly straight arm's small bend the wrong way).
- **Head**: as today from neck, head and nose. The scene data is already in range after US2; the figure check confirms it.
- **Feet**: as today from heel and toe. The scene data is already in range after US2; the figure check confirms it.
- **No new settings and no new UI texts**. If one is needed later, it goes through i18n and applies on selection.

## Figure check (`figure-check.ts`)

- A new rule `jointRange` per figure and frame: violations of the table, measured on the figure's bones. It uses the same angles as the
  build: `joint-angles.ts` for the joints of the scene data, and the bones themselves for forearm and wrist.
- The result object gets `jointRange: { frames, share, worst: [{ joint, direction, side, excess, frame }] }`. `tools/viewer_shot.py
  --penetration` writes it into its JSON as it writes the other rules.
- SC-008: `share` is 0 on every rebuilt scene.
- A second measure `armInTrunk: { frames, inside, share, worst: [{ frame, side, part, depth }] }`: forearm and hand vertices of the drawn
  figure more than 5 mm inside the rest profile of shirt, shorts and trunk skin (`arm-trunk.ts`).

## Cost

- The hand turn and the check run only for template figures.
- The check runs only in the figure check.
- The frame time is measured before and after (`--frame-time`), as in 025 and 026.
