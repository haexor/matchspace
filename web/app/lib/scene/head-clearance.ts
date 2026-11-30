// Arms that do not pass through the head of the figure as drawn. The pose data only knows the middle of the ears; the figure has its own skull,
// hair and head size (avatar.js scales the head of small players), so the check runs on the figure: the skull is an ellipsoid in the space
// of the head bone, and elbow and wrist turn outwards until upper arm, forearm and hand only touch it. Bone lengths stay.
import * as THREE from 'three'

/** Axis-aligned ellipsoid in the space of the head bone. */
export interface Skull {
  centre: THREE.Vector3
  axes: THREE.Vector3
}

/** Points along the upper arm (share from the shoulder) and the forearm (share from the elbow; beyond 1 is the hand). */
const UPPER = [0.5, 0.75, 1]
const FORE = [0.25, 0.5, 0.75, 1, 1.25, 1.45]
const PASSES = 6
/** Lowest share of the head height that counts as skull: below it are jaw and chin, which a forearm may pass in front of. */
const CRANIUM_FROM = 0.3

/** The skull from points of head and hair in the space of the head bone: bounding box of everything above CRANIUM_FROM of the head height. */
export function skullFromPoints(points: readonly THREE.Vector3[]): Skull | null {
  if (points.length < 4) return null
  const all = new THREE.Box3().setFromPoints(points as THREE.Vector3[])
  const from = all.min.y + CRANIUM_FROM * (all.max.y - all.min.y)
  const box = new THREE.Box3().setFromPoints(points.filter((p) => p.y >= from))
  return { centre: box.getCenter(new THREE.Vector3()), axes: box.getSize(new THREE.Vector3()).multiplyScalar(0.5) }
}

/** How far `point` must move to lie outside the skull grown by `radius` (all in head space); null when it is outside already. */
export function pushOut(point: THREE.Vector3, radius: number, skull: Skull): THREE.Vector3 | null {
  const a = skull.axes.clone().addScalar(radius)
  const u = point.clone().sub(skull.centre).divide(a)
  const r = u.length()
  if (r >= 1) return null
  if (r < 1e-9) u.set(0, 0, -1) // in the very middle: out to the back
  return u.normalize().multiply(a).add(skull.centre).sub(point)
}

export interface ArmPoints {
  shoulder: THREE.Vector3
  elbow: THREE.Vector3
  wrist: THREE.Vector3
}

/**
 * Elbow and wrist moved so that the arm stays outside the skull; null when nothing touches. Positions in any space in which `toHead`
 * maps a point into head space and `fromHead` back (both linear); radii in head space.
 */
export function clearArm(arm: ArmPoints, skull: Skull, radii: { upper: number, fore: number },
  toHead: (p: THREE.Vector3) => THREE.Vector3, fromHead: (p: THREE.Vector3) => THREE.Vector3): { elbow: THREE.Vector3, wrist: THREE.Vector3 } | null {
  const s = arm.shoulder
  let e = arm.elbow.clone(), w = arm.wrist.clone()
  const upper = e.distanceTo(s), fore = w.distanceTo(e)
  let moved = false
  const along = (a: THREE.Vector3, b: THREE.Vector3, t: number) => a.clone().lerp(b, t)
  /** The largest push of the samples, as a displacement of the joint at the end of the segment (a sample at share t moves 1/t as far). */
  const largest = (a: THREE.Vector3, b: THREE.Vector3, shares: number[], radius: number) => {
    let best: THREE.Vector3 | null = null
    for (const t of shares) {
      const local = pushOut(toHead(along(a, b, t)), radius, skull)
      if (!local) continue
      const tip = toHead(along(a, b, t)).add(local)
      const step = fromHead(tip).sub(along(a, b, t)).divideScalar(t)
      if (!best || step.length() > best.length()) best = step
    }
    return best
  }
  for (let pass = 0; pass < PASSES; pass++) {
    const pe = largest(s, e, UPPER, radii.upper), pw = largest(e, w, FORE, radii.fore)
    if (!pe && !pw) break
    moved = true
    const e2 = pe ? e.clone().add(pe).sub(s).setLength(upper).add(s) : e
    const w2 = (pw ? w.clone().add(pw) : w.clone().add(e2).sub(e)).sub(e2).setLength(fore).add(e2)
    e = e2
    w = w2
  }
  return moved ? { elbow: e, wrist: w } : null
}
