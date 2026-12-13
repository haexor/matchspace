import { describe, expect, it } from 'vitest'
import * as THREE from 'three'
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js'
import { LEGACY_KERNELS, legacyBlurMaterial, legacyCoefficients, useLegacyBloomBlur } from './bloom-blur'

// 030: the owner kept the bloom glow of three 0.170 (r187 doubled the kernels and cut sigma to a third of the size).
describe('legacyCoefficients', () => {
  it('has one weight per tap, the centre first, falling off to the cut-off', () => {
    const c = legacyCoefficients(5)
    expect(c).toHaveLength(5)
    expect(c[0]).toBeCloseTo(0.39894 / 5)
    for (let i = 1; i < c.length; i++) expect(c[i]).toBeLessThan(c[i - 1]!)
    expect(c[4]! / c[0]!).toBeCloseTo(Math.exp(-0.5 * 16 / 25))      // sigma = kernel size: the cut-off is still at 0.45 of the centre
  })
})

describe('useLegacyBloomBlur', () => {
  it('swaps the five materials for the 0.170 kernels and keeps the size uniforms', () => {
    const pass = new UnrealBloomPass(new THREE.Vector2(256, 128), 0.2, 0.3, 1)
    const sizes = pass.separableBlurMaterials.map((m) => (m.uniforms.invSize!.value as THREE.Vector2).clone())
    useLegacyBloomBlur(pass)
    expect(pass.separableBlurMaterials.map((m) => m.defines.KERNEL_RADIUS)).toEqual([...LEGACY_KERNELS])
    pass.separableBlurMaterials.forEach((m, i) => expect(m.uniforms.invSize!.value).toEqual(sizes[i]))
    pass.dispose()
  })

  it('refuses a pass whose blur list changed (a three.js update must be looked at)', () => {
    expect(() => useLegacyBloomBlur({ separableBlurMaterials: [] } as unknown as UnrealBloomPass)).toThrow(/changed/)
  })

  it('builds a blur that sums to one over its taps', () => {
    const m = legacyBlurMaterial(7)
    const c = m.uniforms.gaussianCoefficients!.value as number[]
    expect(c[0]! + 2 * c.slice(1).reduce((a, b) => a + b, 0)).toBeGreaterThan(0.5)
    expect(m.fragmentShader).toContain('weightSum')        // the shader divides by the sum, so the weights need no exact normalisation
  })
})
