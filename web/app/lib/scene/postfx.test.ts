import { describe, expect, it } from 'vitest'
import { DEFAULT_POSTFX, occludes, passPlan, postfxOptions, untoned } from './postfx'

describe('postfxOptions', () => {
  it('is null for fx=0 (the renderer draws directly)', () => {
    expect(postfxOptions(false)).toBeNull()
  })

  it('takes the defaults for fx=1 and keeps overrides in range', () => {
    expect(postfxOptions(true)).toEqual(DEFAULT_POSTFX)
    const o = postfxOptions(true, { aoScale: 0.1, aoIntensity: 2, msaa: 3.6 })!
    expect([o.aoScale, o.aoIntensity, o.msaa]).toEqual([0.25, 1, 4])
  })
})

describe('passPlan', () => {
  it('renders, shades, maps tones and smooths edges in this order', () => {
    expect(passPlan(DEFAULT_POSTFX)).toEqual(['render', 'ao', 'output', 'grade', 'smaa'])
  })

  it('leaves out what is switched off', () => {
    expect(passPlan({ ...DEFAULT_POSTFX, ao: false, smaa: false })).toEqual(['render', 'output', 'grade'])
  })
})

describe('occludes', () => {
  it('counts solid meshes only', () => {
    expect(occludes({ isMesh: true, material: { transparent: false, alphaTest: 0 } })).toBe(true)
    expect(occludes({ isMesh: true, material: { alphaTest: 0.5 } })).toBe(false)          // hair cards
    expect(occludes({ isMesh: true, material: { transparent: true } })).toBe(false)
    expect(occludes({ isMesh: true, isSprite: true, material: {} })).toBe(false)          // number labels
    expect(occludes({ isMesh: true, material: [{}, { alphaTest: 0.3 }] })).toBe(false)
    expect(occludes({ material: {} })).toBe(false)                                           // groups
  })
})

describe('untoned', () => {
  /** The low part of three's neutral tone mapping (NeutralToneMapping in tonemapping_pars_fragment): offset from the smallest channel. */
  const neutral = (rgb: number[]) => {
    const x = Math.min(...rgb)
    const offset = x < 0.08 ? x - 6.25 * x * x : 0.04
    return rgb.map((c) => c - offset)
  }

  it('gives back the background colour after the tone mapping', () => {
    for (const rgb of [[0, 0, 0], [0.01, 0.013, 0.02], [0.03, 0.05, 0.2], [0.1, 0.2, 0.3], [0.5, 0.5, 0.5]] as Array<[number, number, number]>) {
      neutral(untoned(rgb)).forEach((c, i) => expect(c).toBeCloseTo(rgb[i]!, 6))
    }
  })

  it('divides by the exposure', () => {
    expect(untoned([0.1, 0.1, 0.1], 2)[0]).toBeCloseTo(0.07)
  })
})
