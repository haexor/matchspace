import { describe, expect, it } from 'vitest'
import * as THREE from 'three'
import { labelFade, labelSize } from './match-actors'

describe('number tags', () => {
  it('fade in between the near distance and 1.7 times as far', () => {
    expect(labelFade(3, 3)).toBe(0)
    expect(labelFade(2, 3)).toBe(0)
    expect(labelFade(3 + 3 * 0.7, 3)).toBe(1)
    expect(labelFade(100, 9)).toBe(1)
    expect(labelFade(3 + 3 * 0.35, 3)).toBeCloseTo(0.5)
  })

  it('stay readable from afar and never get tiny', () => {
    expect(labelSize(5)).toBe(0.3)
    expect(labelSize(100)).toBeCloseTo(1.6)
    expect(THREE.MathUtils.clamp(labelSize(0), 0, 1)).toBe(0.3)
  })
})
