# Contract: cloth parts of the template

Produced by `tools/template_build.py` through `tools/template_cloth.py`. Read by the viewer (`web/app/lib/scene/template.ts`, `cloth/`).

## glb nodes

Each template glb (`web/models/player/template-<preset>.glb`) has, besides the render garments:

| Node | Mesh | Skin |
|---|---|---|
| `Cloth_shirt` | single-layer cloth mesh of the short-sleeved shirt | the template skin, like `Garment_shirt` |
| `Cloth_shirtLong` | the same for the long-sleeved shirt | like `Garment_shirtLong` |
| `Cloth_shorts` | single-layer cloth mesh of the shorts | like `Garment_shorts` |

Every cloth node:
- is hidden: it is never rendered (no material, or the viewer hides it);
- has the attributes `POSITION`, `NORMAL`, `JOINTS_0`, `WEIGHTS_0`, `_MAXDIST` (float, m) and `indices` (three.js reads the custom
  attributes in lower case, `_maxdist`);
- on `Cloth_shorts` only, has `_COVERED` (float, 0..1), a build-time simulation mask: shorts cloth points with 1 are held (their
  `_MAXDIST` is 0). This is separate from the render-vertex press weight. The viewer computes that weight from the shirt cloth mesh: 0 at
  and below the shirt hem, 1 from `PRESS_FADE` (1.5 cm) above it, with a smooth transition between.

A viewer without cloth support ignores these nodes. The garments, the body and their order are unchanged.

## Body under the free edges

The build removes the body faces deep under the garments every figure wears (`template_garments.remove_covered`). Under the free edges of the
moving cloth (shorts legs, sleeve ends) it keeps the body `CLOTH_REACH` (8 cm) in from the edge: the fabric swings away from the body
there, and a body cut 3 cm in showed as a hole in the thigh.

## Maximum distance

`_MAXDIST` is 0 on the held parts and ramps up along the surface to the free edge (`template_cloth.MAX_DISTANCE`): hem 2 cm over 15 cm,
sleeve end 1.5 cm over 8 cm, long-sleeve cuff 0.75 cm over 6 cm, shorts leg 1.5 cm over 12 cm.

## Not in the template

No body volumes (capsules): they were tried and dropped. Rigid on their bones, they fought the skinned fabric at the joints and threw it
decimetres off its place; the viewer keeps the cloth outside the skinned garment instead (`cloth-guard.ts`).

`template_cloth.py` is in the fingerprint inputs (`FINGERPRINT_TOOLS`). A preset built before this feature has no cloth nodes. For it, the
viewer shows the bound kit, and the cloth switch has no effect there.
