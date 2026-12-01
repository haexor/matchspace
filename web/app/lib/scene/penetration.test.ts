import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { TARGET, TOLERANCE, buildGrid, centroids, combine, firstHit, inPart, incomplete, measureAlongNormal, restCover, summarise, trianglesNear, verdict } from './penetration'
import type { FrameRecord, Incomplete, Measure, TriangleGrid } from './penetration'

const REACH = { out: 0.08, in: 0.05 }
const COVER = { out: 0.06, in: 0.02 }

/** Closed sphere around the origin; `inward` reverses the winding (the inner wall of a garment with thickness faces the body). */
function sphere(radius: number, inward = false) {
  const g = new THREE.SphereGeometry(radius, 48, 32)
  const index = Array.from(g.index!.array)
  if (inward) for (let i = 0; i < index.length; i += 3) [index[i + 1], index[i + 2]] = [index[i + 2]!, index[i + 1]!]
  return { positions: Array.from(g.getAttribute('position').array), index }
}

/** A garment with thickness: inner wall at `inner`, outer wall at `outer` (one mesh, as the build's shells). */
function shellMesh(inner: number, outer: number) {
  const a = sphere(inner, true), b = sphere(outer)
  const offset = a.positions.length / 3
  return { positions: [...a.positions, ...b.positions], index: [...a.index, ...b.index.map((i) => i + offset)] }
}
const shell = (inner: number, outer: number): TriangleGrid => {
  const m = shellMesh(inner, outer)
  return buildGrid(m.positions, m.index, null, 0.02)
}

/** A body point on the sphere of radius r in direction (1, 0.3, 0.2), with the outward normal. */
const at = (r: number) => {
  const n = new THREE.Vector3(1, 0.3, 0.2).normalize()
  return { p: n.clone().multiplyScalar(r), n }
}

const depthOf = (g: TriangleGrid, r: number) => {
  const { p, n } = at(r)
  return measureAlongNormal(g, p, n, REACH)
}

describe('firstHit', () => {
  const g = buildGrid(sphere(0.12).positions, sphere(0.12).index, null, 0.02)

  it('meets the front of a closed mesh from outside and its back from inside', () => {
    const inside = firstHit(g, { x: 0, y: 0, z: 0 }, { x: 1, y: 0, z: 0 }, 1)!
    expect(inside.t).toBeCloseTo(0.12, 2)
    expect(inside.entering).toBe(false)
    const outside = firstHit(g, { x: 0.3, y: 0, z: 0 }, { x: -1, y: 0, z: 0 }, 1)!
    expect(outside.t).toBeCloseTo(0.18, 2)
    expect(outside.entering).toBe(true)
  })

  it('looks only as far as the reach and skips refused triangles', () => {
    expect(firstHit(g, { x: 0, y: 0, z: 0 }, { x: 1, y: 0, z: 0 }, 0.1)).toBeNull()
    expect(firstHit(g, { x: 0, y: 0, z: 0 }, { x: 1, y: 0, z: 0 }, 1, () => false)).toBeNull()
  })

  it('finds the nearest of several walls whatever the order of the cells', () => {
    const s = shell(0.12, 0.123)
    for (const d of [{ x: 1, y: 0, z: 0 }, { x: -1, y: 0, z: 0 }, { x: 0, y: 0.6, z: -0.8 }]) {
      const hit = firstHit(s, { x: 0, y: 0, z: 0 }, d, 1)!
      expect(hit.t).toBeGreaterThan(0.118)
      expect(hit.t).toBeLessThan(0.1205)
      expect(hit.entering).toBe(true) // the inner wall faces the body
    }
  })
})

describe('measureAlongNormal', () => {
  const garment = shell(0.12, 0.123)

  it('passes a sphere body inside a bigger sphere garment', () => {
    expect(depthOf(garment, 0.1)).toEqual({ status: 'under', depth: 0 })
  })

  it('counts a point within the fabric as hidden', () => {
    expect(depthOf(garment, 0.1215).status).toBe('inside')
  })

  it('measures a vertex 3 mm outside the garment as a violation, and tolerates 1 mm', () => {
    const three = depthOf(garment, 0.126)
    expect(three.status).toBe('outside')
    expect(three.depth).toBeCloseTo(0.003, 3)
    expect(three.depth).toBeGreaterThan(TOLERANCE)
    const one = depthOf(garment, 0.124)
    expect(one.status).toBe('outside')
    expect(one.depth).toBeLessThan(TOLERANCE)
  })

  it('does not measure a point the garment lies nowhere near', () => {
    expect(depthOf(garment, 0.3).status).toBe('unmeasured')
  })
})

describe('combine', () => {
  const m = (status: Measure['status'], depth = 0): Measure => ({ status, depth })

  it('hides a point any covering garment still lies over', () => {
    expect(combine([m('outside', 0.004), m('under')]).kind).toBe('hidden')
  })

  it('takes the smallest depth when the point is outside every garment', () => {
    expect(combine([m('outside', 0.006), m('unmeasured'), m('outside', 0.003)])).toEqual({ kind: 'outside', depth: 0.003, garment: 2 })
  })

  it('reports a point no garment was met for as unmeasured', () => {
    expect(combine([m('unmeasured')]).kind).toBe('unmeasured')
  })
})

describe('rest cover', () => {
  it('covers the body vertices whose normal ray meets the garment, and finds the garment part near them', () => {
    // body: a sphere of 0.1; garment: a cap over the upper half only (the triangles above y = 0.02)
    const body = sphere(0.1), full = sphere(0.12)
    const tris = full.index.length / 3
    const cap: number[] = []
    for (let t = 0; t < tris; t++) {
      if ([0, 1, 2].every((c) => full.positions[3 * full.index[3 * t + c]! + 1]! > 0.02)) cap.push(...full.index.slice(3 * t, 3 * t + 3))
    }
    const g = buildGrid(full.positions, cap, null, 0.02)
    const normals = body.positions.map((v) => v / 0.1)
    const all = Int32Array.from({ length: body.positions.length / 3 }, (_, i) => i)
    const { vertices, hits } = restCover(body.positions, normals, all, g, COVER)
    expect(vertices.length).toBeGreaterThan(0)
    for (const v of vertices) expect(body.positions[3 * v + 1]!).toBeGreaterThan(0.01)
    expect(hits.length).toBe(3 * vertices.length)
    const near = trianglesNear({ positions: full.positions, index: cap, centres: centroids(full.positions, cap) }, hits, 0.03)
    expect(near.length).toBeGreaterThan(0)
    expect(near.length).toBeLessThanOrEqual(cap.length / 3)
  })

  it('also covers a vertex that pokes through the garment at rest, which then violates in every pose', () => {
    const garment = shell(0.12, 0.123)
    const { p, n } = at(0.128) // 5 mm outside the outer wall at rest
    const cover = restCover(p.toArray(), n.toArray(), [0], garment, COVER)
    expect(cover.vertices).toHaveLength(1)
    expect(new THREE.Vector3().fromArray(cover.hits).length()).toBeCloseTo(0.123, 3) // the hit lies behind the vertex
    const rest = { ...shellMesh(0.12, 0.123), centres: [] as number[] }
    rest.centres = Array.from(centroids(rest.positions, rest.index))
    const m = measureAlongNormal(garment, p, n, REACH, (tri) => inPart(rest, tri, cover, 0, 0.06))
    expect(m.status).toBe('outside')
    expect(m.depth).toBeCloseTo(0.005, 3)
  })

  it('leaves a vertex beside the garment uncovered', () => {
    const { p, n } = at(0.2)
    expect(restCover(p.toArray(), n.toArray(), [0], shell(0.12, 0.123), COVER).vertices).toHaveLength(0)
  })
})

describe('inPart', () => {
  /** A sleeve along x from 0 to 0.1 m around a limb of radius 0.012: walls at 0.015 (inner, facing the limb) and 0.018 (outer). */
  function sleeve(keep: (centre: THREE.Vector3) => boolean = () => true) {
    const wall = (radius: number, inward: boolean) => {
      const g = new THREE.CylinderGeometry(radius, radius, 0.1, 32, 10, true).rotateZ(-Math.PI / 2).translate(0.05, 0, 0)
      const index = Array.from(g.index!.array)
      if (inward) for (let i = 0; i < index.length; i += 3) [index[i + 1], index[i + 2]] = [index[i + 2]!, index[i + 1]!]
      return { positions: Array.from(g.getAttribute('position').array), index }
    }
    const a = wall(0.015, true), b = wall(0.018, false)
    const positions = [...a.positions, ...b.positions]
    const all = [...a.index, ...b.index.map((i) => i + a.positions.length / 3)]
    const index: number[] = []
    const c = new THREE.Vector3()
    for (let t = 0; t < all.length; t += 3) {
      c.set(0, 0, 0)
      for (let k = 0; k < 3; k++) c.add(new THREE.Vector3().fromArray(positions, 3 * all[t + k]!))
      if (keep(c.divideScalar(3))) index.push(...all.slice(t, t + 3))
    }
    return { positions, index }
  }
  /** The underside of the limb at x, covered at rest where the sleeve is; normal straight down. */
  const vertex = (x: number) => ({ p: new THREE.Vector3(x, -0.012, 0), n: new THREE.Vector3(0, -1, 0) })

  function measured(posedSleeve: ReturnType<typeof sleeve>, x: number, near: boolean) {
    const rest = sleeve()
    const restGrid = buildGrid(rest.positions, rest.index, null, 0.02)
    const { p, n } = vertex(x)
    const cover = restCover(p.toArray(), n.toArray(), [0], restGrid, COVER)
    expect(cover.vertices).toHaveLength(1)
    const part = { ...posedSleeve, centres: centroids(posedSleeve.positions, posedSleeve.index) } // posed = rest here, less the slid part
    const g = buildGrid(posedSleeve.positions, posedSleeve.index, null, 0.02)
    return measureAlongNormal(g, p, n, REACH, near ? (tri) => inPart(part, tri, cover, 0, 0.06) : undefined)
  }

  it('takes the far wall of a sleeve for its outer side without it, and leaves the point unmeasured with it', () => {
    // posed: the underside of the sleeve has slid off beyond x = 0.06 (as at a cuff that slides along the forearm)
    const slid = sleeve((c) => c.x < 0.06 || c.y > 0)
    const naive = measured(slid, 0.08, false)
    expect(naive.status).toBe('outside')
    expect(naive.depth).toBeGreaterThan(0.025) // through the limb to the far wall
    expect(measured(slid, 0.08, true).status).toBe('unmeasured')
  })

  it('still measures a point that came through the near wall', () => {
    const through = measured(sleeve(), 0.05, true)
    expect(through.status).toBe('under')
    const { p, n } = vertex(0.05)
    p.y = -0.021 // 3 mm below the outer wall
    const rest = sleeve()
    const cover = restCover([0.05, -0.012, 0], n.toArray(), [0], buildGrid(rest.positions, rest.index, null, 0.02), COVER)
    const g = buildGrid(rest.positions, rest.index, null, 0.02)
    const part = { ...rest, centres: centroids(rest.positions, rest.index) }
    const m = measureAlongNormal(g, p, n, REACH, (tri) => inPart(part, tri, cover, 0, 0.06))
    expect(m.status).toBe('outside')
    expect(m.depth).toBeCloseTo(0.003, 3)
  })
})

describe('summarise', () => {
  const record = (frame: number, violating: number, depth: number | null, garment = 'Garment_shirt'): FrameRecord => ({
    frame, checked: 100, violating, unmeasured: 2, worst: depth === null ? null : { depth, garment, vertex: 7, bone: 'thigh_l' }, garments: violating ? [garment] : [],
  })

  it('turns frames into the share of frames with a violation, and finds the worst one', () => {
    const s = summarise([record(0, 0, null), record(5, 3, 0.004), record(10, 0, 0.001), record(15, 1, 0.006, 'Garment_shorts')])
    expect(s).toMatchObject({ frames: 4, violations: 2, share: 0.5, mostVertices: 3, unmeasured: 0.02 })
    expect(s.worst).toEqual({ depth: 0.006, frame: 15, garment: 'Garment_shorts', vertex: 7, bone: 'thigh_l' })
    expect(s.byGarment).toEqual({ Garment_shirt: 1, Garment_shorts: 1 })
  })

  it('has share 0 and no worst frame without frames', () => {
    expect(summarise([])).toMatchObject({ frames: 0, violations: 0, share: 0, worst: null })
  })

  const figure = (share: number, missing: Incomplete | null = null) => ({ share, incomplete: missing })

  it('passes when every figure stays below the target', () => {
    expect(verdict([figure(0), figure(TARGET - 1e-6)])).toBe('pass')
    expect(verdict([figure(0), figure(TARGET)])).toBe('fail')
  })

  it('is incomplete, not passed, when a figure was not fully checked or there is no figure', () => {
    expect(verdict([figure(0), figure(0, 'poseChunks')])).toBe('incomplete')
    expect(verdict([figure(TARGET), figure(0, 'noFrames')])).toBe('incomplete')
    expect(verdict([])).toBe('incomplete')
  })
})

describe('incomplete', () => {
  it('names failed pose chunks before a figure without checked frames', () => {
    expect(incomplete({ frames: 50, unloaded: 0, fitUncertain: false })).toBeNull()
    expect(incomplete({ frames: 40, unloaded: 10, fitUncertain: false })).toBe('poseChunks')
    expect(incomplete({ frames: 50, unloaded: 0, fitUncertain: true })).toBe('poseChunks')
    expect(incomplete({ frames: 0, unloaded: 50, fitUncertain: true })).toBe('poseChunks')
    // no pose in the data in any sampled frame: nothing failed to load, but nothing was checked either
    expect(incomplete({ frames: 0, unloaded: 0, fitUncertain: false })).toBe('noFrames')
  })
})
