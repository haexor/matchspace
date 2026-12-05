// Self-collision of a figure in the viewer's figure check (feature 026, specs/026-body-collision/contracts/self-collision.md): per pair of
// body parts that may not touch, the checked frames in which they overlap by more than the touching tolerance and the deepest overlap.
// The body model of the figure's preset is placed on the joints the figure is posed with (body-model.ts), as tools/self_collision.py does
// on the scene's poses.
import { depths, forbidden, place, scaleOf } from './body-model'
import type { BodyModel, JointIndex, Point } from './body-model'

/** m: overlaps up to this count as touching (tools/self_collision.py TOLERANCE). */
export const TOUCHING = 0.01

export interface PairReport {
  pair: string
  frames: number
  deepest: number
}

export interface SelfCollisionReport {
  tolerance: number
  /** Frames measured, and of them with any pair over the tolerance. */
  frames: number
  overlapping: number
  /** The pairs with frames over the tolerance, most frames first. */
  pairs: PairReport[]
}

/** Collects the self-collision of one figure over the frames it is measured in. */
export function selfCollisionMeter(model: BodyModel) {
  const pairs = forbidden(model)
  const names = model.parts.map((p) => p.name)
  const frames = new Map<number, { frames: number, deepest: number }>()
  let k: number | null = null, measured = 0, overlapping = 0
  return {
    /** Fix scale on the figure's first setPose call, even when that frame is not sampled for measurement. */
    initialize(P: readonly Point[], J: JointIndex): void {
      k ??= scaleOf(model, P, J)
    },
    /** One frame's pose (the joints setPose received). */
    measure(P: readonly Point[], J: JointIndex): void {
      k ??= scaleOf(model, P, J) // fallback for callers that do not initialize explicitly
      const d = depths(place(model, P, J, k), pairs)
      measured++
      let over = false
      d.forEach((depth, i) => {
        const entry = frames.get(i) ?? { frames: 0, deepest: -Infinity }
        entry.deepest = Math.max(entry.deepest, depth)
        if (depth > TOUCHING) { entry.frames++; over = true }
        frames.set(i, entry)
      })
      if (over) overlapping++
    },
    report(): SelfCollisionReport {
      const out = [...frames].filter(([, e]) => e.frames > 0).map(([i, e]) => ({
        pair: `${names[pairs[i]![0]]}/${names[pairs[i]![1]]}`, frames: e.frames, deepest: Math.round(e.deepest * 1e4) / 1e4 }))
      return { tolerance: TOUCHING, frames: measured, overlapping, pairs: out.sort((a, b) => b.frames - a.frames) }
    },
  }
}
