// Which frames the garment penetration check (figure-check.ts) poses each figure in, and on which frame each figure is fitted. Framework- and
// three-free, so the order of fitting and measuring can be tested with fake poses.
//
// The figure's setPose fits size and bone lengths on its first call (pose-driver.ts) and keeps them. The match scene makes that first call
// on the first frame it shows the player posed (match-scene.ts: a position and a pose in the data), so played from the start every figure
// is fitted on the player's first posed frame of the scene. The check does the same before it measures: it walks the scene frame by frame
// until every figure has been fitted on its first posed frame, and only then poses the figures on every `step`-th frame. The fit, and
// with it every measurement, does not depend on `step`.
import type { Point, PoseState, Track } from './track'

export type FrameTrack = Pick<Track, 'frames' | 'poses' | 'jointIndex' | 'sample' | 'samplePose' | 'loadPoses' | 'poseState'>

/** A figure as the frame loop sees it: entity index, row in the pose chunks, and its setPose. */
export interface FrameSubject<P> {
  entity: number
  slot: number
  setPose: (P: readonly P[], J: Record<string, number>) => void
}

export interface FigureFrames {
  /** Frame whose pose fitted the figure (its first posed frame in the scene); null when the data never poses the player. */
  fitFrame: number | null
  /** Sampled frames in which the figure was posed and measured. */
  checked: number
  /** Sampled frames in which the data has no position or no pose for the player (the viewer does not draw them posed either). */
  noPose: number
  /** Sampled frames whose pose chunk could not be loaded: not checked. */
  unloaded: number
  /** A pose chunk at or before the figure's first posed frame could not be loaded: the viewer may have fitted it on an earlier frame. */
  fitUncertain: boolean
}

export interface FrameRun {
  /** Sampled frames (every `step`-th from 0). */
  frames: number[]
  /** Pose chunks that could not be loaded, ascending. */
  failedChunks: number[]
  /** Per subject, in the order given. */
  figures: FigureFrames[]
}

/**
 * Fits every subject on its first posed frame, then poses it on every `step`-th frame and calls `measure(subject index, frame)` where it is
 * posed. `joints` and `ground` are scratch points (as many joints as the track has). `pause` runs between sampled frames; `afterFrame(frame)`
 * once every subject of a frame is posed and measured. Only every `sampleEvery`-th frame counts in the result: with the cloth every frame is
 * posed, but only some are checked.
 */
export async function runFrames<P extends Point>(track: FrameTrack, subjects: readonly FrameSubject<P>[], step: number, joints: P[],
  ground: Point & { x: number, z: number }, measure: (index: number, frame: number) => void, pause: () => Promise<void> = async () => {},
  afterFrame?: (frame: number) => void, sampleEvery = step): Promise<FrameRun> {
  const failed = new Set<number>()
  const figures = subjects.map((): FigureFrames => ({ fitFrame: null, checked: 0, noPose: 0, unloaded: 0, fitUncertain: false }))
  const chunk = (f: number) => (track.poses ? Math.floor(f / track.poses.chunkFrames) : -1)

  /** Pose data of frame f, loaded; samples taken right after it (no await in between) see what it says. */
  async function poses(f: number): Promise<Exclude<PoseState, 'pending'>> {
    let state = await track.loadPoses(f)
    // the page's own scene loads chunks too and may push this one out of the cache before the check gets to sample it
    while (state === 'loaded' && track.poseState(f) !== 'loaded') state = await track.loadPoses(f)
    if (state === 'failed') failed.add(chunk(f))
    return state
  }
  const posed = (s: FrameSubject<P>, f: number) => track.sample(s.entity, f, ground) && track.samplePose(s.slot, f, ground, joints)

  // 1. fit: the first posed frame of each player, as the match viewer played from the start
  let open = subjects.length
  for (let f = 0; f < track.frames && open > 0; f++) {
    const state = await poses(f)
    if (state !== 'loaded') {
      if (state === 'failed') for (const figure of figures) if (figure.fitFrame === null) figure.fitUncertain = true
      continue
    }
    subjects.forEach((s, k) => {
      const figure = figures[k]!
      if (figure.fitFrame !== null || !posed(s, f)) return
      s.setPose(joints, track.jointIndex)
      figure.fitFrame = f
      open--
    })
  }

  // 2. measure on every step-th frame with the fit of step 1
  const frames: number[] = []
  for (let f = 0; f < track.frames; f += step) frames.push(f)
  for (const f of frames) {
    const state = await poses(f), count = f % sampleEvery === 0 ? 1 : 0
    subjects.forEach((s, k) => {
      const figure = figures[k]!
      if (state === 'failed') { figure.unloaded += count; return }
      if (state === 'none' || !posed(s, f)) { figure.noPose += count; return }
      if (figure.fitFrame === null) {
        // posed although step 1 found no pose: its chunk failed there and loaded now; setPose fits on this frame
        figure.fitFrame = f
        figure.fitUncertain = true
      }
      s.setPose(joints, track.jointIndex)
      figure.checked += count
      measure(k, f)
    })
    afterFrame?.(f) // every figure posed for f (the cloth steps all of them together)
    await pause()
  }
  return { frames: frames.filter((f) => f % sampleEvery === 0), failedChunks: [...failed].sort((a, b) => a - b), figures }
}
