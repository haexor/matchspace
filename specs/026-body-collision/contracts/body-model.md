# Contract: body model of a template

Produced by `tools/template_build.py` through `tools/template_body.py` (inside Blender). Read by `tools/body_model.py` (tools on a scene)
and `web/app/lib/scene/body-model.ts` (viewer). Fields: [data-model.md](../data-model.md), Body model and Part volume.

## Where it is stored

- In the template glb: `asset.extras.bodyModel` (the JSON object below), stamped by the build like the fingerprint.
- In `web/models/player/presets.json`: `built.<preset>.bodyModel`, the same object, listed by the build for every current figure.
- A preset built before this feature has no `bodyModel`. The tools report its players as skipped; the viewer measures nothing for them.
- `template_body.py` is a fingerprint input (`tools/template_preset.FINGERPRINT_TOOLS`): changing the fit makes the figures stale until
  rebuilt.

## Format

```json
{
  "version": 1,
  "legLength": 0.796,
  "parts": [
    { "name": "thigh.l", "kind": "taperedCapsule", "from": "lHip", "to": "lKnee", "share": [0.1, 1.0], "radius": [0.085, 0.055] },
    { "name": "hand.l", "kind": "taperedCapsule", "from": "lElbow", "to": "lWrist", "share": [1.0, 1.45], "radius": [0.035, 0.03] },
    { "name": "trunk.waist", "kind": "capsule", "frame": { "height": 0.45, "left": 0.7, "right": 0.7, "forward": 0.01 }, "radius": [0.1, 0.1] },
    { "name": "head", "kind": "sphere", "centre": [0.0, 0.02, 0.07], "radius": [0.095, 0.095] }
  ],
  "touch": [["thigh.l", "shin.l"], ["trunk.pelvis", "thigh.l"]],
  "fit": { "thigh.l": { "within1cm": 0.97, "outward95": 0.006 } }
}
```

The numbers above are an example of the shape, not values.

## Placing it on a player

For a player with joint positions `P` (20 joints) in one frame:

1. `k` = (|lHip − lKnee| + |lKnee − lAnkle|) / `legLength`, from the player's lengths (constant per player), as `pose-driver.ts` scales
   the figure.
2. A limb part's ends are `P[from] + share × (P[to] − P[from])`; its radii are `radius × k`.
3. A trunk part's centre lies between pelvis and neck at `height`, moved by `forward × k` to the front. Its left and right ends lie along
   the left direction of the frame:
   - the hip line at the pelvis, the shoulder line at the chest, interpolated in between (as the viewer bends the spine);
   - their distance is `left` and `right` times the half-width (hip or shoulder, interpolated the same way).
4. The head sphere's centre is the neck joint plus `centre × k` (the viewer hangs the head on the spine above the neck, not on the head
   joint of the data), with `centre` as (left, up, forward) in the head frame (up: neck → head;
   forward: towards the nose, square to up; left: up × forward). Its radius is `radius × k`. Template figures keep their head at the
   figure's scale (only the fallback figure without a template enlarges the head of small players).
5. The depth of a pair is `r_a + r_b − d`, where `d` is the closest distance of the two axes (a sphere is an axis of length 0) and `r_a`,
   `r_b` are each part's radius interpolated at its closest point.

Python and TypeScript implement steps 1–5 with the same formulas; `tests/fixtures/body-model.json` holds joints, a model and the expected
depths, and both test suites check them.
