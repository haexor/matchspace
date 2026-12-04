// The body model of a figure (feature 026, specs/026-body-collision/contracts/body-model.md): volumes for every body part, fitted to the
// template figure of its preset by the template build, placed on the joints the figure is posed with, the way pose-driver.ts fits the
// figure: one scale k from the leg, limb parts between the joints, the trunk between pelvis and neck turning from the hip line to the
// shoulder line, the head in the head's frame. The depth of two parts is the sum of their radii at the closest points of their axes minus
// the distance of those points (> 0: they overlap). The same formulas run in tools/body_model.py; tests/fixtures/body-model.json keeps
// both equal.

/** A part volume as the build stores it (template size, m). */
export interface BodyPart {
  name: string
  kind: 'taperedCapsule' | 'capsule' | 'sphere'
  /** Limbs: the joints the axis lies between and the share along them where it starts and ends. */
  from?: string
  to?: string
  share?: [number, number]
  /** Trunk parts: height between pelvis and neck, left and right ends as shares of the half-width there, moved forward by `forward`. */
  frame?: { height: number, left: number, right: number, forward?: number }
  /** Head: offset from the head joint as (left, up, forward) in the head's frame. */
  centre?: [number, number, number]
  radius: [number, number]
}

export interface BodyModel {
  version: number
  /** The template's thigh plus shin (m). */
  legLength: number
  parts: BodyPart[]
  /** Pairs of parts that may touch (they meet at a joint). */
  touch: Array<[string, string]>
  fit: Record<string, { within1cm: number, outward95: number }>
}

/** A joint position and the joint name → index of the pose (as setPose receives them). */
export interface Point { x: number, y: number, z: number }
export type JointIndex = Record<string, number>

/** Parts placed on a figure in one frame: both ends of each axis (3 floats each) and the radii at them (2 each). */
export interface Placed {
  names: string[]
  start: Float64Array
  end: Float64Array
  radius: Float64Array
}

type V = [number, number, number]
const sub = (a: V, b: V): V => [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
const add = (a: V, b: V): V => [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
const mul = (a: V, s: number): V => [a[0] * s, a[1] * s, a[2] * s]
const dot = (a: V, b: V) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
const norm = (a: V) => Math.sqrt(dot(a, a))
const unit = (a: V): V => mul(a, 1 / Math.max(norm(a), 1e-12))
const cross = (a: V, b: V): V => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]

/** The figure's scale k: thigh plus shin over the template's (pose-driver.ts fit). */
export function scaleOf(model: BodyModel, P: readonly Point[], J: JointIndex): number {
  const at = (name: string): V => { const p = P[J[name]!]!; return [p.x, p.y, p.z] }
  return (norm(sub(at('lKnee'), at('lHip'))) + norm(sub(at('lAnkle'), at('lKnee')))) / model.legLength
}

/** The model's parts on one frame's joints for a figure of scale k (contract steps 2-4). */
export function place(model: BodyModel, P: readonly Point[], J: JointIndex, k: number): Placed {
  const at = (name: string): V => { const p = P[J[name]!]!; return [p.x, p.y, p.z] }
  const n = model.parts.length
  const out: Placed = { names: [], start: new Float64Array(3 * n), end: new Float64Array(3 * n), radius: new Float64Array(2 * n) }
  model.parts.forEach((part, i) => {
    let a: V, b: V
    if (part.frame) {
      const pelvis = at('pelvis'), neck = at('neck'), up = unit(sub(neck, pelvis))
      const hips = sub(at('lHip'), at('rHip')), shoulders = sub(at('lShoulder'), at('rShoulder')), h = part.frame.height
      let left = add(mul(unit(hips), 1 - h), mul(unit(shoulders), h))
      left = unit(sub(left, mul(up, dot(left, up))))
      const centre = add(add(pelvis, mul(sub(neck, pelvis), h)), mul(cross(left, up), (part.frame.forward ?? 0) * k))
      const half = ((1 - h) * norm(hips) + h * norm(shoulders)) / 2
      a = add(centre, mul(left, half * part.frame.left))
      b = sub(centre, mul(left, half * part.frame.right))
    } else if (part.centre) {
      const head = at('head'), up = unit(sub(head, at('neck'))), look = sub(at('nose'), head)
      const forward = unit(sub(look, mul(up, dot(look, up)))), left = cross(up, forward), c = part.centre
      a = add(head, mul(add(add(mul(left, c[0]), mul(up, c[1])), mul(forward, c[2])), k))
      b = a
    } else {
      const p = at(part.from!), q = at(part.to!), d = sub(q, p)
      a = add(p, mul(d, part.share![0]))
      b = add(p, mul(d, part.share![1]))
    }
    out.names.push(part.name)
    out.start.set(a, 3 * i)
    out.end.set(b, 3 * i)
    out.radius.set([part.radius[0] * k, part.radius[1] * k], 2 * i)
  })
  return out
}

/** Index pairs (i < j) of the parts that may not touch: every pair the contact table does not list. */
export function forbidden(model: BodyModel): Array<[number, number]> {
  const touch = new Set(model.touch.map(([a, b]) => [a, b].sort().join('|')))
  const names = model.parts.map((p) => p.name), out: Array<[number, number]> = []
  for (let i = 0; i < names.length; i++) {
    for (let j = i + 1; j < names.length; j++) if (!touch.has([names[i]!, names[j]!].sort().join('|'))) out.push([i, j])
  }
  return out
}

/** Closest points of segments p0-p1 and q0-q1 as shares along them, and their distance (Ericson, Real-Time Collision Detection 5.1.9). */
function closest(p0: V, p1: V, q0: V, q1: V): { s: number, t: number, d: number } {
  const d1 = sub(p1, p0), d2 = sub(q1, q0), r = sub(p0, q0)
  const a = dot(d1, d1), e = dot(d2, d2), f = dot(d2, r)
  let s: number, t: number
  if (a <= 1e-12 && e <= 1e-12) { s = 0; t = 0 } else if (a <= 1e-12) {
    s = 0; t = Math.min(1, Math.max(0, f / e))
  } else {
    const c = dot(d1, r)
    if (e <= 1e-12) { t = 0; s = Math.min(1, Math.max(0, -c / a)) } else {
      const b = dot(d1, d2), denom = a * e - b * b
      s = denom > 1e-12 ? Math.min(1, Math.max(0, (b * f - c * e) / denom)) : 0
      t = (b * s + f) / e
      if (t < 0) { t = 0; s = Math.min(1, Math.max(0, -c / a)) } else if (t > 1) { t = 1; s = Math.min(1, Math.max(0, (b - c) / a)) }
    }
  }
  return { s, t, d: norm(sub(add(p0, mul(d1, s)), add(q0, mul(d2, t)))) }
}

/** Depth of each pair in one frame (contract step 5). */
export function depths(placed: Placed, pairs: ReadonlyArray<readonly [number, number]>): Float64Array {
  const v = (arr: Float64Array, i: number): V => [arr[3 * i]!, arr[3 * i + 1]!, arr[3 * i + 2]!]
  const out = new Float64Array(pairs.length)
  pairs.forEach(([i, j], k) => {
    const { s, t, d } = closest(v(placed.start, i), v(placed.end, i), v(placed.start, j), v(placed.end, j))
    const ri = placed.radius[2 * i]! + s * (placed.radius[2 * i + 1]! - placed.radius[2 * i]!)
    const rj = placed.radius[2 * j]! + t * (placed.radius[2 * j + 1]! - placed.radius[2 * j]!)
    out[k] = ri + rj - d
  })
  return out
}
