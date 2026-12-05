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
    { "name": "thigh.l", "kind": "taperedCapsule", "from": "lHip", "to": "lKnee",
      "share": [0.12, 0.4, 0.7, 0.95], "radius": [0.08, 0.07, 0.06, 0.05], "offset": [[0.01, 0.0], [0.0, 0.0], [-0.01, 0.0], [-0.01, 0.0]] },
    { "name": "hand.l", "kind": "taperedCapsule", "from": "lElbow", "to": "lWrist", "share": [1.05, 1.4], "radius": [0.03, 0.025],
      "offset": [[0.0, 0.0], [0.0, 0.0]] },
    { "name": "trunk.waist", "kind": "capsule", "frame": { "height": 0.45, "left": 0.7, "right": 0.7, "forward": 0.01 }, "radius": [0.1, 0.1] },
    { "name": "head", "kind": "taperedCapsule", "points": [[0.0, 0.1, 0.02], [0.0, 0.18, 0.01]], "radius": [0.08, 0.085] }
  ],
  "touch": [["thigh.l", "shin.l"], ["trunk.pelvis", "thigh.l"]],
  "fit": { "thigh.l": { "within1cm": 0.72, "outward95": 0.015 } }
}
```

The numbers above are an example of the shape, not values.

Every part is a chain: one radius per station, a tapered segment between neighbouring stations (one station is a sphere). Limbs give their
stations as shares along `from` → `to` and may move each station in the limb's frame (`offset`: forward, side; template size). The trunk
parts give two stations through `frame`, the head through `points`.

## Placing it on a player

For a player with joint positions `P` (20 joints) in one frame:

1. `k` = (|lHip − lKnee| + |lKnee − lAnkle|) / `legLength`, from the player's lengths (constant per player), as `pose-driver.ts` scales
   the figure.
2. A limb part's stations are `P[from] + share × (P[to] − P[from])`, each moved by `offset × k` along forward and side of the limb's
   frame; its radii are `radius × k`. The frame is the one `pose-driver.ts` turns the limb into:
   - forward points where the knee sticks out of the line hip–ankle (arms: away from where the elbow sticks out of shoulder–wrist);
   - while the limb is nearly straight (the joint less than 2 cm off the line, fully bent from 8 cm, smooth in between) it blends into the
     front of the pelvis (arms: of the chest);
   - forward is made square to the part's axis, side is axis × forward;
   - feet have no frame and no offsets.
3. A trunk part's centre lies between pelvis and neck at `height`, moved by `forward × k` to the front. Its left and right ends lie along
   the left direction of the frame:
   - the hip line at the pelvis, the shoulder line at the chest, interpolated in between (as the viewer bends the spine);
   - their distance is `left` and `right` times the half-width (hip or shoulder, interpolated the same way).
4. The head's stations are the neck joint plus `points × k` (the viewer hangs the head on the spine above the neck, not on the head
   joint of the data), each point as (left, up, forward) in the head frame (up: neck → head;
   forward: towards the nose, square to up; left: up × forward). Its radius is `radius × k`. Template figures keep their head at the
   figure's scale (only the fallback figure without a template enlarges the head of small players).
5. The depth of a pair is the largest over the two parts' segments and all tied closest-point pairs of `r_a + r_b − d`, where `d` is
   the closest distance of the two segments' axes (a sphere is an axis of length 0) and `r_a`, `r_b` are each segment's radius
   interpolated at that closest point. This makes the result independent of which tied points a closest-segment routine returns.

Python and TypeScript implement steps 1–5 with the same formulas; `tests/fixtures/body-model.json` holds joints, a model and the expected
depths, and both test suites check them.
