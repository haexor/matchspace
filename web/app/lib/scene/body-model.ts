// The body model of a figure (feature 026, specs/026-body-collision/contracts/body-model.md): volumes for every body part, fitted to the
// template figure of its preset by the template build, placed on the joints the figure is posed with, the way pose-driver.ts fits the
// figure: one scale k from the leg, limb parts between the joints (their stations moved in the limb's frame, as pose-driver.ts turns the
// limb towards its bend), the trunk between pelvis and neck turning from the hip line to the shoulder line, the head above the neck in the
// head's frame. Each part is a chain of tapered segments; the depth of two parts is, over their segments, the largest sum of radii at the
// closest points of two axes minus the distance of those points (> 0: they overlap). The same formulas run in tools/body_model.py;
// tests/fixtures/body-model.json keeps both equal.

/** A part volume as the build stores it (template size, m): a chain with one radius per station. */
export interface BodyPart {
  name: string
  kind: 'taperedCapsule' | 'capsule' | 'sphere'
  /** Limbs: the joints the axis lies between, the shares along them of the stations, and their offsets (forward, side) in the limb's frame. */
  from?: string
  to?: string
  share?: number[]
  offset?: Array<[number, number]>
  /** Trunk parts: height between pelvis and neck, left and right ends as shares of the half-width there, moved forward by `forward`. */
  frame?: { height: number, left: number, right: number, forward?: number }
  /** Head: stations as (left, up, forward) from the neck joint in the head's frame. */
  points?: Array<[number, number, number]>
  radius: number[]
}

export interface BodyModel {
  version: number
  /** The template's thigh plus shin (m). */
  legLength: number
  parts: BodyPart[]
  /** Pairs of parts that may touch (they meet at a joint). */
  touch: Array<[string, string]>
  fit: Record<string, { within1cm: number, outward95: number, shrunkAtRest?: number }>
}

/** A joint position and the joint name → index of the pose (as setPose receives them). */
export interface Point { x: number, y: number, z: number }
export type JointIndex = Record<string, number>

/** Parts placed on a figure in one frame, as segments: both ends of each axis (3 floats each), the radii at them (2 each) and the part. */
export interface Placed {
  names: string[]
  part: Int32Array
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
const square = (v: V, axis: V): V => sub(v, mul(axis, dot(v, axis)))

const LEG = ['Hip', 'Knee', 'Ankle'], ARM = ['Shoulder', 'Elbow', 'Wrist']
/** m: below the first a limb counts as straight, over the second as bent (pose-driver.ts twist). */
const BEND = [0.02, 0.06] as const

/** The figure's scale k: thigh plus shin over the template's (pose-driver.ts fit). */
export function scaleOf(model: BodyModel, P: readonly Point[], J: JointIndex): number {
  const at = (name: string): V => { const p = P[J[name]!]!; return [p.x, p.y, p.z] }
  return (norm(sub(at('lKnee'), at('lHip'))) + norm(sub(at('lAnkle'), at('lKnee')))) / model.legLength
}

/** Forward and side of a limb part, square to its axis, as pose-driver.ts turns the limb (tools/body_model.py limb_frame); null for the feet. */
export function limbFrame(at: (name: string) => V, part: Pick<BodyPart, 'from' | 'to'>): [V, V] | null {
  const side = part.from![0]!, from = part.from!.slice(1), to = part.to!.slice(1)
  const chain = [LEG, ARM].find((c) => c.includes(from) && c.includes(to))
  if (!chain) return null
  const [a, mid, c] = chain.map((n) => at(side + n)) as [V, V, V]
  const line = unit(sub(c, a))
  const out = square(sub(mid, mul(add(a, c), 0.5)), line)
  let w = Math.min(1, Math.max(0, (norm(out) - BEND[0]) / BEND[1]))
  w = w * w * (3 - 2 * w)
  const up = unit(sub(at('neck'), at('pelvis')))
  const front = chain === LEG ? cross(unit(sub(at('lHip'), at('rHip'))), up) : cross(unit(sub(at('lShoulder'), at('rShoulder'))), up)
  const sign = chain === LEG ? 1 : -1
  const axis = unit(sub(at(part.to!), at(part.from!)))
  let bent = mul(unit(out), sign)
  if (dot(bent, front) < 0) bent = mul(bent, -1)
  const forward = unit(square(add(mul(bent, w), mul(front, 1 - w)), axis))
  return [forward, cross(axis, forward)]
}

/** The points along a part's axis, one per radius. */
function stations(part: BodyPart, at: (name: string) => V, k: number): V[] {
  if (part.frame) {
    const pelvis = at('pelvis'), neck = at('neck'), up = unit(sub(neck, pelvis))
    const hips = sub(at('lHip'), at('rHip')), shoulders = sub(at('lShoulder'), at('rShoulder')), h = part.frame.height
    const left = unit(square(add(mul(unit(hips), 1 - h), mul(unit(shoulders), h)), up))
    const centre = add(add(pelvis, mul(sub(neck, pelvis), h)), mul(cross(left, up), (part.frame.forward ?? 0) * k))
    const half = ((1 - h) * norm(hips) + h * norm(shoulders)) / 2
    return [add(centre, mul(left, half * part.frame.left)), sub(centre, mul(left, half * part.frame.right))]
  }
  if (part.points) {
    // anchored at the neck: pose-driver.ts hangs the head bone on the spine above the neck, not on the head joint of the data
    const head = at('head'), neck = at('neck'), up = unit(sub(head, neck))
    const forward = unit(square(sub(at('nose'), head), up)), left = cross(up, forward)
    return part.points.map((c) => add(neck, mul(add(add(mul(left, c[0]), mul(up, c[1])), mul(forward, c[2])), k)))
  }
  const p = at(part.from!), d = sub(at(part.to!), p)
  const frame = part.offset ? limbFrame(at, part) : null
  return part.share!.map((s, n) => {
    const x = add(p, mul(d, s))
    if (!frame) return x
    const o = part.offset![n]!
    return add(x, mul(add(mul(frame[0], o[0]), mul(frame[1], o[1])), k))
  })
}

/** The model's parts on one frame's joints for a figure of scale k (contract steps 2-4), as chains of segments. */
export function place(model: BodyModel, P: readonly Point[], J: JointIndex, k: number): Placed {
  const at = (name: string): V => { const p = P[J[name]!]!; return [p.x, p.y, p.z] }
  const part: number[] = [], start: number[] = [], end: number[] = [], radius: number[] = []
  model.parts.forEach((p, index) => {
    const s = stations(p, at, k)
    const links = s.length === 1 ? [[0, 0]] : s.slice(1).map((_, n) => [n, n + 1])
    for (const [a, b] of links) {
      part.push(index)
      start.push(...s[a!]!)
      end.push(...s[b!]!)
      radius.push(p.radius[a!]! * k, p.radius[b!]! * k)
    }
  })
  return { names: model.parts.map((p) => p.name), part: Int32Array.from(part), start: Float64Array.from(start), end: Float64Array.from(end),
    radius: Float64Array.from(radius) }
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

/** Closest pairs including endpoint projections, which cover the tied minimum interval for parallel axes. */
function closestTies(p0: V, p1: V, q0: V, q1: V): Array<{ s: number, t: number, d: number }> {
  const best = closest(p0, p1, q0, q1), d1 = sub(p1, p0), d2 = sub(q1, q0)
  const a = dot(d1, d1), e = dot(d2, d2), candidates = [best]
  for (const s of [0, 1]) {
    const point = add(p0, mul(d1, s)), t = e > 1e-12 ? Math.min(1, Math.max(0, dot(sub(point, q0), d2) / e)) : 0
    candidates.push({ s, t, d: norm(sub(point, add(q0, mul(d2, t)))) })
  }
  for (const t of [0, 1]) {
    const point = add(q0, mul(d2, t)), s = a > 1e-12 ? Math.min(1, Math.max(0, dot(sub(point, p0), d1) / a)) : 0
    candidates.push({ s, t, d: norm(sub(add(p0, mul(d1, s)), point)) })
  }
  return candidates.filter((candidate) => candidate.d <= best.d + 1e-9)
}

/** Depth of each pair of parts in one frame: the largest over their segments (contract step 5). */
export function depths(placed: Placed, pairs: ReadonlyArray<readonly [number, number]>): Float64Array {
  const v = (arr: Float64Array, i: number): V => [arr[3 * i]!, arr[3 * i + 1]!, arr[3 * i + 2]!]
  const segments = (p: number) => { const out: number[] = []; placed.part.forEach((q, i) => { if (q === p) out.push(i) }); return out }
  const out = new Float64Array(pairs.length).fill(-Infinity)
  pairs.forEach(([a, b], k) => {
    for (const i of segments(a)) {
      for (const j of segments(b)) {
        const tied = closestTies(v(placed.start, i), v(placed.end, i), v(placed.start, j), v(placed.end, j))
        for (const { s, t, d } of tied) {
          const ri = placed.radius[2 * i]! + s * (placed.radius[2 * i + 1]! - placed.radius[2 * i]!)
          const rj = placed.radius[2 * j]! + t * (placed.radius[2 * j + 1]! - placed.radius[2 * j]!)
          out[k] = Math.max(out[k]!, ri + rj - d)
        }
      }
    }
  })
  return out
}
