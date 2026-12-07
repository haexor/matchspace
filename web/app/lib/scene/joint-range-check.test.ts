import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import * as THREE from 'three'
import { RANGE_TOLERANCE, armAngles, excessOf, jointRangeCollector, limitOf } from './joint-range-check'
import type { FigureArm, RangeEntry } from './joint-range-check'
import { jointAngles } from './joint-angles'
import table from './joint-ranges.json'

interface Pose { name: string, joints: number[][] }
const fixture = JSON.parse(readFileSync(new URL('../../../../tests/fixtures/joint-angles.json', import.meta.url), 'utf8')) as
  { names: string[], poses: Pose[] }
const index = Object.fromEntries(fixture.names.map((n, i) => [n, i]))
const entry = (joint: string, direction: string) => (table.joints as RangeEntry[]).find((e) => e.joint === joint && e.direction === direction)!

// three's frame of the figure: x left, y up, z forward
const LEFT = new THREE.Vector3(1, 0, 0), DOWN = new THREE.Vector3(0, -1, 0), FORWARD = new THREE.Vector3(0, 0, 1)

/** The left arm hanging, elbow bent 90° forwards, thumb up and palm to the middle; `turn` turns hand and forearm about the forearm. */
function arm(turn = 0, wrist = 0): FigureArm {
  const fore = FORWARD.clone()
  const palm = new THREE.Vector3(-1, 0, 0).applyAxisAngle(fore, turn * Math.PI / 180)
  const thumb = new THREE.Vector3(0, 1, 0).applyAxisAngle(fore, turn * Math.PI / 180)
  const hand = fore.clone().applyAxisAngle(thumb, -wrist * Math.PI / 180)   // towards the palm
  return { upper: DOWN.clone(), fore, front: FORWARD.clone(), forePalm: palm.clone(), foreThumb: thumb, palm, hand }
}

describe('joint range check', () => {
  it('interpolates limits that depend on another angle', () => {
    const e = entry('hip', 'flexion')
    expect(limitOf(e, { 'knee.flexion.l': 45 }, 'l')).toBeCloseTo(135, 6)
    expect(limitOf(e, { 'knee.flexion.l': 200 }, 'l')).toBe(150)
    expect(Number.isNaN(limitOf(e, { 'knee.flexion.l': NaN }, 'l'))).toBe(true)
  })

  it('measures the scene joints of a posed figure as the build does', () => {
    for (const pose of fixture.poses) {
      const excess = excessOf(jointAngles(new Float32Array(pose.joints.flat()), index), 'scene')
      expect(Object.keys(excess)).toContain('ankle.dorsiflexion.l')
      expect(Object.keys(excess).some((k) => k.startsWith('forearm'))).toBe(false)
    }
  })

  it('reads a relaxed arm as inside and a hand turned beyond the forearm range as outside', () => {
    expect(Math.max(...Object.values(excessOf(armAngles('l', arm(), LEFT), 'viewer')))).toBeLessThan(0)
    const over = excessOf(armAngles('l', arm(110), LEFT), 'viewer')
    expect(over['forearm.pronation.l']).toBeCloseTo(110 - entry('forearm', 'pronation').max!, 3)
    const back = excessOf(armAngles('l', arm(-120), LEFT), 'viewer')
    expect(back['forearm.supination.l']).toBeCloseTo(120 - entry('forearm', 'supination').max!, 3)
  })

  it('reads a wrist bent towards the palm as flexion', () => {
    const angles = armAngles('l', arm(0, 50), LEFT)
    expect(angles['wrist.flexion.l']).toBeCloseTo(50, 3)
    expect(angles['wrist.extension.l']).toBe(0)
  })

  it('collects frames over the tolerance and the largest excess per key', () => {
    const c = jointRangeCollector()
    c.add(3, { 'forearm.pronation.l': 5, 'neck.rotation': -10 })
    c.add(4, { 'forearm.pronation.l': 20, 'knee.extension.r': RANGE_TOLERANCE / 2 })
    c.add(5, { 'forearm.pronation.l': -1 })
    expect(c.report()).toEqual({ tolerance: RANGE_TOLERANCE, frames: 3, violating: 2, share: 2 / 3,
      worst: [{ joint: 'forearm', direction: 'pronation', side: 'l', excess: 20, frame: 4 }] })
  })
})

describe('elbow overstretch on the figure', () => {
  it('counts only the bend behind the upper arm, not a bend sideways', () => {
    const side = arm()
    side.fore = new THREE.Vector3(0.34, -0.94, -1e-9).normalize()   // 20° sideways, a hair behind
    expect(armAngles('l', side, LEFT)['elbow.extension.l']).toBeLessThan(0.01)
    const back = arm()
    back.fore = new THREE.Vector3(0, -Math.cos(0.3), -Math.sin(0.3))  // 17° behind the hanging upper arm
    expect(armAngles('l', back, LEFT)['elbow.extension.l']).toBeCloseTo(0.3 * 180 / Math.PI, 3)
  })
})
