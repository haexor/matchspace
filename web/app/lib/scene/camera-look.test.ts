import { describe, expect, it } from 'vitest'
import { DEFAULT_LOOK, LOOK_PARTS, loadStoredLook, readCameraLook, releaseAddress, resolveParts, saveStoredLook, softnessTexels, vignetteFactor } from './camera-look'
import type { PartsInput } from './camera-look'
import { LEVELS } from './quality'

// 022 US4 (research R6, data-model CameraLook): the source camera's look, read from meta and switched per part.
describe('readCameraLook', () => {
  it('gives the defaults for a missing block', () => {
    expect(readCameraLook(undefined)).toEqual(DEFAULT_LOOK)
    expect(readCameraLook('nonsense')).toEqual(DEFAULT_LOOK)
  })

  it('clamps every field to the data-model ranges', () => {
    const look = readCameraLook({
      softness: 5, noise: 1, vignette: 0.9, shutter: 1,
      bloom: { threshold: 0.1, strength: 3, radius: -1 },
      focus: { apertureMm: -2, maxBlurPx: -1 }, source: 'video',
    }, 25)
    expect(look.softness).toBe(2)
    expect(look.noise).toBe(0.1)
    expect(look.vignette).toBe(0.5)
    expect(look.shutter).toBeCloseTo(1 / 25)
    expect(look.bloom).toEqual({ threshold: 0.8, strength: 1, radius: 0 })
    expect(look.focus).toEqual({ apertureMm: 0, maxBlurPx: 0 })
    expect(look.source).toBe('video')
    expect(readCameraLook({ softness: -1, bloom: { threshold: 9 } }).softness).toBe(0)
    expect(readCameraLook({ bloom: { threshold: 9 } }).bloom.threshold).toBe(1.5)
  })

  it('keeps measured values in range and replaces what is no number', () => {
    const look = readCameraLook({ softness: 0.9, noise: 'x', shutter: 0.01 }, 25)
    expect(look.softness).toBe(0.9)
    expect(look.noise).toBe(DEFAULT_LOOK.noise)
    expect(look.shutter).toBe(0.01)
    expect(look.source).toBe('default')
  })
})

describe('resolveParts', () => {
  const base: PartsInput = { effects: LEVELS.high.effects, film: true, fidelity: false, address: {}, stored: {}, ui: true }
  const on = (input: Partial<PartsInput>) => LOOK_PARTS.filter((p) => resolveParts({ ...base, ...input })[p])

  it('auto follows the level: all but depth of field on high and standard, nothing on low', () => {
    expect(on({})).toEqual(['softness', 'grain', 'bloom', 'vignette'])
    expect(on({ effects: LEVELS.standard.effects })).toEqual(['softness', 'grain', 'bloom', 'vignette'])
    expect(on({ effects: LEVELS.low.effects })).toEqual([])
  })

  it('fidelity=1 and film=0 switch every part off, whatever else is set', () => {
    expect(on({ fidelity: true, address: { grain: true } })).toEqual([])
    expect(on({ film: false, stored: { bloom: 'on' } })).toEqual([])
  })

  it('takes the stored choice, but not with ui=0', () => {
    expect(on({ stored: { grain: 'off', bloom: 'auto' } })).not.toContain('grain')
    expect(on({ stored: { grain: 'off' }, ui: false })).toContain('grain')
  })

  it('switches depth of field on at high when the viewer asks for it, never at standard', () => {
    expect(on({ stored: { dof: 'on' } })).toContain('dof')
    expect(on({ effects: LEVELS.standard.effects, stored: { dof: 'on' } })).not.toContain('dof')
  })

  it('lets the address win over the stored choice', () => {
    expect(on({ stored: { grain: 'off' }, address: { grain: true } })).toContain('grain')
    expect(on({ address: { dof: true } })).toContain('dof')
  })
})

describe('releaseAddress', () => {
  const address = { all: false, parts: { grain: false, bloom: true } }

  it('takes only the switched part out, so the stored choice counts again', () => {
    const released = releaseAddress(address, 'grain')
    expect(released).toEqual({ address: { all: false, parts: { bloom: true } }, param: 'film.grain' })
    const parts = resolveParts({ effects: LEVELS.high.effects, film: true, fidelity: false, address: released.address.parts, stored: { grain: 'on' }, ui: true })
    expect(parts.grain).toBe(true)
  })

  it('takes the whole look out and leaves the parts', () => {
    expect(releaseAddress(address, null)).toEqual({ address: { all: null, parts: address.parts }, param: 'film' })
    expect(address.all).toBe(false)
  })
})

describe('stored look', () => {
  it('reads a missing or broken entry as everything on auto', () => {
    expect(loadStoredLook(null)).toEqual({ all: true, parts: {} })
    expect(loadStoredLook({ getItem: () => '{oops' })).toEqual({ all: true, parts: {} })
    expect(loadStoredLook({ getItem: () => { throw new Error('denied') } })).toEqual({ all: true, parts: {} })
  })

  it('keeps valid parts and drops the rest', () => {
    const map = new Map<string, string>()
    saveStoredLook({ setItem: (k, v) => map.set(k, v) }, { all: false, parts: { grain: 'off', dof: 'on' } })
    const raw = JSON.parse([...map.values()][0]!)
    raw.parts.bogus = 'on'
    raw.parts.bloom = 'maybe'
    expect(loadStoredLook({ getItem: () => JSON.stringify(raw) })).toEqual({ all: false, parts: { grain: 'off', dof: 'on' } })
  })
})

describe('shader helpers', () => {
  it('darkens the corners by the amount and leaves the centre', () => {
    expect(vignetteFactor(0.5, 0.5, 0.2)).toBe(1)
    expect(vignetteFactor(0, 0, 0.2)).toBeCloseTo(0.8)
    expect(vignetteFactor(1, 0.5, 0.2)).toBeCloseTo(0.9)
  })

  it('scales the softness from 1080 lines to the picture', () => {
    expect(softnessTexels(1, 1080)).toBe(1)
    expect(softnessTexels(1, 2160)).toBe(2)
  })
})
