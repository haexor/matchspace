import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { jointAngles } from './joint-angles'

interface Pose { name: string, joints: number[][], expected: Record<string, number | null> }
const fixture = JSON.parse(readFileSync(new URL('../../../../tests/fixtures/joint-angles.json', import.meta.url), 'utf8')) as
  { names: string[], tolerance: number, poses: Pose[] }
const index = Object.fromEntries(fixture.names.map((n, i) => [n, i]))
const angles = (pose: Pose) => jointAngles(new Float32Array(pose.joints.flat()), index)

describe('joint angles (shared fixture with tools/joint_angles.py)', () => {
  for (const pose of fixture.poses) {
    it(`reads ${pose.name}`, () => {
      const got = angles(pose)
      for (const [key, want] of Object.entries(pose.expected)) {
        expect(key in got, key).toBe(true)
        if (want === null) expect(Number.isNaN(got[key]), `${key} = ${got[key]}`).toBe(true)
        else expect(Math.abs(got[key]! - want), `${key} = ${got[key]}, want ${want}`).toBeLessThanOrEqual(fixture.tolerance)
      }
    })
  }

  it('leaves the turns undefined with straight joints', () => {
    const got = angles(fixture.poses[0]!)
    for (const key of ['hip.internalRotation.l', 'ankle.footTurnOut.r', 'shoulder.externalRotation.l']) expect(Number.isNaN(got[key])).toBe(true)
  })

  it('reads a pose at an offset', () => {
    const pose = fixture.poses[1]!
    const points = new Float32Array([...new Array(60).fill(0), ...pose.joints.flat()])
    expect(jointAngles(points, index, 60)['knee.flexion.l']).toBeCloseTo(90, 1)
  })
})
