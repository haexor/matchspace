import { describe, expect, it } from 'vitest'
import { keepOutside, surfaceGuard } from './cloth-guard'
import type { ClothMesh } from './cloth-world'

// A cone of fabric widening upwards (a shirt over a hip that bulges out above its hem): held at the top, free (3 cm) at the bottom.
const RING = 24, ROWS = 8, TOP = 1.0, HEM = 0.8

function cone(): ClothMesh {
  const positions: number[] = [], indices: number[] = [], max: number[] = []
  for (let r = 0; r < ROWS; r++) for (let k = 0; k < RING; k++) {
    const a = (2 * Math.PI * k) / RING, t = r / (ROWS - 1), radius = 0.18 - 0.04 * t
    positions.push(radius * Math.cos(a), TOP + (HEM - TOP) * t, radius * Math.sin(a))
    max.push(r >= ROWS - 3 ? 0.03 : 0)
  }
  for (let r = 0; r + 1 < ROWS; r++) for (let k = 0; k < RING; k++) {
    const a = r * RING + k, b = r * RING + ((k + 1) % RING), c = a + RING, d = b + RING
    indices.push(a, b, c, b, d, c)
  }
  const n = positions.length / 3
  return { positions: Float32Array.from(positions), indices: Uint32Array.from(indices), maxDistance: Float32Array.from(max),
    joints: new Uint16Array(4 * n), weights: new Float32Array(4 * n) }
}

const radial = (p: ArrayLike<number>, v: number) => Math.hypot(p[3 * v]!, p[3 * v + 2]!)

describe('the cloth kept outside its skinned surface', () => {
  const mesh = cone(), guard = surfaceGuard(mesh), hem = (ROWS - 2) * RING + 5  // a free point one row above the hem

  it('guards only the moving points, against triangles near them', () => {
    expect(guard.points.length).toBe(3 * RING)
    expect(guard.start[guard.points.length]).toBeGreaterThan(0)
  })

  it('lifts a point that rose along its own plane into the wider fabric above it back onto the surface', () => {
    const offset = new Float32Array(mesh.positions.length)
    offset[3 * hem + 1] = 0.025                                            // 2.5 cm up, straight: the fabric above is wider
    const before = radial(mesh.positions, hem)
    expect(keepOutside(guard, mesh.indices, mesh.positions, offset)).toBe(1)
    const shown = mesh.positions.map((x, i) => x + offset[i]!)
    expect(radial(shown, hem)).toBeGreaterThan(before + 0.003)              // pushed out to the wider fabric
  })

  it('leaves a point that swings outwards alone', () => {
    const offset = new Float32Array(mesh.positions.length)
    const x = mesh.positions[3 * hem]!, z = mesh.positions[3 * hem + 2]!, r = Math.hypot(x, z)
    offset[3 * hem] = (0.02 * x) / r; offset[3 * hem + 2] = (0.02 * z) / r
    const kept = offset.slice()
    expect(keepOutside(guard, mesh.indices, mesh.positions, offset)).toBe(0)
    expect(Array.from(offset)).toEqual(Array.from(kept))
  })
})
