// The measures of the cloth report (025 research R8, contracts/cloth-report.md), free of three.js so they can be tested on plain numbers:
// stops and turns of a player, the swing after them and how fast it settles, the regions of a garment, stretch against the bound kit.
// cloth-report-run.ts walks a scene and feeds them.

/** Regions of a garment: the held parts (collar and shoulders, waistband), the hem, the sleeve ends, the shorts' leg ends. */
export const REGION = { none: 0, held: 1, hem: 2, sleeves: 3, shortsLegs: 4 } as const
export type RegionName = Exclude<keyof typeof REGION, 'none'>
export const REGION_NAMES: readonly RegionName[] = ['hem', 'sleeves', 'shortsLegs', 'held']

/** m: band at the hem, the sleeve ends and the shorts' leg ends; band of the held parts at the shirt's top and the waistband. */
const BAND = 0.06
const HELD_SHIRT = 0.08
const HELD_SHORTS = 0.04
/** A shirt point counts to a sleeve when it is further out than this share of the farthest point (arms out in the rest pose). */
const SLEEVE_OUT = 0.6

/** Region per point of a garment from its rest positions (y up, three floats per point). */
export function regionsOf(garment: 'shirt' | 'shirtLong' | 'shorts', rest: ArrayLike<number>): Uint8Array {
  const n = rest.length / 3, out = new Uint8Array(n)
  let minY = Infinity, maxY = -Infinity, maxX = 0
  for (let v = 0; v < n; v++) {
    minY = Math.min(minY, rest[3 * v + 1]!); maxY = Math.max(maxY, rest[3 * v + 1]!); maxX = Math.max(maxX, Math.abs(rest[3 * v]!))
  }
  for (let v = 0; v < n; v++) {
    const x = Math.abs(rest[3 * v]!), y = rest[3 * v + 1]!
    if (garment === 'shorts') {
      out[v] = y > maxY - HELD_SHORTS ? REGION.held : y < minY + BAND ? REGION.shortsLegs : REGION.none
    } else if (x > SLEEVE_OUT * maxX) {
      out[v] = x > maxX - BAND ? REGION.sleeves : REGION.none
    } else {
      out[v] = y > maxY - HELD_SHIRT ? REGION.held : y < minY + BAND ? REGION.hem : REGION.none
    }
  }
  return out
}

/** Value at quantile q (0..1) with linear interpolation; 0 for no values. */
export function percentile(values: readonly number[], q: number): number {
  if (!values.length) return 0
  const sorted = [...values].sort((a, b) => a - b), at = q * (sorted.length - 1), lo = Math.floor(at), hi = Math.ceil(at)
  return sorted[lo]! + (sorted[hi]! - sorted[lo]!) * (at - lo)
}

/** m/s fall of the speed, degrees of turn, within WINDOW s; a turn counts while moving faster than MOVING. */
const STOP = 1.5
const TURN = 45
const WINDOW = 0.3
const MOVING = 1

/** Frames at which a stop or a turn begins, from the player's ground positions per frame (one event per WINDOW at most). */
export function motionEvents(path: ReadonlyArray<{ x: number, z: number } | undefined>, fps: number): number[] {
  const w = Math.max(1, Math.round(WINDOW * fps)), events: number[] = []
  const velocity = (f: number) => ({ x: (path[f + 1]!.x - path[f]!.x) * fps, z: (path[f + 1]!.z - path[f]!.z) * fps })
  for (let f = 0; f + w + 1 < path.length; f++) {
    let observed = true
    for (let sample = f; sample <= f + w + 1; sample++) {
      if (path[sample] === undefined) { observed = false; break }
    }
    if (!observed) continue
    if (events.length && f + w - events.at(-1)! < w) continue
    const a = velocity(f), b = velocity(f + w), sa = Math.hypot(a.x, a.z), sb = Math.hypot(b.x, b.z)
    const turned = sa > MOVING && sb > MOVING
      && (Math.acos(Math.max(-1, Math.min(1, (a.x * b.x + a.z * b.z) / (sa * sb)))) * 180) / Math.PI > TURN
    if (sa - sb > STOP || turned) events.push(f + w)
  }
  return events
}

/** s after an event in which the swing is looked for, and the share of the peak below which it counts as settled. */
const SWING_WINDOW = 1.5
const SETTLED = 0.2

/** Peak of `series` (distance from the bound place per frame) after each event, and the time from the peak until it stays below SETTLED
 *  of it (null when it does not within the window). */
export function swingAfter(series: ReadonlyArray<number | undefined>, events: readonly number[], fps: number): { peaks: number[], settles: Array<number | null> } {
  const peaks: number[] = [], settles: Array<number | null> = [], w = Math.round(SWING_WINDOW * fps)
  for (const e of events) {
    if (series[e] === undefined) continue
    let end = Math.min(series.length, e + w)
    for (let f = e; f < end; f++) {
      if (series[f] === undefined) { end = f; break }
    }
    let peak = 0, at = e
    for (let f = e; f < end; f++) if (series[f]! > peak) { peak = series[f]!; at = f }
    peaks.push(peak)
    let settled: number | null = null
    for (let f = at; f < end; f++) {
      if (series.slice(f, end).every((d) => d !== undefined && d < SETTLED * peak)) { settled = (f - at) / fps; break }
    }
    settles.push(peak > 0 ? settled : 0)
  }
  return { peaks, settles }
}

/** Per edge (pairs of point indices), shown length over rest length minus bound length over rest length. */
export function stretchDelta(rest: ArrayLike<number>, bound: ArrayLike<number>, shown: ArrayLike<number>, edges: Int32Array): number[] {
  const len = (p: ArrayLike<number>, a: number, b: number) => Math.hypot(p[3 * a]! - p[3 * b]!, p[3 * a + 1]! - p[3 * b + 1]!, p[3 * a + 2]! - p[3 * b + 2]!)
  const out: number[] = []
  for (let e = 0; e < edges.length; e += 2) {
    const a = edges[e]!, b = edges[e + 1]!, r = len(rest, a, b)
    if (r > 1e-6) out.push((len(shown, a, b) - len(bound, a, b)) / r)
  }
  return out
}

export interface RegionReport {
  swing: { p50: number, p95: number }
  settle: { p50: number | null }
  distance: { p95: number, max: number }
  stretch: { p95: number, max: number }
}

/** A region's report from its per-frame distances (p95 over its points per frame), all distances, stretch values and the events. */
export function regionReport(series: ReadonlyArray<number | undefined>, distances: readonly number[], stretch: readonly number[], events: readonly number[], fps: number): RegionReport {
  const { peaks, settles } = swingAfter(series, events, fps)
  const settled = settles.filter((s): s is number => s !== null)
  return {
    swing: { p50: percentile(peaks, 0.5), p95: percentile(peaks, 0.95) },
    settle: { p50: settled.length ? percentile(settled, 0.5) : null },
    distance: { p95: percentile(distances, 0.95), max: distances.reduce((m, d) => Math.max(m, d), 0) },
    stretch: { p95: percentile(stretch.map(Math.abs), 0.95), max: stretch.reduce((m, s) => Math.max(m, Math.abs(s)), 0) },
  }
}
