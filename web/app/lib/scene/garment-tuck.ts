// The shorts move with the shirt where the shirt covers them (owner, 2026-12-03: in some poses the shorts poked through the shirt).
// The build hangs the shirt from the trunk and the upper shorts from the pelvis down to the shirt's hem (tools/template_garments.py
// hang_from_trunk), but the shirt flares and hangs lower at the sides, so shorts vertices just under it still follow the thighs: with the leg
// lifted they came up to 5 mm through the shirt (window.__figureCheck shortsInShirt). Here every shorts vertex under the shirt takes the
// skin weights of the shirt vertex over it, so both layers move together there; over the last FADE above the edge of the covered part the
// shorts' own weights come back. A pure function of the rest position, so duplicated corners (kit sheet geometry is not indexed) agree.
import * as THREE from 'three'
import { buildGrid, corner, firstHit } from './penetration'
import type { TriangleGrid } from './penetration'

/** m: how far out from a shorts vertex (horizontally, away from its slice's centre) the shirt counts as covering it. */
export const TUCK_REACH = 0.06
/** m: over this height above the lower edge of the covered part the shorts' own weights fade back in. */
export const FADE = 0.03
/** m: slice height for the centre of the tube the shorts form around the pelvis. */
const SLICE = 0.01
/** Probes below a vertex for the fade (evenly spaced over FADE). */
const PROBES = 4
const CELL = 0.02

export interface Weights {
  index: ArrayLike<number>
  weight: ArrayLike<number>
}

/** A blend of two skin weightings (bone → weight), the four largest kept and summing to 1. `t` 0 keeps `a`, 1 gives `b`. */
export function blendWeights(a: Map<number, number>, b: Map<number, number>, t: number): Array<[number, number]> {
  const out = new Map<number, number>()
  for (const [bone, w] of a) out.set(bone, (out.get(bone) ?? 0) + (1 - t) * w)
  for (const [bone, w] of b) out.set(bone, (out.get(bone) ?? 0) + t * w)
  const top = [...out].filter(([, w]) => w > 0).sort((x, y) => y[1] - x[1] || x[0] - y[0]).slice(0, 4)
  const sum = top.reduce((s, [, w]) => s + w, 0) || 1
  return top.map(([bone, w]) => [bone, w / sum])
}

function weightsAt(w: Weights, v: number, map: (bone: number) => number = (b) => b): Map<number, number> {
  const out = new Map<number, number>()
  for (let k = 0; k < 4; k++) {
    const weight = w.weight[4 * v + k]!, bone = map(w.index[4 * v + k]!)
    if (weight > 0 && bone >= 0) out.set(bone, (out.get(bone) ?? 0) + weight)
  }
  return out
}

/** Centre (x, z) of each slice of the inner tube (rest pose, y up). */
function sliceCentres(positions: ArrayLike<number>, count: number): Map<number, [number, number]> {
  const sums = new Map<number, [number, number, number]>()
  for (let v = 0; v < count; v++) {
    const key = Math.floor(positions[3 * v + 1]! / SLICE), s = sums.get(key) ?? [0, 0, 0]
    s[0] += positions[3 * v]!; s[1] += positions[3 * v + 2]!; s[2]++
    sums.set(key, s)
  }
  return new Map([...sums].map(([k, [x, z, n]]) => [k, [x / n, z / n]]))
}

export interface TuckResult {
  index: Uint16Array
  weight: Float32Array
  /** Vertices whose weights changed. */
  changed: number
}

/**
 * New skin weights of the inner garment: under the outer one the outer's weights (its vertex nearest to where the horizontal ray outwards
 * meets it), fading back to the inner's own over FADE above the lower edge of the covered part. Positions in the shared rest space (y up);
 * `boneOf` maps an outer bone index to the inner's (−1 when the inner's skeleton lacks it).
 */
export function tuckWeights(inner: { positions: ArrayLike<number>, weights: Weights }, outer: { positions: ArrayLike<number>, index: ArrayLike<number> | null, weights: Weights },
  boneOf: (outerBone: number) => number = (b) => b): TuckResult {
  const count = inner.positions.length / 3
  const grid: TriangleGrid = buildGrid(outer.positions, outer.index, null, CELL)
  const centres = sliceCentres(inner.positions, count)
  const index = new Uint16Array(count * 4), weight = new Float32Array(count * 4)
  const o = { x: 0, y: 0, z: 0 }, d = { x: 0, y: 0, z: 0 }
  let changed = 0
  const hitAt = (x: number, y: number, z: number, cx: number, cz: number) => {
    const length = Math.hypot(x - cx, z - cz)
    if (length < 1e-6) return null
    o.x = x; o.y = y; o.z = z
    d.x = (x - cx) / length; d.y = 0; d.z = (z - cz) / length
    const hit = firstHit(grid, o, d, TUCK_REACH)
    return hit && { tri: hit.tri, x: x + hit.t * d.x, y, z: z + hit.t * d.z }
  }
  for (let v = 0; v < count; v++) {
    const x = inner.positions[3 * v]!, y = inner.positions[3 * v + 1]!, z = inner.positions[3 * v + 2]!
    const [cx, cz] = centres.get(Math.floor(y / SLICE))!
    const own = weightsAt(inner.weights, v)
    const hit = hitAt(x, y, z, cx, cz)
    let blended: Array<[number, number]> = [...own]
    if (hit) {
      let covered = 1
      for (let k = 1; k <= PROBES; k++) if (hitAt(x, y - (k * FADE) / PROBES, z, cx, cz)) covered++
      const t = covered / (PROBES + 1)
      // the outer vertex nearest to the hit point
      let best = -1, bestD = Infinity
      for (let c = 0; c < 3; c++) {
        const ov = corner(grid, hit.tri, c)
        const dd = (outer.positions[3 * ov]! - hit.x) ** 2 + (outer.positions[3 * ov + 1]! - hit.y) ** 2 + (outer.positions[3 * ov + 2]! - hit.z) ** 2
        if (dd < bestD) { bestD = dd; best = ov }
      }
      blended = blendWeights(own, weightsAt(outer.weights, best, boneOf), t)
      changed++
    }
    for (let k = 0; k < 4; k++) {
      index[4 * v + k] = blended[k]?.[0] ?? 0
      weight[4 * v + k] = blended[k]?.[1] ?? 0
    }
  }
  return { index, weight, changed }
}

/** xyz per vertex in the rest space shared by the garments of a figure (the mesh's bind matrix applied). */
function restPositions(mesh: THREE.SkinnedMesh): Float32Array {
  const attribute = mesh.geometry.getAttribute('position')
  const out = new Float32Array(attribute.count * 3), v = new THREE.Vector3()
  for (let i = 0; i < attribute.count; i++) {
    v.fromBufferAttribute(attribute, i).applyMatrix4(mesh.bindMatrix)
    out[3 * i] = v.x; out[3 * i + 1] = v.y; out[3 * i + 2] = v.z
  }
  return out
}

const weightsOf = (g: THREE.BufferGeometry): Weights => ({
  index: g.getAttribute('skinIndex').array as ArrayLike<number>, weight: g.getAttribute('skinWeight').array as ArrayLike<number>,
})

/** The tucked geometry per pair of shirt and shorts geometries (figures of a preset, or of a team on a kit sheet, share them). */
const cache = new WeakMap<THREE.BufferGeometry, WeakMap<THREE.BufferGeometry, THREE.BufferGeometry>>()

/** Gives the shorts the shirt's weights where the shirt covers them: a copy of the shorts geometry with new skin weights, shared by every
 *  figure with the same pair. The shared originals stay as they are. */
export function tuckUnder(shorts: THREE.SkinnedMesh, shirt: THREE.SkinnedMesh): void {
  let byShorts = cache.get(shirt.geometry)
  if (!byShorts) cache.set(shirt.geometry, (byShorts = new WeakMap()))
  let tucked = byShorts.get(shorts.geometry)
  if (!tucked) {
    const names = shorts.skeleton.bones.map((b) => b.name)
    const map = shirt.skeleton.bones.map((b) => names.indexOf(b.name))
    const result = tuckWeights(
      { positions: restPositions(shorts), weights: weightsOf(shorts.geometry) },
      { positions: restPositions(shirt), index: shirt.geometry.index?.array ?? null, weights: weightsOf(shirt.geometry) },
      (bone) => map[bone] ?? -1,
    )
    tucked = shorts.geometry.clone()
    tucked.setAttribute('skinIndex', new THREE.BufferAttribute(result.index, 4))
    tucked.setAttribute('skinWeight', new THREE.BufferAttribute(result.weight, 4))
    tucked.userData = { ...shorts.geometry.userData, tucked: result.changed }
    byShorts.set(shorts.geometry, tucked)
  }
  shorts.geometry = tucked
}
