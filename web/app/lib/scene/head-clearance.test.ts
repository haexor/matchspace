import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { clearArm, pushOut, skullFromPoints } from './head-clearance'
import type { Skull } from './head-clearance'

const v = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z)
const same = (p: THREE.Vector3) => p.clone()
/** Skull of 0.1 m half axes around (0, 1.68, 0); head space = world space here. */
const skull: Skull = { centre: v(0, 1.68, 0), axes: v(0.1, 0.12, 0.11) }

function outside(p: THREE.Vector3, radius: number) {
  return pushOut(p, radius - 1e-6, skull) === null
}

describe('pushOut', () => {
  it('leaves points outside the grown skull alone', () => {
    expect(pushOut(v(0.2, 1.68, 0), 0.04, skull)).toBeNull()
  })

  it('moves a point inside onto the surface of the grown skull', () => {
    const p = v(0.05, 1.68, 0)
    const d = pushOut(p, 0.04, skull)!
    expect(p.clone().add(d).x).toBeCloseTo(0.14)
  })
})

describe('skullFromPoints', () => {
  it('takes the cranium (upper part of the head) as box-shaped ellipsoid', () => {
    const points = [v(-0.08, 0, 0), v(0.08, 0, 0), v(-0.1, 0.1, -0.1), v(0.1, 0.25, 0.1), v(0, 0.2, 0)]
    const s = skullFromPoints(points)!
    expect(s.centre.toArray()).toEqual([0, 0.175, 0])
    expect(s.axes.y).toBeCloseTo(0.075)
  })
})

describe('clearArm', () => {
  const arm = { shoulder: v(-0.18, 1.46, 0), elbow: v(-0.2, 1.64, 0.05), wrist: v(0.02, 1.7, 0.04) } // hand through the back of the head

  it('turns elbow and wrist out of the skull and keeps the bone lengths', () => {
    const fixed = clearArm(arm, skull, { upper: 0.05, fore: 0.04 }, same, same)!
    expect(fixed).not.toBeNull()
    expect(fixed.elbow.distanceTo(arm.shoulder)).toBeCloseTo(arm.elbow.distanceTo(arm.shoulder))
    expect(fixed.wrist.distanceTo(fixed.elbow)).toBeCloseTo(arm.wrist.distanceTo(arm.elbow))
    for (const t of [0.25, 0.5, 0.75, 1, 1.25]) expect(outside(fixed.elbow.clone().lerp(fixed.wrist, t), 0.035)).toBe(true)
  })

  it('returns null for an arm that hangs beside the body', () => {
    expect(clearArm({ shoulder: v(-0.18, 1.46, 0), elbow: v(-0.24, 1.2, 0), wrist: v(-0.25, 0.95, 0) }, skull, { upper: 0.05, fore: 0.04 }, same, same)).toBeNull()
  })

  it('works through a change of space (scaled head)', () => {
    const scale = 1.2
    const toHead = (p: THREE.Vector3) => p.clone().sub(skull.centre).divideScalar(scale).add(skull.centre)
    const fromHead = (p: THREE.Vector3) => p.clone().sub(skull.centre).multiplyScalar(scale).add(skull.centre)
    const fixed = clearArm(arm, skull, { upper: 0.05 / scale, fore: 0.04 / scale }, toHead, fromHead)!
    const grown: Skull = { centre: skull.centre, axes: skull.axes.clone().multiplyScalar(scale) }
    expect(pushOut(fixed.wrist, 0.04 - 1e-3, grown)).toBeNull()
  })
})
