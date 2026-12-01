import { describe, expect, it } from 'vitest'
import { isSlow, LEVELS, lowerLevel, parseQuality } from './quality'

// 019 T052: quality levels and the slow hint.
describe('parseQuality', () => {
  it('reads the level, fx as its alias, standard by default', () => {
    expect(parseQuality('high', null)).toBe('high')
    expect(parseQuality(null, '0')).toBe('low')
    expect(parseQuality(null, '1')).toBe('high')
    expect(parseQuality(null, null)).toBe('standard')
    expect(parseQuality('ultra', null)).toBe('standard')
    expect(parseQuality('standard', '0')).toBe('standard')      // quality wins over fx
  })
})

describe('LEVELS', () => {
  it('maps each level to occlusion resolution, multisampling, shadow map and materials', () => {
    expect(LEVELS.high).toEqual({ postfx: { aoScale: 1, msaa: 4, smaa: true }, shadowMap: 4096, physical: true })
    expect(LEVELS.standard.postfx).toEqual({ aoScale: 0.5, msaa: 2, smaa: true })
    expect(LEVELS.standard.shadowMap).toBe(2048)
    expect(LEVELS.low).toEqual({ postfx: null, shadowMap: 1024, physical: false })
  })
})

describe('slow hint', () => {
  it('needs two slow windows in a row and a lower level', () => {
    expect(isSlow([40], 'high')).toBe(false)
    expect(isSlow([40, 20, 40], 'high')).toBe(false)
    expect(isSlow([20, 40, 36], 'standard')).toBe(true)
    expect(isSlow([40, 40], 'low')).toBe(false)
    expect(lowerLevel('high')).toBe('standard')
    expect(lowerLevel('low')).toBeNull()
  })
})
