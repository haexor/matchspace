import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { selfCollisionMeter } from './self-collision'
import type { BodyModel, JointIndex, Point } from './body-model'

// 026: the viewer's self-collision measure on the shared fixture's model and poses.
const fixture = JSON.parse(readFileSync(new URL('../../../../tests/fixtures/body-model.json', import.meta.url), 'utf8')) as
  { model: BodyModel, cases: Array<{ name: string, joints: Record<string, [number, number, number]> }> }

function pose(name: string): { P: Point[], J: JointIndex } {
  const c = fixture.cases.find((x) => x.name === name)!
  const J: JointIndex = {}, P: Point[] = []
  Object.entries(c.joints).forEach(([n, [x, y, z]], i) => { J[n] = i; P.push({ x, y, z }) })
  return { P, J }
}

describe('self-collision of a figure', () => {
  it('counts the frames over the tolerance per pair and keeps the deepest overlap', () => {
    const meter = selfCollisionMeter(fixture.model)
    const standing = pose('standing'), crossing = pose('foot-across-shin')
    meter.measure(standing.P, standing.J)                   // thighs 2 cm into each other
    meter.measure(crossing.P, crossing.J)                   // and the right foot 2 cm into the left shin
    const report = meter.report()
    expect(report.frames).toBe(2)
    expect(report.overlapping).toBe(2)
    const thighs = report.pairs.find((p) => p.pair === 'thigh.l/thigh.r')!
    expect(thighs.frames).toBe(2)
    expect(thighs.deepest).toBeCloseTo(0.02, 4)
    expect(report.pairs.find((p) => p.pair === 'shin.l/foot.r')?.frames).toBe(1)
  })

  it('does not count parts that only touch', () => {
    const model: BodyModel = { ...fixture.model, parts: fixture.model.parts.map((p) => (p.name.startsWith('thigh') ? { ...p, radius: [0.054, 0.054] } : p)) }
    const meter = selfCollisionMeter(model)
    const standing = pose('standing')
    meter.measure(standing.P, standing.J)                   // thighs 0.8 cm into each other: touching
    expect(meter.report().pairs.find((p) => p.pair === 'thigh.l/thigh.r')).toBeUndefined()
  })
})
