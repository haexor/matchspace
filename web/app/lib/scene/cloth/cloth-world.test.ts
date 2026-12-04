import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { ClothWorld, MAX_DISTANCE_SLACK } from './cloth-world'
import type { ClothMesh } from './cloth-world'

// 025 research R1: the Jolt wrapper on a synthetic tube skinned to a pelvis (joint 0) and one thigh (joint 1), run in Node.
const RING = 24, ROWS = 12, R = 0.15, H = 0.3, HIP = [0.0, -0.05, 0.0]

function tube(maxDistance = 0.04): ClothMesh {
  const n = RING * ROWS
  const positions = new Float32Array(3 * n), joints = new Uint16Array(4 * n), weights = new Float32Array(4 * n), max = new Float32Array(n)
  for (let r = 0; r < ROWS; r++) for (let k = 0; k < RING; k++) {
    const v = r * RING + k, a = (2 * Math.PI * k) / RING, t = r / (ROWS - 1)
    positions.set([R * Math.cos(a), -H * t, R * Math.sin(a)], 3 * v)
    joints.set([0, 1, 0, 0], 4 * v)
    weights.set([1 - 0.6 * t * t, 0.6 * t * t, 0, 0], 4 * v)
    max[v] = maxDistance * t
  }
  const indices: number[] = []
  for (let r = 0; r + 1 < ROWS; r++) for (let k = 0; k < RING; k++) {
    const a = r * RING + k, b = r * RING + ((k + 1) % RING), c = a + RING, d = b + RING
    indices.push(a, c, b, b, c, d)
  }
  return { positions, indices: Uint32Array.from(indices), joints, weights, maxDistance: max }
}

/** Column-major 4×4: rotation about x by `angle` around HIP, then a translation by `move`. */
function joint(angle: number, move: number[] = [0, 0, 0]): number[] {
  const c = Math.cos(angle), s = Math.sin(angle), [, hy, hz] = HIP as [number, number, number]
  return [1, 0, 0, 0, 0, c, s, 0, 0, -s, c, 0, move[0]!, hy - (c * hy - s * hz) + move[1]!, hz - (s * hy + c * hz) + move[2]!, 1]
}
const IDENTITY = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]

function skinned(mesh: ClothMesh, matrices: number[][]): Float32Array {
  const out = new Float32Array(mesh.positions.length)
  for (let v = 0; v < mesh.positions.length / 3; v++) {
    const [x, y, z] = [mesh.positions[3 * v]!, mesh.positions[3 * v + 1]!, mesh.positions[3 * v + 2]!]
    for (let k = 0; k < 4; k++) {
      const w = mesh.weights[4 * v + k]!, m = matrices[mesh.joints[4 * v + k]!]!
      if (!w) continue
      for (let i = 0; i < 3; i++) out[3 * v + i]! += w * (m[i]! * x + m[4 + i]! * y + m[8 + i]! * z + m[12 + i]!)
    }
  }
  return out
}

function edgeRatios(mesh: ClothMesh, points: Float32Array): number[] {
  const out: number[] = [], len = (p: ArrayLike<number>, a: number, b: number) =>
    Math.hypot(p[3 * a]! - p[3 * b]!, p[3 * a + 1]! - p[3 * b + 1]!, p[3 * a + 2]! - p[3 * b + 2]!)
  for (let f = 0; f < mesh.indices.length; f += 3) for (let e = 0; e < 3; e++) {
    const a = mesh.indices[f + e]!, b = mesh.indices[f + ((e + 1) % 3)]!
    out.push(len(points, a, b) / len(mesh.positions, a, b))
  }
  return out
}

let world: ClothWorld
beforeAll(async () => { world = await ClothWorld.create() })
afterAll(() => world.dispose())

describe('cloth world (Jolt soft bodies with skinned constraints)', () => {
  it('a hard skin puts every point on its skinned place', () => {
    const mesh = tube(), body = world.addCloth(mesh)
    const matrices = [IDENTITY, joint(0.4, [1, 0, 2])]
    body.skin(Float32Array.from(matrices.flat()), true)
    const points = body.points(new Float32Array(mesh.positions.length)), expected = skinned(mesh, matrices)
    for (let i = 0; i < points.length; i++) expect(points[i]).toBeCloseTo(expected[i]!, 4)
    body.remove()
  })

  it('keeps every point within its maximum distance (and the engine slack), holds the zero-distance points and does not stretch', () => {
    const mesh = tube(), body = world.addCloth(mesh)
    let worst = 0, held = 0
    const ratios: number[] = []
    let z = 0
    for (let f = 0; f <= 90; f++) {
      z += Math.min(1, f / 9) * 3 / 30                                  // up to 3 m/s over 0.3 s, as a sprint start
      const matrices = [joint(0, [0, 0, z]), joint(0.6 * Math.sin(f / 5), [0, 0, z])]
      body.skin(Float32Array.from(matrices.flat()), f === 0)
      if (f) world.step(1 / 30)
      const points = body.points(new Float32Array(mesh.positions.length)), target = skinned(mesh, matrices)
      for (let v = 0; v < mesh.maxDistance.length; v++) {
        const d = Math.hypot(points[3 * v]! - target[3 * v]!, points[3 * v + 1]! - target[3 * v + 1]!, points[3 * v + 2]! - target[3 * v + 2]!)
        worst = Math.max(worst, d - mesh.maxDistance[v]!)
        if (mesh.maxDistance[v] === 0) held = Math.max(held, d)
      }
      if (f > 30) ratios.push(...edgeRatios(mesh, points))
    }
    expect(worst).toBeLessThan(MAX_DISTANCE_SLACK)
    expect(held).toBeLessThan(0.0005)
    ratios.sort((a, b) => a - b)
    expect(ratios[Math.floor(ratios.length * 0.05)]).toBeGreaterThan(0.85)
    expect(ratios[Math.floor(ratios.length * 0.95)]).toBeLessThan(1.2)
    body.remove()
  })

  it('lets the free points trail when the body stops', () => {
    const mesh = tube(), body = world.addCloth(mesh)
    let peak = 0
    for (let f = 0; f <= 60; f++) {
      const z = Math.min(f, 30) * 0.1                                   // 3 m/s, then a sudden stop at frame 30
      const matrices = [joint(0, [0, 0, z]), joint(0, [0, 0, z])]
      body.skin(Float32Array.from(matrices.flat()), f === 0)
      if (f) world.step(1 / 30)
      if (f > 30) {
        const points = body.points(new Float32Array(mesh.positions.length)), target = skinned(mesh, matrices)
        const v = mesh.maxDistance.length - 1
        peak = Math.max(peak, Math.abs(points[3 * v + 2]! - target[3 * v + 2]!))
      }
    }
    expect(peak).toBeGreaterThan(0.005)
    body.remove()
  })

  it('frees removed cloths once: a world can be emptied, disposed and made again', async () => {
    // the shared settings are reference counted; freeing them as well crashed the next world
    for (let round = 0; round < 2; round++) {
      const own = await ClothWorld.create()
      const cloths = [0, 1].map(() => own.addCloth(tube()))
      for (const c of cloths) c.skin(Float32Array.from([IDENTITY, joint(0.2)].flat()), true)
      own.step(1 / 30)
      for (const c of cloths) c.remove()
      expect(own.bodies()).toBe(0)
      own.dispose()
    }
  })

  it('keeps following the skin after standing still for a while', () => {
    const mesh = tube(), body = world.addCloth(mesh)
    const points = new Float32Array(mesh.positions.length)
    for (let f = 0; f < 90; f++) {
      const z = f < 60 ? 0 : (f - 59) * 0.1                                 // 2 s still, then away
      body.skin(Float32Array.from([joint(0, [0, 0, z]), joint(0, [0, 0, z])].flat()), f === 0)
      world.step(1 / 30)
    }
    body.points(points)
    expect(points[2]! - mesh.positions[2]!).toBeCloseTo(3.0, 2)               // a held point is where the skin put it
    body.remove()
  })

  it('removes its bodies again', () => {
    const before = world.bodies()
    const body = world.addCloth(tube())
    expect(world.bodies()).toBe(before + 1)
    body.remove()
    expect(world.bodies()).toBe(before)
  })
})
