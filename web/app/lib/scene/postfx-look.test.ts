import { describe, expect, it } from 'vitest'
import * as THREE from 'three'
import { bokehUniforms, DEFAULT_POSTFX, focusDistance, passPlan, postfxOptions } from './postfx'
import { LEVELS } from './quality'

// 022 US4 (research R6): the camera look's passes and where they sit in the chain.
describe('passPlan with the camera look', () => {
  it('puts depth of field and bloom in linear light, softness, grain and vignette after the edge smoothing', () => {
    expect(passPlan({ ...DEFAULT_POSTFX, film: true, dof: true }))
      .toEqual(['render', 'ao', 'dof', 'bloom', 'output', 'grade', 'smaa', 'softness', 'grain', 'vignette'])
  })

  it('has no depth of field without it, and none of the look without the stage option', () => {
    expect(passPlan({ ...DEFAULT_POSTFX, film: true, dof: false })).not.toContain('dof')
    for (const quality of ['high', 'standard'] as const) {
      const plain = postfxOptions(true, { ...LEVELS[quality].postfx })!
      expect(passPlan(plain)).toEqual(['render', 'ao', 'output', 'grade', 'smaa'])
    }
  })

  it('has nothing at low (no post-processing, and the level offers no look)', () => {
    expect(LEVELS.low.postfx).toBeNull()
    expect(LEVELS.low.effects.film).toBe(false)
  })
})

describe('depth of field', () => {
  it('focuses where the view centre meets the ground', () => {
    const position = new THREE.Vector3(0, 10, 0)
    expect(focusDistance(position, new THREE.Vector3(0, -1, 1).normalize())).toBeCloseTo(Math.SQRT2 * 10)
    expect(focusDistance(position, new THREE.Vector3(0, 0.2, 1).normalize(), 40)).toBe(40)
  })

  it('blurs less the farther the focus (thin lens near its focus) and limits the blur', () => {
    const focus = { apertureMm: 2, maxBlurPx: 3 }
    const near = bokehUniforms(focus, 10, 30, 16 / 9)
    const far = bokehUniforms(focus, 40, 30, 16 / 9)
    expect(far.aperture).toBeCloseTo(near.aperture / 16)
    expect(near.maxblur).toBeCloseTo(3 / (1080 * 16 / 9))
  })
})
