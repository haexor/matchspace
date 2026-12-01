import { describe, expect, it } from 'vitest'
import { playerStatus } from './status'

// 019 US4: the status line names the standard face instead of claiming the face came from the video.
describe('playerStatus standard face', () => {
  it('wraps the look in the standard-face note', () => {
    const s = playerStatus({ id: 'own-1005', source: 'videoAndPhoto', kit: true, tpose: false, poseMissing: false, standardFace: 'square' })
    expect(s.key).toBe('player.status.standardFace')
    expect(s.params!.face).toBe('square')
    expect((s.params!.status as { key: string }).key).toBe('player.status.withLook')
  })

  it('is unchanged without one', () => {
    expect(playerStatus({ id: 'a', source: 'video', kit: true, tpose: false, poseMissing: false }).key).toBe('player.status.withLook')
  })
})
