import { describe, expect, it } from 'vitest'
import { outerWall } from './figure-check'

// The shorts under the shirt: only the outer wall of a garment with thickness is checked (its inner wall's normals point to the body).
describe('outerWall', () => {
  it('keeps the vertices whose normals point away from the tube, also off the origin', () => {
    const positions: number[] = [], normals: number[] = []
    const centre = [0.3, 0, -0.2]
    for (const [r, sign] of [[0.1, 1], [0.097, -1]] as const) {
      for (let j = 0; j < 16; j++) {
        const a = (2 * Math.PI * j) / 16
        positions.push(centre[0]! + r * Math.cos(a), 0.9, centre[2]! + r * Math.sin(a))
        normals.push(sign * Math.cos(a), 0, sign * Math.sin(a))
      }
    }
    const kept = Array.from(outerWall(positions, normals, Int32Array.from({ length: 32 }, (_, i) => i)))
    expect(kept).toEqual(Array.from({ length: 16 }, (_, i) => i))
  })
})
