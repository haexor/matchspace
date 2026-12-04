import { describe, expect, it } from 'vitest'
import { neighboursOf, smoothOffsets } from './cloth-smooth'

// A strip of 2 × N points: a smooth swing (a ramp along the strip) with a one-point buckle on top.
const N = 20

function strip(): Uint32Array {
  const indices: number[] = []
  for (let k = 0; k + 1 < N; k++) indices.push(k, k + 1, N + k, k + 1, N + k + 1, N + k)
  return Uint32Array.from(indices)
}

describe('smoothed cloth deviation', () => {
  it('finds each point\'s neighbours once', () => {
    const n = neighboursOf(strip(), 2 * N)
    expect(n.start[1]! - n.start[0]!).toBe(2)                     // a corner: its row neighbour and the point across
    const inner = [...n.list.subarray(n.start[5]!, n.start[6]!)].sort((a, b) => a - b)
    expect(inner).toEqual([4, 6, N + 4, N + 5])
  })

  it('takes out a buckle one point wide and keeps the swing', () => {
    const indices = strip(), n = neighboursOf(indices, 2 * N)
    const offset = new Float32Array(6 * N), moving: number[] = []
    for (let k = 1; k < N; k++) {
      for (const v of [k, N + k]) { offset[3 * v + 2] = 0.002 * k; moving.push(v) } // swing: up to 4 cm at the free end, 0 at the held one
    }
    offset[3 * 10 + 2]! += 0.01                                                     // a 1 cm buckle
    smoothOffsets(offset, n, moving, 4, new Float32Array(offset.length))
    const ramp = (v: number) => 0.002 * (v % N)
    expect(Math.abs(offset[3 * 10 + 2]! - ramp(10))).toBeLessThan(0.003)            // the buckle is mostly gone
    expect(offset[3 * (N - 5) + 2]!).toBeGreaterThan(0.8 * ramp(N - 5))             // the swing stays
    expect(offset[3 * 0 + 2]).toBe(0)                                               // held points keep their place
  })
})
