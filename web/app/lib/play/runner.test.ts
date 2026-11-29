import { describe, expect, it } from 'vitest'
import { createMover } from './movement'
import type { Mover } from './movement'
import { runnerPose } from './runner'
import { DEFAULT_RATINGS, physicsOf } from './profile'

const NAMES = [
  'pelvis', 'neck', 'head', 'nose',
  ...['l', 'r'].flatMap((s) => ['Hip', 'Knee', 'Ankle', 'Toe', 'Heel', 'Shoulder', 'Elbow', 'Wrist'].map((j) => s + j)),
]
const J = Object.fromEntries(NAMES.map((name, i) => [name, i]))
const sprintSpeed = physicsOf(DEFAULT_RATINGS).sprintSpeed

type P = { x: number, y: number, z: number }
function pose(state: Mover): Record<string, P> {
  const out = NAMES.map(() => ({ x: NaN, y: NaN, z: NaN, set(x: number, y: number, z: number) { Object.assign(this, { x, y, z }) } }))
  runnerPose(state, sprintSpeed, out, J)
  return Object.fromEntries(NAMES.map((name, i) => [name, out[i]!]))
}

/** The lowest foot point as the runner defines it: ankle minus the sole, toes and heels. */
const lowestFoot = (p: Record<string, P>) => Math.min(...['l', 'r'].flatMap((s) => [p[`${s}Ankle`]!.y - 0.06, p[`${s}Toe`]!.y, p[`${s}Heel`]!.y]))

describe('runnerPose', () => {
  it('writes every joint of the set', () => {
    const p = pose(createMover(2, 3))
    for (const name of NAMES) expect(Number.isFinite(p[name]!.x + p[name]!.y + p[name]!.z), name).toBe(true)
  })

  it('puts the lowest foot point on the ground for every phase, speed and heading', () => {
    for (const speed of [0, 2, sprintSpeed, 1.15 * sprintSpeed]) {
      for (let k = 0; k < 16; k++) {
        const state = { ...createMover(5, -4, k * 0.4), phase: k * Math.PI / 8, vx: speed }
        expect(lowestFoot(pose(state)), `speed ${speed} phase ${k}`).toBeCloseTo(0, 9)
      }
    }
  })

  it('lifts the whole figure with the jump height and sinks it in the knees on landing', () => {
    const base = { ...createMover(), phase: 1, vx: 3 }
    expect(lowestFoot(pose({ ...base, y: 0.6 }))).toBeCloseTo(0.6, 9)
    expect(lowestFoot(pose({ ...base, landed: 1 }))).toBeCloseTo(-0.07, 9)
  })

  it('keeps no foot below the ground in the air', () => {
    const p = pose({ ...createMover(), y: 0.4, air: 1, phase: 2, vx: 6 })
    expect(lowestFoot(p)).toBeGreaterThanOrEqual(0.4 - 1e-9)
  })

  it('faces the heading: nose ahead of the pelvis, hips left and right of it', () => {
    for (const heading of [0, Math.PI / 2, -2]) {
      const p = pose({ ...createMover(0, 0, heading), vx: 4 })
      const ahead = (p.nose!.x - p.pelvis!.x) * Math.sin(heading) + (p.nose!.z - p.pelvis!.z) * Math.cos(heading)
      expect(ahead).toBeGreaterThan(0.05)
      expect(Math.hypot(p.lHip!.x - p.rHip!.x, p.lHip!.z - p.rHip!.z)).toBeCloseTo(0.19, 6)
    }
  })

  it('keeps the limbs at their length', () => {
    const p = pose({ ...createMover(), phase: 0.9, vx: 6 })
    const d = (a: P, b: P) => Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z)
    expect(d(p.lHip!, p.lKnee!)).toBeCloseTo(0.42, 6)
    expect(d(p.lKnee!, p.lAnkle!)).toBeCloseTo(0.41, 6)
    expect(d(p.rShoulder!, p.rElbow!)).toBeGreaterThan(0.27)
  })

  it('leans forward more at speed', () => {
    const lean = (vx: number) => {
      const p = pose({ ...createMover(0, 0, 0), vx: 0, vz: vx })
      return p.neck!.z - p.pelvis!.z
    }
    expect(lean(sprintSpeed)).toBeGreaterThan(lean(0))
  })

  it('skips joints that the set does not have instead of failing', () => {
    const out = [{ set: () => undefined }]
    expect(() => runnerPose(createMover(), sprintSpeed, out, { pelvis: 0 })).not.toThrow()
  })
})
