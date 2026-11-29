import { describe, expect, it } from 'vitest'
import { playerStatus, renderStatus } from './status'
import type { StatusInput } from './status'

const base: StatusInput = { id: 'own-6', source: 'video', kit: true, tpose: false, poseMissing: false }
const t = (key: string, params: Record<string, string> = {}) => `${key}(${Object.entries(params).map(([k, v]) => `${k}=${v}`).join(',')})`

describe('playerStatus', () => {
  it('describes face, skin and clothing of a figure with a video texture', () => {
    expect(renderStatus(playerStatus(base), t)).toBe(
      'player.status.withLook(id=own-6,source=player.status.source.video(),clothing=player.status.clothing.kit())',
    )
    expect(renderStatus(playerStatus({ ...base, source: 'videoAndPhoto', kit: false }), t)).toContain('source=player.status.source.videoAndPhoto(),clothing=player.status.clothing.bodyTexture()')
  })

  it('describes a figure without a video texture by its clothing', () => {
    expect(playerStatus({ ...base, source: 'none' }).key).toBe('player.status.noLookKit')
    expect(playerStatus({ ...base, source: 'none', kit: false }).key).toBe('player.status.noLookBody')
  })

  it('reports a missing pose instead of the look, but not in the rest pose', () => {
    expect(playerStatus({ ...base, poseMissing: true }).key).toBe('player.status.poseLoading')
    const rest = playerStatus({ ...base, poseMissing: true, tpose: true })
    expect(rest.key).toBe('player.status.tpose')
    expect(rest.params?.status).toMatchObject({ key: 'player.status.withLook' })
  })
})
