# Contract: joint range table

File: `web/app/lib/scene/joint-ranges.json`, committed. Read by `tools/joint_ranges.py` (by its path in the repository) and imported by
the viewer (`joint-angles.ts`, `joint-range-check.ts`, `hand-pose.ts`). Fields as in [data-model.md](../data-model.md#joint-range-table).

## Shape

```json
{
  "version": 1,
  "tolerance": 3,
  "joints": [
    { "joint": "ankle", "direction": "dorsiflexion", "max": 30, "typical": 20, "scope": "scene", "source": "soucie2011" },
    { "joint": "ankle", "direction": "footTurnOut", "max": null, "typical": null, "scope": "scene", "source": "...",
      "by": { "angle": "knee.flexion", "points": [[0, 25], [90, 45]] } }
  ],
  "sources": { "soucie2011": { "authors": "Soucie et al.", "year": 2011, "title": "...", "doi": "..." } }
}
```

The values above only show the shape. The values themselves are in [research.md](../research.md) R2.

## Angles and their sign

On the 20-joint skeleton (x forward, y left, z up in the body; [R3](../research.md)):

| Joint | Directions | Read from |
|---|---|---|
| ankle | dorsiflexion (toes up), plantarflexion, inversion, eversion, footTurnOut and footTurnIn (the foot against the knee's bending plane) | shank ankle→knee, foot heel→toe, the plane heel–ankle–toe |
| knee | flexion; hyperextension shows as the bend pointing forwards | thigh and shank |
| hip | flexion and extension (thigh against the trunk line, which includes the lower back: R3), abduction, adduction, internal/external rotation (the knee's bending plane against the trunk; only with the knee bent) | trunk frame (hip line, pelvis → neck), thigh |
| spine | lateralBend, rotation (flexion and extension are not observable apart from the hip's: R3) | shoulder line against hip line about the trunk's up |
| shoulder | flexion, extension, abduction, horizontal adduction, internal/external rotation (the elbow's bending plane; only with the elbow bent) | chest frame, upper arm, forearm |
| elbow | flexion | upper arm, forearm |
| neck | flexion, extension, lateralBend, rotation | chest frame, neck→head, head→nose |
| forearm, wrist | pronation/supination, flexion/extension, deviation | the figure's bones only (`scope: viewer`) |

An angle that is undefined in a frame is skipped there, not counted as a violation:
- the hip's and the foot's turn need the knee bent at least 20°; the foot's turn also needs the foot across the shank (its part square
  to the shank at least half its length), not folded along it;
- the shoulder's turn needs the elbow bent at least 20°.

## Guarantees

- One table for the build, the motion check, the 026 limit step and the viewer. There are no copies of the values in code.
- Python and TypeScript read the same angles from the same joints: within 0.1° on `tests/fixtures/joint-angles.json`.
- Changing a value raises `version`. Reports print the version they used.
