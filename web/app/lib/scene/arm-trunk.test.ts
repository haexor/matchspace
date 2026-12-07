import { describe, expect, it } from 'vitest'
import { depthIn, trunkProfile } from './arm-trunk'

/** A trunk as an elliptic tube (half-widths a sideways, b front to back) from y 0.8 to 1.3 m, the lower half moved by the pelvis (0), the
 *  upper by spine_02 (2); points every 5° and 1 cm. */
function tube(a = 0.15, b = 0.1) {
  const points: number[] = [], bones: number[] = []
  for (let y = 0.8; y < 1.3; y += 0.01) {
    for (let deg = 0; deg < 360; deg += 5) {
      const t = deg * Math.PI / 180
      points.push(a * Math.cos(t), y, 0.02 + b * Math.sin(t))
      bones.push(y < 1.05 ? 0 : 2)
    }
  }
  return trunkProfile(points, bones, 1.25)
}

describe('trunkProfile and depthIn', () => {
  it('measures a point in front of the belly as inside by its distance to the surface', () => {
    const depth = depthIn(tube(), 0, 0.9, 0.02 + 0.07, 0)
    expect(depth).toBeCloseTo(0.03, 2)
  })

  it('gives a point outside a negative depth', () => {
    expect(depthIn(tube(), 0.2, 0.9, 0.02, 0)!).toBeLessThan(-0.04)
  })

  it('measures a slice only with the bone that moves it', () => {
    expect(depthIn(tube(), 0, 0.9, 0.02, 2)).toBeNull()
    expect(depthIn(tube(), 0, 1.15, 0.07, 2)).toBeCloseTo(0.05, 2)
  })

  it('ends below the armpit and above the lowest point', () => {
    expect(depthIn(tube(), 0, 1.27, 0.02, 2)).toBeNull()
    expect(depthIn(tube(), 0, 0.7, 0.02, 0)).toBeNull()
  })
})
