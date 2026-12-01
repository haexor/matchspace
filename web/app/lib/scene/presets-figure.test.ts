import { describe, expect, it } from 'vitest'
import { presetFor, scenePresets } from './presets'

const presets = { default: 'youth-14-male', built: { 'youth-14-male': { file: 'a' }, 'youth-14-male-slim': { file: 's' }, 'adult-male': { file: 'b' } } }

describe('the player\'s own figure (girth class, entities[].figure)', () => {
  it('comes before the team\'s preset', () => {
    expect(presetFor('own', {}, presets, 'youth-14-male-slim')).toBe('youth-14-male-slim')
    expect(presetFor('opponent', { opponent: { figure: 'adult-male' } }, presets, 'youth-14-male-slim')).toBe('youth-14-male-slim')
  })

  it('is ignored when it is not built', () => {
    expect(presetFor('own', {}, presets, 'youth-14-male-broad')).toBe('youth-14-male')
    expect(presetFor('referee', {}, presets, 'youth-14-male-broad')).toBe('adult-male')
    expect(presetFor('own', {}, presets, '__proto__')).toBe('youth-14-male')
  })

  it('loads only the figures a scene uses', () => {
    expect(scenePresets({ own: {} }, presets, ['youth-14-male-slim', 'youth-14-male-broad', null, undefined, 'youth-14-male-slim']))
      .toEqual(['youth-14-male', 'youth-14-male-slim'])
    expect(scenePresets({ own: {} }, presets)).toEqual(['youth-14-male'])
  })
})
