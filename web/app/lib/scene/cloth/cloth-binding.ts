// Render garment ↔ cloth mesh (025 research R2, R3). Every render vertex is bound once, at rest, to the nearest triangle of the garment's
// coarse cloth mesh: its three points and barycentric weights there. The shader adds the cloth's offset from its skinned place, weighted
// from those three points, to the skinned render vertex (cloth-material.ts); with the cloth at its skinned place the kit is exactly the
// bound one, whatever the binding.
import * as THREE from 'three'

/** A garment's binding to its cloth mesh: per render vertex three cloth point indices and their weights. */
export interface Binding {
  corners: Uint32Array
  bary: Float32Array
}

/** A cloth mesh at rest, in the figure's rest space. */
export interface RestCloth {
  positions: Float32Array
  indices: Uint32Array
}

/** Area-weighted point normals of a triangle mesh into `out`. */
export function clothNormals(points: ArrayLike<number>, indices: ArrayLike<number>, out: Float32Array): Float32Array {
  out.fill(0)
  for (let f = 0; f < indices.length; f += 3) {
    const a = 3 * indices[f]!, b = 3 * indices[f + 1]!, c = 3 * indices[f + 2]!
    const ux = points[b]! - points[a]!, uy = points[b + 1]! - points[a + 1]!, uz = points[b + 2]! - points[a + 2]!
    const vx = points[c]! - points[a]!, vy = points[c + 1]! - points[a + 1]!, vz = points[c + 2]! - points[a + 2]!
    const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx
    out[a] += nx; out[a + 1] += ny; out[a + 2] += nz
    out[b] += nx; out[b + 1] += ny; out[b + 2] += nz
    out[c] += nx; out[c + 1] += ny; out[c + 2] += nz
  }
  for (let p = 0; p < out.length; p += 3) {
    const l = Math.sqrt(out[p]! * out[p]! + out[p + 1]! * out[p + 1]! + out[p + 2]! * out[p + 2]!) || 1 // Math.hypot is several times slower
    out[p] /= l; out[p + 1] /= l; out[p + 2] /= l
  }
  return out
}

/** Closest point of triangle (a, b, c) to p as barycentric weights into `out` (Ericson, Real-Time Collision Detection 5.1.5); returns the
 *  squared distance. Plain numbers: it runs for every render vertex against the triangles near it. */
export function closestBary(px: number, py: number, pz: number, ax: number, ay: number, az: number, bx: number, by: number, bz: number,
  cx: number, cy: number, cz: number, out: Float64Array): number {
  const abx = bx - ax, aby = by - ay, abz = bz - az, acx = cx - ax, acy = cy - ay, acz = cz - az
  const apx = px - ax, apy = py - ay, apz = pz - az
  const d1 = abx * apx + aby * apy + abz * apz, d2 = acx * apx + acy * apy + acz * apz
  let u: number, v: number, w: number
  if (d1 <= 0 && d2 <= 0) { u = 1; v = 0; w = 0 } else {
    const bpx = px - bx, bpy = py - by, bpz = pz - bz
    const d3 = abx * bpx + aby * bpy + abz * bpz, d4 = acx * bpx + acy * bpy + acz * bpz
    const cpx = px - cx, cpy = py - cy, cpz = pz - cz
    const d5 = abx * cpx + aby * cpy + abz * cpz, d6 = acx * cpx + acy * cpy + acz * cpz
    const vc = d1 * d4 - d3 * d2, vb = d5 * d2 - d1 * d6, va = d3 * d6 - d5 * d4
    if (d3 >= 0 && d4 <= d3) { u = 0; v = 1; w = 0 } else if (vc <= 0 && d1 >= 0 && d3 <= 0) {
      v = d1 / (d1 - d3); u = 1 - v; w = 0
    } else if (d6 >= 0 && d5 <= d6) { u = 0; v = 0; w = 1 } else if (vb <= 0 && d2 >= 0 && d6 <= 0) {
      w = d2 / (d2 - d6); u = 1 - w; v = 0
    } else if (va <= 0 && d4 - d3 >= 0 && d5 - d6 >= 0) {
      w = (d4 - d3) / (d4 - d3 + (d5 - d6)); v = 1 - w; u = 0
    } else {
      const denom = 1 / (va + vb + vc)
      v = vb * denom; w = vc * denom; u = 1 - v - w
    }
  }
  out[0] = u; out[1] = v; out[2] = w
  const qx = u * ax + v * bx + w * cx - px, qy = u * ay + v * by + w * cy - py, qz = u * az + v * bz + w * cz - pz
  return qx * qx + qy * qy + qz * qz
}

const CELL = 0.03
const cellKey = (x: number, y: number, z: number) => (x & 1023) | ((y & 1023) << 10) | ((z & 1023) << 20)

/** Triangles of a cloth mesh in a uniform grid of CELL. */
function triangleGrid(cloth: RestCloth): Map<number, number[]> {
  const cells = new Map<number, number[]>(), p = cloth.positions, idx = cloth.indices
  for (let t = 0; t < idx.length / 3; t++) {
    const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity]
    for (let k = 0; k < 3; k++) for (let d = 0; d < 3; d++) {
      const v = p[3 * idx[3 * t + k]! + d]!
      lo[d] = Math.min(lo[d]!, v); hi[d] = Math.max(hi[d]!, v)
    }
    for (let x = Math.floor(lo[0]! / CELL); x <= Math.floor(hi[0]! / CELL); x++) {
      for (let y = Math.floor(lo[1]! / CELL); y <= Math.floor(hi[1]! / CELL); y++) {
        for (let z = Math.floor(lo[2]! / CELL); z <= Math.floor(hi[2]! / CELL); z++) {
          const key = cellKey(x, y, z), list = cells.get(key)
          if (list) list.push(t); else cells.set(key, [t])
        }
      }
    }
  }
  return cells
}

/** Binds render vertices (rest positions, three floats each, in the cloth's rest space) to the nearest triangle of the cloth mesh. */
export function bindVertices(positions: ArrayLike<number>, cloth: RestCloth): Binding {
  // a kit sheet's geometry is not indexed: each point comes once per triangle; equal ones are bound once and copied
  const count = positions.length / 3, seen = new Map<string, number>(), first = new Int32Array(count)
  for (let v = 0; v < count; v++) {
    const key = `${positions[3 * v]},${positions[3 * v + 1]},${positions[3 * v + 2]}`
    const at = seen.get(key)
    if (at === undefined) { seen.set(key, v); first[v] = v } else first[v] = at
  }
  const idx = cloth.indices, cp = cloth.positions, grid = triangleGrid(cloth), triangles = idx.length / 3
  const out: Binding = { corners: new Uint32Array(3 * count), bary: new Float32Array(3 * count) }
  const w = new Float64Array(3), best = new Float64Array(3), stamp = new Int32Array(triangles).fill(-1)
  const state = { d: Infinity, t: -1 }
  let px = 0, py = 0, pz = 0
  const test = (t: number) => {
    const a = 3 * idx[3 * t]!, b = 3 * idx[3 * t + 1]!, c = 3 * idx[3 * t + 2]!
    const d = closestBary(px, py, pz, cp[a]!, cp[a + 1]!, cp[a + 2]!, cp[b]!, cp[b + 1]!, cp[b + 2]!, cp[c]!, cp[c + 1]!, cp[c + 2]!, w)
    if (d < state.d) { state.d = d; state.t = t; best[0] = w[0]!; best[1] = w[1]!; best[2] = w[2]! }
  }
  for (let v = 0; v < count; v++) {
    const o = 3 * v, u = first[v]!
    if (u !== v) {
      for (let k = 0; k < 3; k++) { out.corners[o + k] = out.corners[3 * u + k]!; out.bary[o + k] = out.bary[3 * u + k]! }
      continue
    }
    px = positions[o]!; py = positions[o + 1]!; pz = positions[o + 2]!
    state.d = Infinity; state.t = -1
    const x = Math.floor(px / CELL), y = Math.floor(py / CELL), z = Math.floor(pz / CELL)
    for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) for (let dz = -1; dz <= 1; dz++) {
      const list = grid.get(cellKey(x + dx, y + dy, z + dz))
      if (list) for (const t of list) if (stamp[t] !== v) { stamp[t] = v; test(t) }
    }
    if (state.d > CELL * CELL) for (let t = 0; t < triangles; t++) test(t) // nothing within a cell: look at all of them
    for (let k = 0; k < 3; k++) { out.corners[o + k] = idx[3 * state.t + k]!; out.bary[o + k] = best[k]! }
  }
  return out
}

/** Positions (xyz per vertex) of a skinned mesh's geometry in the figure's rest space (its bind matrix applied), and the normals. */
export function restOf(mesh: THREE.SkinnedMesh): { positions: Float32Array, normals: Float32Array } {
  const g = mesh.geometry, position = g.getAttribute('position'), normal = g.getAttribute('normal')
  const positions = new Float32Array(position.count * 3), normals = new Float32Array(position.count * 3)
  const v = new THREE.Vector3(), m = new THREE.Matrix3().getNormalMatrix(mesh.bindMatrix)
  for (let i = 0; i < position.count; i++) {
    v.fromBufferAttribute(position, i).applyMatrix4(mesh.bindMatrix).toArray(positions, 3 * i)
    if (normal) v.fromBufferAttribute(normal, i).applyMatrix3(m).normalize().toArray(normals, 3 * i)
  }
  return { positions, normals }
}

/** The cloth mesh of a Cloth_* node in the figure's rest space. */
export function restCloth(mesh: THREE.SkinnedMesh): RestCloth {
  const index = mesh.geometry.index
  if (!index) throw new Error(`${mesh.name}: the cloth mesh has no index`)
  return { positions: restOf(mesh).positions, indices: Uint32Array.from(index.array as ArrayLike<number>) }
}
