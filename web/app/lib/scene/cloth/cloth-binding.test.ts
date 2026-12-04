import { describe, expect, it } from 'vitest'
import { bindVertices, clothNormals } from './cloth-binding'
import type { RestCloth } from './cloth-binding'

// 025 research R2, R3: render vertices bound to a coarse cloth tube (y up, open at both ends).
function tube(radius: number, top: number, bottom: number, rows = 8, ring = 24): RestCloth {
  const positions: number[] = [], indices: number[] = []
  for (let r = 0; r < rows; r++) for (let k = 0; k < ring; k++) {
    const a = (2 * Math.PI * k) / ring
    positions.push(radius * Math.cos(a), top + ((bottom - top) * r) / (rows - 1), radius * Math.sin(a))
  }
  for (let r = 0; r + 1 < rows; r++) for (let k = 0; k < ring; k++) {
    const a = r * ring + k, b = r * ring + ((k + 1) % ring), c = a + ring, d = b + ring
    indices.push(a, b, c, b, d, c)
  }
  return { positions: Float32Array.from(positions), indices: Uint32Array.from(indices) }
}

/** Fine render vertices on a cylinder of `radius`, between the heights. */
function cylinder(radius: number, top: number, bottom: number, rows = 15, ring = 50): Float32Array {
  const positions: number[] = []
  for (let r = 0; r < rows; r++) for (let k = 0; k < ring; k++) {
    const a = (2 * Math.PI * (k + 0.37)) / ring
    positions.push(radius * Math.cos(a), top + ((bottom - top) * r) / (rows - 1), radius * Math.sin(a))
  }
  return Float32Array.from(positions)
}

describe('binding render vertices to a cloth mesh', () => {
  const cloth = tube(0.15, 1.2, 0.8), render = cylinder(0.152, 1.18, 0.82)
  const binding = bindVertices(render, cloth)

  it('takes the nearest triangle: its weights give the vertex back up to the gap between the meshes', () => {
    let worst = 0
    for (let v = 0; v < render.length / 3; v++) {
      const w = [0, 1, 2].map((k) => binding.bary[3 * v + k]!)
      expect(w.reduce((a, b) => a + b, 0)).toBeCloseTo(1, 5)
      expect(Math.min(...w)).toBeGreaterThanOrEqual(0)
      const at = [0, 1, 2].map((c) => w.reduce((s, x, k) => s + x * cloth.positions[3 * binding.corners[3 * v + k]! + c]!, 0))
      worst = Math.max(worst, Math.hypot(at[0]! - render[3 * v]!, at[1]! - render[3 * v + 1]!, at[2]! - render[3 * v + 2]!))
    }
    expect(worst).toBeLessThan(0.005)                                     // 2 mm gap plus the chord of the coarse ring
  })

  it('binds equal points (a kit sheet repeats them per triangle) alike', () => {
    const twice = new Float32Array([...render.subarray(0, 30), ...render.subarray(0, 30)])
    const b = bindVertices(twice, cloth)
    expect(Array.from(b.corners.subarray(0, 30))).toEqual(Array.from(b.corners.subarray(30, 60)))
    expect(Array.from(b.bary.subarray(0, 30))).toEqual(Array.from(b.bary.subarray(30, 60)))
  })
})

describe('cloth normals', () => {
  it('have unit length and lie along the tube\'s radius', () => {
    const cloth = tube(0.15, 1.2, 0.8), n = clothNormals(cloth.positions, cloth.indices, new Float32Array(cloth.positions.length))
    for (let v = 0; v < n.length / 3; v++) {
      const x = cloth.positions[3 * v]!, z = cloth.positions[3 * v + 2]!
      expect(Math.hypot(n[3 * v]!, n[3 * v + 1]!, n[3 * v + 2]!)).toBeCloseTo(1, 5)
      expect(Math.abs((n[3 * v]! * x + n[3 * v + 2]! * z) / 0.15)).toBeGreaterThan(0.6) // inwards or outwards: the winding decides
    }
  })
})
