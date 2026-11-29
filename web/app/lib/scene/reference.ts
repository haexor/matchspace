// The original video below the scene (optional): it runs in time with the scene so that one can compare frame by frame.
// Only if meta.reference is set (tools/scene_reference.py). The video stays local next to the scene data.

/** How far the video may drift from the scene while playing before it is set to the scene time again (s). */
export const DRIFT_S = 0.12
/** Share of the window height for the original. */
export const SHARE = 0.4
const MIN_RATE = 0.0625
const MAX_RATE = 16

export interface ReferenceMeta {
  /** File name next to the scene data. */
  file: string
  /** Scene frame that is the first frame of the video. */
  startFrame: number
  fps: number
}

/** `meta.reference` as the viewer uses it; null when the scene has none or it is malformed (the video is optional). */
export function parseReference(raw: unknown): ReferenceMeta | null {
  if (typeof raw !== 'object' || raw === null) return null
  const { file, startFrame, fps } = raw as Record<string, unknown>
  if (typeof file !== 'string' || file === '') return null
  if (typeof startFrame !== 'number' || !Number.isFinite(startFrame)) return null
  if (typeof fps !== 'number' || !Number.isFinite(fps) || fps <= 0) return null
  return { file, startFrame, fps }
}

/** Height of the area the original takes from the top of the window (the bar at the bottom comes on top of it). */
export const referenceHeight = (windowHeight: number): number => Math.round(windowHeight * SHARE)

/** The state of the video element that the sync decision reads. */
export interface VideoState {
  currentTime: number
  paused: boolean
  playbackRate: number
}

/** What to do to the video element, in this order. */
export interface VideoActions {
  playbackRate?: number
  play?: true
  pause?: true
  seekTo?: number
}

/** Brings the video to scene frame `frame` (`playing` and `speed` as in the scene). */
export function planSync(reference: ReferenceMeta, video: VideoState, frame: number, playing: boolean, speed: number): VideoActions {
  const want = Math.max(0, frame - reference.startFrame) / reference.fps
  const actions: VideoActions = {}
  if (playing) {
    const rate = Math.min(MAX_RATE, Math.max(MIN_RATE, speed))
    if (video.playbackRate !== rate) actions.playbackRate = rate
    if (video.paused) actions.play = true
    if (Math.abs(video.currentTime - want) > DRIFT_S) actions.seekTo = want
  } else {
    if (!video.paused) actions.pause = true
    if (Math.abs(video.currentTime - want) > 0.5 / reference.fps) actions.seekTo = want
  }
  return actions
}
