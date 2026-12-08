import { describe, expect, it } from 'vitest'
import { compareCamera, figureHeading } from './compare-view'

const near = (a: number, b: number) => expect(a).toBeCloseTo(b, 6)

describe('figureHeading', () => {
  it('takes the direction of travel when the figure runs', () => {
    near(figureHeading({ x: 3, z: 0 }, { x: 0, z: 1 }), Math.PI / 2)
  })
  it('takes the way the head looks when the figure stays on the spot', () => {
    near(figureHeading({ x: 0.4, z: 0 }, { x: 0, z: -0.1 }), Math.PI)
  })
  it('is 0 without travel or face', () => {
    expect(figureHeading(null, null)).toBe(0)
    expect(figureHeading({ x: 0, z: 0 }, { x: 0, z: 0 })).toBe(0)
  })
})

describe('compareCamera', () => {
  it('keeps the default camera for free, whatever the heading', () => {
    expect(compareCamera('free', 1.2)).toEqual({ position: { x: 0, y: 1.3, z: 4.2 }, target: { x: 0, y: 0.9, z: 0 } })
  })
  it('stands in front of, behind and beside a figure running along +x', () => {
    const h = Math.PI / 2
    near(compareCamera('front', h).position.x, 4.2)
    near(compareCamera('back', h).position.x, -4.2)
    // facing +x with y up, the figure's left is -z and its right +z
    near(compareCamera('left', h).position.z, -4.2)
    near(compareCamera('right', h).position.z, 4.2)
    near(compareCamera('left', h).position.x, 0)
  })
  it('puts the left camera on +x for a figure facing +z (it sees x growing to its left)', () => {
    near(compareCamera('left', 0).position.x, 4.2)
  })
  it('looks down from above and a little behind', () => {
    const c = compareCamera('top', 0)
    expect(c.position.y).toBeGreaterThan(4)
    expect(c.position.z).toBeLessThan(0)
  })
})
