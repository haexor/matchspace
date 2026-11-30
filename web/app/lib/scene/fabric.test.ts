import { describe, expect, it } from 'vitest'
import { boxUv, knitNormals, stitchHeight } from './fabric.js'

describe('stitchHeight', () => {
  it('is high on the legs of the V and low between the loops and in the groove of a row', () => {
    expect(stitchHeight(0.5, 0.995)).toBeLessThan(0.05)               // groove at the bottom of the row, where the V ends
    expect(stitchHeight(0.5 - 0.3 * 0.5, 0.5)).toBeCloseTo(1)         // on the left leg half way down
    expect(stitchHeight(0.5, 0.3)).toBeLessThan(0.1)                  // inside the V
  })
})

describe('knitNormals', () => {
  it('gives unit normals facing out, flat where the relief is flat', () => {
    const size = 32, data = knitNormals(size, 2)
    expect(data.length).toBe(size * size * 4)
    for (let o = 0; o < data.length; o += 4) {
      const n = [data[o]!, data[o + 1]!, data[o + 2]!].map((c) => c / 255 * 2 - 1)
      expect(Math.hypot(...n)).toBeCloseTo(1, 1)
      expect(n[2]!).toBeGreaterThan(0.3)
    }
  })
})

describe('boxUv', () => {
  it('projects along the dominant axis of the normal, in tiles', () => {
    const uv = boxUv(new Float32Array([0.1, 1.2, 0.3, 0.1, 1.2, 0.3, 0.1, 1.2, 0.3]), new Float32Array([1, 0, 0, 0, 1, 0, 0, 0, -1]), 0.1)
    expect(Array.from(uv).map((x) => Math.round(x * 10) / 10)).toEqual([3, 12, 1, 3, 1, 12])
  })
})
