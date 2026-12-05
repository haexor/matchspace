# Contract: self-collision measure

One measure, three places that show it. Fields: [data-model.md](../data-model.md), Self-collision measure and Correction report.

## In the scene build's final check (`tools/check_motion.py`)

- The rule "Arm in trunk" (forearm or hand more than 3 cm in the oval trunk of `pose_selfcontact`) becomes **"Body part in body part"**: a
  player-frame counts when any pair of parts that may not touch overlaps by more than the tolerance (1 cm), with the body model of the
  player's preset.
- The listing names player, second and the pair (e.g. `thigh.l / thigh.r`), so the spot can be looked at in the viewer
  (`?match=…&t=…&mode=follow&player=…`).
- Players without a body model are named once as skipped; they are not counted.

## On a built scene (`tools/body_collision.py SCENE --measure`)

Prints per player the pairs with frames and deepest overlap, and the totals; with `--json FILE` writes the measure as JSON (fields of the
data model). Exit 0 when a measurement completes, whatever it finds (a measure never blocks). Exit 1 when the scene or presets listing is
unreadable, or no player's preset has a body model; exit 2 for wrong arguments.

## In the viewer's figure check (`window.__figureCheck`)

- Every figure gets `selfCollision`: per pair, the frames above the tolerance and the deepest overlap. Its fields are the same as the tool's.
- The figure check places the model on the figure's own joints, the positions it gives the bones. So it measures the body as drawn, after
  the viewer's fit.
- `tools/viewer_shot.py --penetration` prints the new numbers next to the garment check.

## Correction report (`meta.json`, after `tools/body_collision.py`)

`meta.bodyCollision` holds the correction report of the data model: before and after, joint change, frame change, foot slip, bone length,
limits, what is left, the time. A later run replaces it. Only numbers; no images.
