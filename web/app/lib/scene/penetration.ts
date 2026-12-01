// Pure geometry of the garment penetration check (feature 017, FR-011 and SC-004, task T032; figure-check.ts runs it on the posed figures):
// short rays along the body normal against the triangles of one garment, held in a hashed uniform grid, and the aggregation of the checked
// frames into a share per figure.
//
// Why rays and not the nearest point of the garment: FR-011 measures "along the body normal", which is exactly what a ray along the normal
// answers, and the rays are a few centimetres long, so the grid visits only a handful of cells per ray. A nearest-point query would also
// report a body point beside a hem as "outside" although no fabric lies over it.

/** Body further outside the garment surface than this (m, along the body normal) is a violation (FR-011). */
export const TOLERANCE = 0.002
/** Highest share of checked frames per figure with a violation (SC-004: fewer than 1 %). */
export const TARGET = 0.01

export interface Vec3 {
  x: number
  y: number
  z: number
}

/** Triangles of one garment in a uniform grid. `positions`: xyz per vertex; `index`: three vertices per triangle, null for vertices in triangle order. */
export interface TriangleGrid {
  positions: ArrayLike<number>
  index: ArrayLike<number> | null
  cell: number
  cells: Map<number, number[]>
  /** Per triangle: the last ray that tested it (each ray tests a triangle once, although it may lie in several cells). */
  stamp: Int32Array
  ray: number
}

export interface Hit {
  /** Distance along the ray (the direction is a unit vector). */
  t: number
  tri: number
  /** The ray goes into the garment here: it meets the front of the triangle (counter-clockwise as seen from the ray's origin side). */
  entering: boolean
}

/** Cell key; coordinates wrap every 1024 cells (20 m at 2 cm), far beyond one figure: a wrapped neighbour only adds candidates to test. */
const key = (x: number, y: number, z: number) => (x & 1023) | ((y & 1023) << 10) | ((z & 1023) << 20)

export const corner = (g: Pick<TriangleGrid, 'index'>, tri: number, k: number): number => (g.index ? g.index[3 * tri + k]! : 3 * tri + k)

/** Number of triangles of a mesh. */
export const triangleCount = (positions: ArrayLike<number>, index: ArrayLike<number> | null): number => (index ? index.length : positions.length / 3) / 3

/** The grid of `triangles` (all triangles when null) with cubic cells of edge `cell` (m). */
export function buildGrid(positions: ArrayLike<number>, index: ArrayLike<number> | null, triangles: ArrayLike<number> | null, cell: number): TriangleGrid {
  const count = triangleCount(positions, index)
  const g: TriangleGrid = { positions, index, cell, cells: new Map(), stamp: new Int32Array(count).fill(-1), ray: 0 }
  const n = triangles ? triangles.length : count
  for (let k = 0; k < n; k++) {
    const tri = triangles ? triangles[k]! : k
    let x0 = Infinity, y0 = Infinity, z0 = Infinity, x1 = -Infinity, y1 = -Infinity, z1 = -Infinity
    for (let c = 0; c < 3; c++) {
      const v = 3 * corner(g, tri, c)
      const x = positions[v]!, y = positions[v + 1]!, z = positions[v + 2]!
      x0 = Math.min(x0, x); y0 = Math.min(y0, y); z0 = Math.min(z0, z)
      x1 = Math.max(x1, x); y1 = Math.max(y1, y); z1 = Math.max(z1, z)
    }
    for (let ix = Math.floor(x0 / cell); ix <= Math.floor(x1 / cell); ix++) {
      for (let iy = Math.floor(y0 / cell); iy <= Math.floor(y1 / cell); iy++) {
        for (let iz = Math.floor(z0 / cell); iz <= Math.floor(z1 / cell); iz++) {
          const k2 = key(ix, iy, iz)
          const list = g.cells.get(k2)
          if (list) list.push(tri); else g.cells.set(k2, [tri])
        }
      }
    }
  }
  return g
}

/**
 * Distance along the ray (o, d) to triangle `tri` (Möller–Trumbore, both sides), or -1. `side` receives +1 when the ray meets the
 * triangle's front (counter-clockwise from the ray's origin, the ray goes into a closed mesh), -1 when it meets its back.
 */
function rayTriangle(g: TriangleGrid, tri: number, ox: number, oy: number, oz: number, dx: number, dy: number, dz: number, side: { s: number }): number {
  const p = g.positions
  const a = 3 * corner(g, tri, 0), b = 3 * corner(g, tri, 1), c = 3 * corner(g, tri, 2)
  const e1x = p[b]! - p[a]!, e1y = p[b + 1]! - p[a + 1]!, e1z = p[b + 2]! - p[a + 2]!
  const e2x = p[c]! - p[a]!, e2y = p[c + 1]! - p[a + 1]!, e2z = p[c + 2]! - p[a + 2]!
  const px = dy * e2z - dz * e2y, py = dz * e2x - dx * e2z, pz = dx * e2y - dy * e2x
  const det = e1x * px + e1y * py + e1z * pz
  if (Math.abs(det) < 1e-14) return -1
  const inv = 1 / det
  const tx = ox - p[a]!, ty = oy - p[a + 1]!, tz = oz - p[a + 2]!
  const u = (tx * px + ty * py + tz * pz) * inv
  if (u < 0 || u > 1) return -1
  const qx = ty * e1z - tz * e1y, qy = tz * e1x - tx * e1z, qz = tx * e1y - ty * e1x
  const v = (dx * qx + dy * qy + dz * qz) * inv
  if (v < 0 || u + v > 1) return -1
  const t = (e2x * qx + e2y * qy + e2z * qz) * inv
  // det = -d·(e1 × e2): positive where the ray runs against the triangle's normal, into the front face
  side.s = det > 0 ? 1 : -1
  return t
}

const side = { s: 0 }

/**
 * First triangle the ray from `o` along the unit vector `d` meets within `reach` (m), skipping triangles `accept` refuses; null when none.
 * Walks the grid cells along the ray (Amanatides–Woo) and stops once the nearest hit lies before the current cell's exit.
 */
export function firstHit(g: TriangleGrid, o: Vec3, d: Vec3, reach: number, accept?: (tri: number) => boolean): Hit | null {
  const h = g.cell
  const ray = ++g.ray
  let ix = Math.floor(o.x / h), iy = Math.floor(o.y / h), iz = Math.floor(o.z / h)
  const sx = Math.sign(d.x), sy = Math.sign(d.y), sz = Math.sign(d.z)
  const next = (i: number, s: number, o: number, d: number) => (s === 0 ? Infinity : ((i + (s > 0 ? 1 : 0)) * h - o) / d)
  let tx = next(ix, sx, o.x, d.x), ty = next(iy, sy, o.y, d.y), tz = next(iz, sz, o.z, d.z)
  const dtx = sx === 0 ? Infinity : h / Math.abs(d.x), dty = sy === 0 ? Infinity : h / Math.abs(d.y), dtz = sz === 0 ? Infinity : h / Math.abs(d.z)
  let best: Hit | null = null
  for (;;) {
    const list = g.cells.get(key(ix, iy, iz))
    if (list) {
      for (const tri of list) {
        if (g.stamp[tri] === ray) continue
        g.stamp[tri] = ray
        const t = rayTriangle(g, tri, o.x, o.y, o.z, d.x, d.y, d.z, side)
        if (t < 0 || t > reach || (best && t >= best.t)) continue
        if (accept && !accept(tri)) continue
        best = { t, tri, entering: side.s > 0 }
      }
    }
    const exit = Math.min(tx, ty, tz)
    if ((best && best.t <= exit) || exit > reach) return best
    if (tx === exit) { ix += sx; tx += dtx } else if (ty === exit) { iy += sy; ty += dty } else { iz += sz; tz += dtz }
  }
}

/**
 * Where a body point lies against one garment, along its normal: `under` (the ray outwards enters the garment first), `inside` (it leaves
 * the garment first: the point is within the fabric), `outside` (nothing outwards, but the ray inwards meets the garment's outer side
 * after `depth` m), `unmeasured` (the garment is met in neither direction within reach).
 */
export type Status = 'under' | 'inside' | 'outside' | 'unmeasured'

export interface Measure {
  status: Status
  /** m outside the garment surface; 0 unless `outside`. */
  depth: number
}

export interface Reach {
  /** How far outwards the garment counts as lying over the point (m). */
  out: number
  /** How far outside the garment a point is still measured (m). */
  in: number
}

const back = { x: 0, y: 0, z: 0 }

/** Measures a body point `p` with unit normal `n` against one garment (see Status). */
export function measureAlongNormal(g: TriangleGrid, p: Vec3, n: Vec3, reach: Reach, accept?: (tri: number) => boolean): Measure {
  const out = firstHit(g, p, n, reach.out, accept)
  if (out) return { status: out.entering ? 'under' : 'inside', depth: 0 }
  back.x = -n.x; back.y = -n.y; back.z = -n.z
  const inward = firstHit(g, p, back, reach.in, accept)
  if (inward && inward.entering) return { status: 'outside', depth: inward.t }
  return { status: 'unmeasured', depth: 0 }
}

export interface Verdict {
  /** hidden: under or inside at least one garment that covers the point; outside: outside all of them where measured. */
  kind: 'hidden' | 'outside' | 'unmeasured'
  depth: number
  /** Index into the measures of the garment the depth was measured against (the nearest surface), -1 otherwise. */
  garment: number
}

/**
 * One body point against every garment that covers it at rest: hidden when any of them still lies over it (a point through the base layer
 * but under the shirt does not show); otherwise outside by the smallest measured depth (the outermost layer it shows through).
 */
export function combine(measures: readonly Measure[]): Verdict {
  let depth = Infinity, garment = -1
  for (const [i, m] of measures.entries()) {
    if (m.status === 'under' || m.status === 'inside') return { kind: 'hidden', depth: 0, garment: -1 }
    if (m.status === 'outside' && m.depth < depth) { depth = m.depth; garment = i }
  }
  return garment < 0 ? { kind: 'unmeasured', depth: 0, garment: -1 } : { kind: 'outside', depth, garment }
}

/** Body vertices covered by a garment in the rest pose (restCover). */
export interface RestCover {
  vertices: Int32Array
  /**
   * Per covered vertex (xyz each): where its ray met the garment, its unit rest normal, and the deeper of the vertex and the hit point (the
   * vertex itself, or the hit point when the vertex already pokes through the garment at rest; inPart's back plane passes through it).
   */
  hits: Float32Array
  normals: Float32Array
  floors: Float32Array
}

/**
 * Body vertices covered by a garment in the rest pose: the ray outwards along the vertex normal meets the garment within `reach.out` (m),
 * or the vertex already pokes through it there: the ray inwards meets the garment's outer side within `reach.in` (a vertex beside a hem
 * meets nothing inwards, the garment lies above or below it). `bodyPositions`, `bodyNormals`: xyz per vertex in the garment's space;
 * `vertices`: the body vertices to test (those of drawn triangles).
 */
export function restCover(bodyPositions: ArrayLike<number>, bodyNormals: ArrayLike<number>, vertices: ArrayLike<number>, g: TriangleGrid,
  reach: Reach): RestCover {
  const covered: number[] = [], hits: number[] = [], normals: number[] = [], floors: number[] = []
  const p = { x: 0, y: 0, z: 0 }, n = { x: 0, y: 0, z: 0 }, back = { x: 0, y: 0, z: 0 }
  for (let k = 0; k < vertices.length; k++) {
    const v = vertices[k]!
    p.x = bodyPositions[3 * v]!; p.y = bodyPositions[3 * v + 1]!; p.z = bodyPositions[3 * v + 2]!
    n.x = bodyNormals[3 * v]!; n.y = bodyNormals[3 * v + 1]!; n.z = bodyNormals[3 * v + 2]!
    const length = Math.hypot(n.x, n.y, n.z)
    if (length < 1e-9) continue
    n.x /= length; n.y /= length; n.z /= length
    let t = firstHit(g, p, n, reach.out)?.t ?? null
    if (t === null) {
      back.x = -n.x; back.y = -n.y; back.z = -n.z
      const inward = firstHit(g, p, back, reach.in)
      if (inward?.entering) t = -inward.t
    }
    if (t === null) continue
    covered.push(v)
    hits.push(p.x + t * n.x, p.y + t * n.y, p.z + t * n.z)
    normals.push(n.x, n.y, n.z)
    const floor = Math.min(t, 0)
    floors.push(p.x + floor * n.x, p.y + floor * n.y, p.z + floor * n.z)
  }
  return { vertices: Int32Array.from(covered), hits: Float32Array.from(hits), normals: Float32Array.from(normals), floors: Float32Array.from(floors) }
}

/** A garment in the rest pose: its vertices (xyz each), triangles (null: vertices in triangle order) and triangle centres (centroids). */
export interface RestGarment {
  positions: ArrayLike<number>
  index: ArrayLike<number> | null
  centres: ArrayLike<number>
}

/** m: a garment triangle wholly further than this behind a covered vertex at rest (behind its floor, RestCover) is not over it (inPart). */
export const PART_SLACK = 0.003

/**
 * Whether garment triangle `tri` belongs to the part that covered body vertex `k` of `cover` at rest: its centre or a corner lies within
 * `radius` of the rest hit point, and not all of it lies more than PART_SLACK behind the vertex (or behind the hit point where the vertex
 * already poked through), along the vertex's rest normal. The second condition keeps out what lies inside the body at rest: the far wall
 * of a sleeve or trouser leg (seen from a vertex that slipped past a cuff, its inner wall would look like the garment's outer side, a limb's
 * thickness away) and parts of a garment sunk into the body, such as the lining of the modelled boot at its opening.
 */
export function inPart(rest: RestGarment, tri: number, cover: Pick<RestCover, 'hits' | 'normals' | 'floors'>, k: number, radius: number): boolean {
  const h = cover.hits, n = cover.normals, f = cover.floors, i = 3 * k, p = rest.positions, r2 = radius * radius
  const c = rest.centres
  let near = (c[3 * tri]! - h[i]!) ** 2 + (c[3 * tri + 1]! - h[i + 1]!) ** 2 + (c[3 * tri + 2]! - h[i + 2]!) ** 2 <= r2
  let front = false
  for (let a = 0; a < 3; a++) {
    const v = 3 * corner(rest, tri, a)
    if (!near) near = (p[v]! - h[i]!) ** 2 + (p[v + 1]! - h[i + 1]!) ** 2 + (p[v + 2]! - h[i + 2]!) ** 2 <= r2
    if (!front) front = (p[v]! - f[i]!) * n[i]! + (p[v + 1]! - f[i + 1]!) * n[i + 1]! + (p[v + 2]! - f[i + 2]!) * n[i + 2]! > -PART_SLACK
  }
  return near && front
}

/** Centre of every triangle (xyz each). */
export function centroids(positions: ArrayLike<number>, index: ArrayLike<number> | null): Float32Array {
  const count = triangleCount(positions, index)
  const out = new Float32Array(3 * count), g = { index }
  for (let tri = 0; tri < count; tri++) {
    for (let c = 0; c < 3; c++) {
      const v = 3 * corner(g, tri, c)
      for (let a = 0; a < 3; a++) out[3 * tri + a]! += positions[v + a]! / 3
    }
  }
  return out
}

/** Triangles whose centre or a corner lies within `radius` of any of `points` (xyz each): the part of a garment the covered body can meet. */
export function trianglesNear(rest: RestGarment, points: Float32Array, radius: number): Int32Array {
  const cells = new Map<number, number[]>()
  for (let i = 0; i < points.length; i += 3) {
    const k = key(Math.floor(points[i]! / radius), Math.floor(points[i + 1]! / radius), Math.floor(points[i + 2]! / radius))
    const list = cells.get(k)
    if (list) list.push(i); else cells.set(k, [i])
  }
  const r2 = radius * radius
  const close = (x: number, y: number, z: number) => {
    const cx = Math.floor(x / radius), cy = Math.floor(y / radius), cz = Math.floor(z / radius)
    for (let a = -1; a <= 1; a++) {
      for (let b = -1; b <= 1; b++) {
        for (let c = -1; c <= 1; c++) {
          for (const i of cells.get(key(cx + a, cy + b, cz + c)) ?? []) {
            if ((points[i]! - x) ** 2 + (points[i + 1]! - y) ** 2 + (points[i + 2]! - z) ** 2 <= r2) return true
          }
        }
      }
    }
    return false
  }
  const near: number[] = [], c = rest.centres, p = rest.positions
  for (let tri = 0; 3 * tri < c.length; tri++) {
    let found = close(c[3 * tri]!, c[3 * tri + 1]!, c[3 * tri + 2]!)
    for (let a = 0; a < 3 && !found; a++) {
      const v = 3 * corner(rest, tri, a)
      found = close(p[v]!, p[v + 1]!, p[v + 2]!)
    }
    if (found) near.push(tri)
  }
  return Int32Array.from(near)
}

/** One checked frame of one figure. */
export interface FrameRecord {
  frame: number
  /** Covered body vertices measured. */
  checked: number
  /** Of them more than the tolerance outside every garment that covers them. */
  violating: number
  /** Of them met by none of their garments within reach. */
  unmeasured: number
  /** Largest outside depth of the frame (m; also below the tolerance), with its garment, the body vertex and its bone; null when none is outside. */
  worst: { depth: number, garment: string, vertex: number, bone: string } | null
  /** Garments with at least one violating vertex in this frame. */
  garments: string[]
}

export interface FigureSummary {
  /** Checked frames (the figure was posed in them). */
  frames: number
  /** Frames with at least one violating vertex. */
  violations: number
  share: number
  /** Largest outside depth over all frames (m), its frame, garment, body vertex and bone; null when the body never came outside. */
  worst: { depth: number, frame: number, garment: string, vertex: number, bone: string } | null
  /** Most violating vertices in one frame. */
  mostVertices: number
  /** Violating frames per garment. */
  byGarment: Record<string, number>
  /** Share of vertex measurements in which no garment was met (a figure where the check sees little). */
  unmeasured: number
}

/** The frames of one figure summed up: share of frames with a violation, the worst depth and where it was. */
export function summarise(records: readonly FrameRecord[]): FigureSummary {
  let violations = 0, checked = 0, unmeasured = 0, mostVertices = 0
  let worst: FigureSummary['worst'] = null
  const byGarment: Record<string, number> = {}
  for (const r of records) {
    if (r.violating > 0) violations++
    checked += r.checked
    unmeasured += r.unmeasured
    mostVertices = Math.max(mostVertices, r.violating)
    for (const name of r.garments) byGarment[name] = (byGarment[name] ?? 0) + 1
    if (r.worst && (!worst || r.worst.depth > worst.depth)) worst = { ...r.worst, frame: r.frame }
  }
  return { frames: records.length, violations, share: records.length ? violations / records.length : 0, worst, mostVertices, byGarment,
    unmeasured: checked ? unmeasured / checked : 0 }
}

/**
 * Why a figure was not fully checked: 'poseChunks' when a pose chunk that its sampled frames or its fit frame needed could not be loaded
 * (the frames in it were not checked, or the figure may have been fitted on a later frame than the viewer's); 'noFrames' when the data has no
 * pose for the player in any sampled frame, so nothing was checked.
 */
export type Incomplete = 'poseChunks' | 'noFrames'

export interface Coverage {
  /** Checked frames. */
  frames: number
  /** Sampled frames whose pose chunk could not be loaded. */
  unloaded: number
  /** A pose chunk before the figure's first posed frame could not be loaded. */
  fitUncertain: boolean
}

export function incomplete(c: Coverage): Incomplete | null {
  if (c.unloaded > 0 || c.fitUncertain) return 'poseChunks'
  return c.frames === 0 ? 'noFrames' : null
}

export type CheckVerdict = 'pass' | 'fail' | 'incomplete'

/**
 * SC-004 over all figures: 'incomplete' when there is none or any of them was not fully checked (whatever the others show: the run has to be
 * repeated), otherwise 'pass' when every figure stays below the target share, 'fail' when one reaches it.
 */
export function verdict(figures: readonly { share: number, incomplete: Incomplete | null }[], target = TARGET): CheckVerdict {
  if (figures.length === 0 || figures.some((f) => f.incomplete !== null)) return 'incomplete'
  return figures.every((f) => f.share < target) ? 'pass' : 'fail'
}
