import { describe, expect, it } from 'vitest'
import { presetFor, scenePresets } from './presets'

const presets = { default: 'youth-14-male', built: { 'youth-14-male': { file: 'a' }, 'adult-male': { file: 'b' }, 'adult-female': { file: 'c' } } }

describe('presetFor', () => {
  it('takes the figure the scene names for a team', () => {
    expect(presetFor('opponent', { opponent: { figure: 'adult-female' } }, presets)).toBe('adult-female')
  })

  it('gives the referee an adult unless the scene says otherwise', () => {
    expect(presetFor('referee', {}, presets)).toBe('adult-male')
    expect(presetFor('referee', { referee: { figure: 'adult-female' } }, presets)).toBe('adult-female')
  })

  it('falls back to the default for other teams and for presets that are not built', () => {
    expect(presetFor('own', {}, presets)).toBe('youth-14-male')
    expect(presetFor('own', { own: { figure: 'youth-10-male' } }, presets)).toBe('youth-14-male')
    expect(presetFor('referee', {}, { default: 'youth-14-male', built: { 'youth-14-male': { file: 'a' } } })).toBe('youth-14-male')
    expect(presetFor(undefined, {}, presets)).toBe('youth-14-male')
  })

  it('ignores names that only exist on every object', () => {
    for (const figure of ['constructor', 'toString', '__proto__']) expect(presetFor('own', { own: { figure } }, presets)).toBe('youth-14-male')
  })
})

describe('scenePresets', () => {
  it('lists each needed preset once, the default first', () => {
    expect(scenePresets({ own: {}, opponent: { figure: 'adult-female' }, referee: {} }, presets)).toEqual(['youth-14-male', 'adult-female', 'adult-male'])
  })
})
