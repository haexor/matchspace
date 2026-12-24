import { describe, expect, it } from 'vitest'
import { runFrames } from './figure-frames'
import type { FrameSubject, FrameTrack } from './figure-frames'
import type { PoseState } from './track'

/** One joint per player; its x is the player's "size" in that frame (a stand-in for the bone lengths the pose driver fits). */
interface Joint { x: number, y: number, z: number, set: (x: number, y: number, z: number) => void }
const joint = (): Joint => {
  const j = { x: 0, y: 0, z: 0, set(x: number, y: number, z: number) { j.x = x; j.y = y; j.z = z } }
  return j
}

const CHUNK = 4
/** size(slot, frame): the player's size in that frame, null without a pose; failed: chunks that cannot be loaded. */
function fakeTrack(frames: number, size: (slot: number, frame: number) => number | null, failed: number[] = []): FrameTrack {
  const state = (f: number): PoseState => (failed.includes(Math.floor(f / CHUNK)) ? 'failed' : 'loaded')
  return {
    frames,
    poses: { chunkFrames: CHUNK, chunks: Math.ceil(frames / CHUNK) } as FrameTrack['poses'],
    jointIndex: { size: 0 },
    sample: (_entity, _t, out) => { out.set(0, 0, 0); return true },
    samplePose(slot, t, _root, out) {
      if (state(t) !== 'loaded') return false
      const s = size(slot, t)
      if (s === null) return false
      out[0]!.set(s, 0, 0)
      return true
    },
    poseState: state,
    loadPoses: async (f) => state(f) as 'loaded' | 'failed',
  }
}

/** A figure like the pose driver's: fitted on the first setPose and kept; a measurement depends on the fit and the frame's pose. */
function fakeFigures(count: number) {
  const fit: Array<number | null> = Array.from({ length: count }, () => null)
  const current = Array.from({ length: count }, () => 0)
  const subjects: FrameSubject<Joint>[] = fit.map((_, k) => ({
    entity: k, slot: k,
    setPose(P) {
      fit[k] ??= P[0]!.x
      current[k] = P[0]!.x
    },
  }))
  const measured: Array<Map<number, number>> = fit.map(() => new Map())
  const measure = (k: number, f: number) => measured[k]!.set(f, current[k]! / fit[k]!) // the pose as the fitted figure shows it
  return { subjects, measured, measure }
}

async function run(track: FrameTrack, count: number, step: number) {
  const { subjects, measured, measure } = fakeFigures(count)
  const result = await runFrames(track, subjects, step, [joint()], joint(), measure)
  return { result, measured }
}

describe('runFrames', () => {
  // player 0 posed from frame 0, player 1 only from frame 3 on (no multiple of 2, 5 or 10); the size changes every frame
  const size = (slot: number, f: number) => (slot === 1 && f < 3 ? null : 1 + 0.01 * f + slot)

  it('fits every figure on its first posed frame, whatever the step', async () => {
    for (const step of [1, 2, 5, 10]) {
      const { result } = await run(fakeTrack(40, size), 2, step)
      expect(result.figures.map((f) => f.fitFrame)).toEqual([0, 3])
    }
  })

  it('measures a frame the same at every step', async () => {
    const one = (await run(fakeTrack(40, size), 2, 1)).measured
    for (const step of [2, 5, 10]) {
      const { measured, result } = await run(fakeTrack(40, size), 2, step)
      expect(result.frames).toEqual(Array.from({ length: Math.ceil(40 / step) }, (_, i) => i * step))
      for (const k of [0, 1]) for (const [f, value] of measured[k]!) expect(value).toBe(one[k]!.get(f))
      expect(measured[1]!.get(10)).toBeCloseTo((2 + 0.1) / (2 + 0.03)) // fitted on frame 3, not on frame 5 or 10
    }
  })

  it('counts frames without a pose in the data apart from frames whose chunk failed', async () => {
    // chunk 2 (frames 8-11) fails; player 1 has no pose before frame 3
    const { result } = await run(fakeTrack(20, size, [2]), 2, 2)
    expect(result.frames).toEqual([0, 2, 4, 6, 8, 10, 12, 14, 16, 18])
    expect(result.failedChunks).toEqual([2])
    expect(result.figures[0]).toEqual({ fitFrame: 0, checked: 8, noPose: 0, unloaded: 2, fitUncertain: false })
    expect(result.figures[1]).toEqual({ fitFrame: 3, checked: 6, noPose: 2, unloaded: 2, fitUncertain: false })
  })

  it('poses every frame but counts only the sampled ones', async () => {
    const { subjects, measured, measure } = fakeFigures(2)
    const result = await runFrames(fakeTrack(20, size, [2]), subjects, 1, [joint()], joint(), measure, undefined, undefined, 2)
    expect(measured[0]!.size).toBe(16)                                   // all but the four frames of the failed chunk
    expect(result.frames).toHaveLength(10)
    expect(result.figures[0]).toMatchObject({ checked: 8, noPose: 0, unloaded: 2 })
    expect(result.figures[1]).toMatchObject({ checked: 6, noPose: 2, unloaded: 2 })
  })

  it('marks the fit uncertain when a chunk failed before the first posed frame', async () => {
    // chunk 0 fails: player 1's first pose in the data would be frame 3, the check can only find frame 4
    const { result } = await run(fakeTrack(20, size, [0]), 2, 5)
    expect(result.figures.map((f) => [f.fitFrame, f.fitUncertain])).toEqual([[4, true], [4, true]])
    expect(result.failedChunks).toEqual([0])
  })

  it('checks nothing for a player the data never poses, without calling it a failure', async () => {
    const { result } = await run(fakeTrack(20, (slot, f) => (slot === 1 ? null : size(slot, f))), 2, 5)
    expect(result.figures[1]).toEqual({ fitFrame: null, checked: 0, noPose: 4, unloaded: 0, fitUncertain: false })
    expect(result.failedChunks).toEqual([])
  })
})
