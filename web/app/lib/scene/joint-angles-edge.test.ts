// joint-angles.ts at the knee's straight end (feature 028 T008, research R1, R2): the same readings as tools/joint_angles.py, see
// tests/test_joint_angles_edge.py. The fixture cases themselves are read by joint-angles.test.ts.
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { jointAngles } from './joint-angles'

type V = [number, number, number]
interface Pose { name: string, joints: number[][] }
const fixture = JSON.parse(readFileSync(new URL('../../../../tests/fixtures/joint-angles.json', import.meta.url), 'utf8')) as
  { names: string[], poses: Pose[] }
const index = Object.fromEntries(fixture.names.map((n, i) => [n, i]))
const pose = (name: string) => fixture.poses.find((p) => p.name === name)!.joints.map((j) => [...j] as V)
const read = (joints: V[]) => jointAngles(new Float32Array(joints.flat()), index)

const X: V = [1, 0, 0], Y: V = [0, 1, 0], Z: V = [0, 0, 1]
const add = (a: V, b: V): V => [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
const mul = (a: V, k: number): V => [a[0] * k, a[1] * k, a[2] * k]
const neg = (a: V): V => mul(a, -1)
const dot = (a: V, b: V) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
const cross = (a: V, b: V): V => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
function rod(v: V, axis: V, deg: number): V {
  const k = mul(axis, 1 / Math.hypot(...axis)), a = deg * Math.PI / 180
  return add(add(mul(v, Math.cos(a)), mul(cross(k, v), Math.sin(a))), mul(k, dot(k, v) * (1 - Math.cos(a))))
}

/** The standing pose with the left knee bent in a plane turned `hipTurn`° inwards and the foot turned in `footIn`° about the shank. */
function leftLeg(bend: number, hipTurn: number, footIn: number): V[] {
  const p = pose('standing')
  const hip = p[index.lHip!]!
  const knee = add(hip, mul(Z, -0.43))
  const shank = rod(rod(neg(Z), Y, bend), Z, -hipTurn)
  const ankle = add(knee, mul(shank, 0.42))
  const foot = rod(rod(rod(X, Y, bend), Z, -hipTurn), neg(shank), -footIn)
  const heel = add(add(ankle, mul(shank, 0.07)), mul(foot, -0.05))
  p[index.lKnee!] = knee
  p[index.lAnkle!] = ankle
  p[index.lHeel!] = heel
  p[index.lToe!] = add(heel, mul(foot, 0.22))
  return p
}

describe('joint angles at the knee\'s straight end', () => {
  it('reads the foot turn with a straight knee', () => {
    expect(read(pose('straight leg, foot turned in 20'))['ankle.footTurnIn.l']).toBeCloseTo(20, 1)
  })

  it('uses the knee plane directly when the hips plane is undefined', () => {
    const got = read(pose('knee bent 90 across the shank, foot across'))
    expect(got['ankle.footTurnIn.l']).toBeCloseTo(90, 1)
    expect(got['ankle.footTurnOut.l']).toBeCloseTo(0, 1)
  })

  it('has no step in the foot turn between neighbouring knee bends', () => {
    const turn = Array.from({ length: 41 }, (_, b) => read(leftLeg(b, 20, 15))['ankle.footTurnIn.l']!)
    for (let b = 1; b < turn.length; b++) expect(Math.abs(turn[b]! - turn[b - 1]!), `bend ${b}`).toBeLessThanOrEqual(1.5)
    expect(turn[40]).toBeCloseTo(15, 1)
  })

  it('takes the overstretch from the hips\' forward plane only', () => {
    const got = read(pose('knee bent 12 sideways and 2 forward'))
    expect(got['knee.extension.l']).toBeCloseTo(2, 1)
    expect(got['knee.flexion.l']).toBe(0)
  })
})
