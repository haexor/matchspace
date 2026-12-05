import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { depths, forbidden, place, scaleOf } from './body-model'
import type { BodyModel, JointIndex, Point } from './body-model'

// 026: the shared fixture of tools/body_model.py and this module (specs/026-body-collision/contracts/body-model.md).
interface Case {
  name: string
  joints: Record<string, [number, number, number]>
  k: number
  parts: Record<string, { ends: [number[], number[]], radii: [number, number] }>
  depths: Array<[string, string, number]>
}
const fixture = JSON.parse(readFileSync(new URL('../../../../tests/fixtures/body-model.json', import.meta.url), 'utf8')) as { model: BodyModel, cases: Case[] }
const model = fixture.model

function pose(c: Case): { P: Point[], J: JointIndex } {
  const J: JointIndex = {}, P: Point[] = []
  Object.entries(c.joints).forEach(([name, [x, y, z]], i) => { J[name] = i; P.push({ x, y, z }) })
  return { P, J }
}

describe('the body model on a figure', () => {
  it('takes the scale from the leg', () => {
    for (const c of fixture.cases) {
      const { P, J } = pose(c)
      expect(scaleOf(model, P, J)).toBeCloseTo(c.k, 9)
    }
  })

  it('places the parts as the contract does', () => {
    for (const c of fixture.cases) {
      const { P, J } = pose(c)
      const placed = place(model, P, J, c.k)
      for (const [name, want] of Object.entries(c.parts)) {
        const i = placed.part.indexOf(placed.names.indexOf(name))
        for (let d = 0; d < 3; d++) {
          expect(placed.start[3 * i + d]).toBeCloseTo(want.ends[0][d]!, 9)
          expect(placed.end[3 * i + d]).toBeCloseTo(want.ends[1][d]!, 9)
        }
        expect(placed.radius[2 * i]).toBeCloseTo(want.radii[0], 12)
        expect(placed.radius[2 * i + 1]).toBeCloseTo(want.radii[1], 12)
      }
    }
  })

  it('gives the depths of the fixture', () => {
    for (const c of fixture.cases) {
      const { P, J } = pose(c)
      const placed = place(model, P, J, c.k)
      const pairs = c.depths.map(([a, b]) => [placed.names.indexOf(a), placed.names.indexOf(b)] as const)
      const got = depths(placed, pairs)
      c.depths.forEach(([, , want], k) => expect(got[k]).toBeCloseTo(want, 6))
    }
  })

  it('checks every pair the contact table does not allow, left against right included', () => {
    const names = model.parts.map((p) => p.name)
    const checked = new Set(forbidden(model).map(([i, j]) => [names[i], names[j]].sort().join('|')))
    expect(checked.size + model.touch.length).toBe((names.length * (names.length - 1)) / 2)
    expect(checked.has(['thigh.l', 'thigh.r'].sort().join('|'))).toBe(true)
    expect(checked.has(['thigh.l', 'shin.l'].sort().join('|'))).toBe(false)
  })
})
