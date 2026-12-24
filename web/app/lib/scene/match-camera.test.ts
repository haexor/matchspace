import { describe, expect, it } from 'vitest'
import { CAMERA_FOV, blendHeading, followOffset, wrapAngle } from './match-camera'

describe('heading', () => {
  it('wraps angles into (-pi, pi]', () => {
    expect(wrapAngle(3 * Math.PI)).toBeCloseTo(Math.PI)
    expect(wrapAngle(-3 * Math.PI / 2)).toBeCloseTo(Math.PI / 2)
    expect(wrapAngle(0.5)).toBeCloseTo(0.5)
  })

  it('jumps when snapping and eases otherwise', () => {
    expect(blendHeading(0, 1, 0.016, true)).toBeCloseTo(1)
    const eased = blendHeading(0, 1, 0.1, false)
    expect(eased).toBeGreaterThan(0)
    expect(eased).toBeLessThan(1)
    expect(eased).toBeCloseTo(1 - Math.exp(-0.4))
  })

  it('turns the short way round the circle', () => {
    expect(blendHeading(3.0, -3.0, 0.1, true)).toBeCloseTo(-3.0 + 2 * Math.PI)
    expect(blendHeading(-3.0, 3.0, 0.1, true)).toBeCloseTo(3.0 - 2 * Math.PI)
  })
})

describe('followOffset', () => {
  it('puts the camera behind the scene z axis and above by default', () => {
    const o = followOffset(0, 1, 1)
    expect(o.x).toBeCloseTo(0)
    expect(o.y).toBe(6)
    expect(o.z).toBe(12)
  })

  it('orbits, zooms and tilts', () => {
    const o = followOffset(90, 0.5, 2)
    expect(o.x).toBeCloseTo(6)
    expect(o.z).toBeCloseTo(0)
    expect(o.y).toBe(6)
  })

  it('takes tilt 0 as a level camera and ignores a zoom that is not positive', () => {
    expect(followOffset(0, 1, 0).y).toBe(0)
    expect(followOffset(0, 0, 1).z).toBe(12)
    expect(followOffset(0, -2, 1).z).toBe(12)
  })
})

describe('field of view', () => {
  it('is wide only through the eyes of a player, so following looks the same from every mode before it', () => {
    expect(CAMERA_FOV.follow).toBe(CAMERA_FOV.free)
    expect(CAMERA_FOV.fp).toBeGreaterThan(CAMERA_FOV.free!)
  })
})
