import { describe, expect, it } from 'vitest'
import { parseReference, planSync, referenceHeight } from './reference'
import type { ReferenceMeta, VideoState } from './reference'

const ref: ReferenceMeta = { file: 'ref.mp4', startFrame: 50, fps: 25 }
const video = (patch: Partial<VideoState> = {}): VideoState => ({ currentTime: 0, paused: true, playbackRate: 1, ...patch })

describe('parseReference', () => {
  it('reads a complete entry and refuses a missing or malformed one', () => {
    expect(parseReference({ file: 'ref.mp4', startFrame: 50, fps: 25, extra: 1 })).toEqual(ref)
    expect(parseReference(undefined)).toBeNull()
    expect(parseReference(null)).toBeNull()
    expect(parseReference({ file: '', startFrame: 0, fps: 25 })).toBeNull()
    expect(parseReference({ file: 'a.mp4', startFrame: '0', fps: 25 })).toBeNull()
    expect(parseReference({ file: 'a.mp4', startFrame: 0, fps: 0 })).toBeNull()
  })

  it('takes a start frame of 0 as a value', () => {
    expect(parseReference({ file: 'a.mp4', startFrame: 0, fps: 30 })).toEqual({ file: 'a.mp4', startFrame: 0, fps: 30 })
  })
})

describe('planSync', () => {
  it('starts a paused video when the scene plays and seeks once it has drifted', () => {
    expect(planSync(ref, video({ currentTime: 0 }), 100, true, 1)).toEqual({ play: true, seekTo: 2 })
  })

  it('leaves a video alone that plays in time, and corrects the rate', () => {
    expect(planSync(ref, video({ paused: false, currentTime: 2.05 }), 100, true, 1)).toEqual({})
    expect(planSync(ref, video({ paused: false, currentTime: 2 }), 100, true, 4)).toEqual({ playbackRate: 4 })
  })

  it('tolerates a drift up to 0.12 s while playing and seeks beyond it', () => {
    expect(planSync(ref, video({ paused: false, currentTime: 2.1 }), 100, true, 1)).toEqual({})
    expect(planSync(ref, video({ paused: false, currentTime: 2.15 }), 100, true, 1)).toEqual({ seekTo: 2 })
  })

  it('keeps the rate inside what a video element accepts', () => {
    expect(planSync(ref, video({ paused: false, currentTime: 2 }), 100, true, 100).playbackRate).toBe(16)
    expect(planSync(ref, video({ paused: false, currentTime: 2 }), 100, true, 0).playbackRate).toBe(0.0625)
  })

  it('pauses with the scene and sets the video to the exact frame', () => {
    expect(planSync(ref, video({ paused: false, currentTime: 2 }), 100, false, 1)).toEqual({ pause: true })
    expect(planSync(ref, video({ currentTime: 2.03 }), 100, false, 1)).toEqual({ seekTo: 2 })
    expect(planSync(ref, video({ currentTime: 2.01 }), 100, false, 1)).toEqual({})
  })

  it('shows the first frame of the video before the video starts', () => {
    expect(planSync(ref, video({ currentTime: 3 }), 10, false, 1)).toEqual({ seekTo: 0 })
  })
})

describe('referenceHeight', () => {
  it('takes 40 % of the window, rounded', () => {
    expect(referenceHeight(1000)).toBe(400)
    expect(referenceHeight(603)).toBe(241)
  })
})
