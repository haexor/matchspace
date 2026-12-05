// The cloth kept outside its own skinned surface (025). The skinned kit lies over the shorts and the body (the garment checks hold it
// there); the moving fabric must not go under it. The engine's back stop only keeps each point in front of its own skinned place, so a hem
// lifted by its swing slid along that plane into the hip bulging out above it and the shorts came through the shirt (body capsules, rigid
// on their bones, fought the skinned fabric at the joints and threw it decimetres off). Here each moving point is tested against the
// skinned triangles near it (found once, at rest) and put back onto the surface where it went under it.
import { closestBary } from './cloth-binding'
import type { ClothMesh } from './cloth-world'

export interface SurfaceGuard {
  /** The guarded points, and per point (compressed rows) the triangles near it that face the same way. */
  points: Uint32Array
  start: Uint32Array
  triangles: Uint32Array
  /** +1 or -1: turns the triangles' winding normals outwards (away from the body). */
  outward: number
  /** The triangles any guarded point is tested against, and as scratch of keepOutside per triangle its outward unit normal and the
   *  normal's dot product with its first corner (its plane). */
  used: Uint32Array
  planes: Float64Array
}

/** m: below this depth under a triangle a point counts as under the surface there (a deeper one lies under another wall of the garment). */
const DEPTH = 0.03
/** m: a point less than this under a triangle's plane is not moved. A point of the cloth is a corner of the triangles around it and lies on
 *  their planes up to rounding; testing those against the triangle cost more than all the rest of the guard. */
const BELOW = 1e-6

const cross = (p: ArrayLike<number>, a: number, b: number, c: number, out: Float64Array) => {
  const ux = p[3 * b]! - p[3 * a]!, uy = p[3 * b + 1]! - p[3 * a + 1]!, uz = p[3 * b + 2]! - p[3 * a + 2]!
  const vx = p[3 * c]! - p[3 * a]!, vy = p[3 * c + 1]! - p[3 * a + 1]!, vz = p[3 * c + 2]! - p[3 * a + 2]!
  out[0] = uy * vz - uz * vy; out[1] = uz * vx - ux * vz; out[2] = ux * vy - uy * vx
  const l = Math.sqrt(out[0] * out[0] + out[1] * out[1] + out[2] * out[2]) || 1 // Math.hypot is several times slower
  out[0] /= l; out[1] /= l; out[2] /= l
  return out
}

/** The guard of a cloth mesh's moving points: the rest triangles within their maximum distance plus `margin` that face their way. */
export function surfaceGuard(mesh: ClothMesh, margin = 0.01): SurfaceGuard {
  const p = mesh.positions, idx = mesh.indices, count = p.length / 3, tris = idx.length / 3, n = new Float64Array(3)
  const normals = new Float64Array(3 * tris), centres = new Float64Array(3 * tris), pointNormals = new Float64Array(3 * count)
  let cx = 0, cy = 0, cz = 0
  for (let v = 0; v < count; v++) { cx += p[3 * v]!; cy += p[3 * v + 1]!; cz += p[3 * v + 2]! }
  cx /= count; cy /= count; cz /= count
  let facing = 0
  for (let t = 0; t < tris; t++) {
    const a = idx[3 * t]!, b = idx[3 * t + 1]!, c = idx[3 * t + 2]!
    cross(p, a, b, c, n)
    normals.set(n, 3 * t)
    for (let k = 0; k < 3; k++) centres[3 * t + k] = (p[3 * a + k]! + p[3 * b + k]! + p[3 * c + k]!) / 3
    facing += n[0]! * (centres[3 * t]! - cx) + n[1]! * (centres[3 * t + 1]! - cy) + n[2]! * (centres[3 * t + 2]! - cz)
    for (const v of [a, b, c]) for (let k = 0; k < 3; k++) pointNormals[3 * v + k]! += n[k]!
  }
  const points: number[] = [], start = [0], triangles: number[] = []
  for (let v = 0; v < count; v++) {
    const reach = mesh.maxDistance[v]!
    if (!(reach > 0)) continue
    const r = reach + margin, x = p[3 * v]!, y = p[3 * v + 1]!, z = p[3 * v + 2]!
    for (let t = 0; t < tris; t++) {
      const dx = centres[3 * t]! - x, dy = centres[3 * t + 1]! - y, dz = centres[3 * t + 2]! - z
      if (dx * dx + dy * dy + dz * dz > r * r) continue
      const same = normals[3 * t]! * pointNormals[3 * v]! + normals[3 * t + 1]! * pointNormals[3 * v + 1]! + normals[3 * t + 2]! * pointNormals[3 * v + 2]!
      if (same > 0) triangles.push(t)
    }
    points.push(v)
    start.push(triangles.length)
  }
  return { points: Uint32Array.from(points), start: Uint32Array.from(start), triangles: Uint32Array.from(triangles), outward: facing >= 0 ? 1 : -1,
    used: Uint32Array.from(new Set(triangles)), planes: new Float64Array(4 * tris) }
}

const w = new Float64Array(3), n = new Float64Array(3)

/**
 * Puts the guarded points whose shown place (`skinned` plus `offset`, three floats per point) lies under a near skinned triangle back
 * onto it, by changing their offset; returns how many were moved. A point can only be under a triangle within DEPTH of its plane, so the
 * plane is tested first (one dot product) and the closest point on the triangle is found only for the few that pass.
 */
export function keepOutside(guard: SurfaceGuard, indices: ArrayLike<number>, skinned: ArrayLike<number>, offset: Float32Array): number {
  const planes = guard.planes, s = guard.outward
  for (let u = 0; u < guard.used.length; u++) {
    const t = guard.used[u]!, a = indices[3 * t]!
    cross(skinned, a, indices[3 * t + 1]!, indices[3 * t + 2]!, n)
    planes[4 * t] = s * n[0]!; planes[4 * t + 1] = s * n[1]!; planes[4 * t + 2] = s * n[2]!
    planes[4 * t + 3] = planes[4 * t]! * skinned[3 * a]! + planes[4 * t + 1]! * skinned[3 * a + 1]! + planes[4 * t + 2]! * skinned[3 * a + 2]!
  }
  let moved = 0
  for (let k = 0; k < guard.points.length; k++) {
    const v = guard.points[k]!, o = 3 * v
    if (offset[o] === 0 && offset[o + 1] === 0 && offset[o + 2] === 0) continue
    let px = skinned[o]! + offset[o]!, py = skinned[o + 1]! + offset[o + 1]!, pz = skinned[o + 2]! + offset[o + 2]!
    let pushed = false
    for (let e = guard.start[k]!; e < guard.start[k + 1]!; e++) {
      const t = guard.triangles[e]!
      const plane = planes[4 * t]! * px + planes[4 * t + 1]! * py + planes[4 * t + 2]! * pz - planes[4 * t + 3]!
      if (!(plane < -BELOW && plane > -DEPTH)) continue // above the triangle's plane, or under another wall of the garment
      const a = indices[3 * t]!, b = indices[3 * t + 1]!, c = indices[3 * t + 2]!
      closestBary(px, py, pz, skinned[3 * a]!, skinned[3 * a + 1]!, skinned[3 * a + 2]!, skinned[3 * b]!, skinned[3 * b + 1]!, skinned[3 * b + 2]!,
        skinned[3 * c]!, skinned[3 * c + 1]!, skinned[3 * c + 2]!, w)
      if (w[0]! < 1e-4 || w[1]! < 1e-4 || w[2]! < 1e-4) continue // beside the triangle, not under it
      const qx = w[0]! * skinned[3 * a]! + w[1]! * skinned[3 * b]! + w[2]! * skinned[3 * c]!
      const qy = w[0]! * skinned[3 * a + 1]! + w[1]! * skinned[3 * b + 1]! + w[2]! * skinned[3 * c + 1]!
      const qz = w[0]! * skinned[3 * a + 2]! + w[1]! * skinned[3 * b + 2]! + w[2]! * skinned[3 * c + 2]!
      const d = (px - qx) * planes[4 * t]! + (py - qy) * planes[4 * t + 1]! + (pz - qz) * planes[4 * t + 2]!
      if (d < 0 && d > -DEPTH) { px = qx; py = qy; pz = qz; pushed = true }
    }
    if (pushed) {
      offset[o] = px - skinned[o]!; offset[o + 1] = py - skinned[o + 1]!; offset[o + 2] = pz - skinned[o + 2]!
      moved++
    }
  }
  return moved
}
