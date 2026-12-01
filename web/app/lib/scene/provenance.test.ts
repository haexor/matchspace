import { describe, expect, it } from 'vitest'
import { ATTRIBUTES, originShares, originsOf, sceneOrigins } from './provenance'

const looks = {
  origin: {
    version: 1,
    players: { 'own-6': { skin: { origin: 'measured', source: 'video-calibration' }, faceDetail: { origin: 'image-ai', source: 'ai-front' }, hairStyle: { origin: 'nonsense', source: 'x' } } },
    scene: { light: { origin: 'default', source: 'overcast' } },
  },
}

describe('origins', () => {
  it('reads recorded entries and shows the rest as default/unrecorded', () => {
    const o = originsOf(looks, 'own-6')
    expect(o.skin).toEqual({ origin: 'measured', source: 'video-calibration' })
    expect(o.hairStyle).toEqual({ origin: 'default', source: 'unrecorded' }) // an invalid entry is never trusted
    expect(o.height).toEqual({ origin: 'default', source: 'unrecorded' })
    expect(Object.keys(o)).toHaveLength(ATTRIBUTES.length)
    expect(originsOf(null, 'x').skin.source).toBe('unrecorded')
    expect(sceneOrigins(looks).light.source).toBe('overcast')
    expect(sceneOrigins(looks).pitch.source).toBe('unrecorded')
  })

  it('shares add up to 1 over players and scene attributes', () => {
    const s = originShares(looks, ['own-6', 'own-5'])
    expect(s.measured + s['image-ai'] + s.default).toBeCloseTo(1, 12)
    const total = 2 * ATTRIBUTES.length + 2
    expect(s.measured).toBeCloseTo(1 / total, 12)
    expect(s['image-ai']).toBeCloseTo(1 / total, 12)
  })
})
