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
- has the attributes `POSITION`, `NORMAL`, `JOINTS_0`, `WEIGHTS_0`, `_MAXDIST` (float, m) and `indices`;
- on `Cloth_shorts` only, has `_COVERED` (float, 0..1).

A viewer without cloth support ignores these nodes. The garments, the body and their order are unchanged.

## presets.json

Each preset entry gets `capsules`:

```json
"capsules": [
  { "bone": "thigh_l", "from": [0, 0, 0], "to": [0, 0.41, 0], "radius": 0.072 }
]
```

- `from` and `to` are in the bone's rest space (m, glTF axes).
- The bones are pelvis, spine_01, spine_02, thigh_l/r, calf_l/r, upperarm_l/r and lowerarm_l/r.

`template_cloth.py` is in the fingerprint inputs (`FINGERPRINT_TOOLS`). A preset built before this feature has neither cloth nodes nor
capsules. For it, the viewer shows the bound kit, and the cloth switch has no effect there.
