import { describe, expect, it } from 'vitest'
import * as THREE from 'three'
import { SKIN_WRAP, skinLightChunk, transmission, wrappedDiffuse } from './skin-light'

// 022 US2 (research R3): light entering the skin keeps the skin's tone and only changes where the light falls.
/** Mean of a diffuse factor over light directions spread evenly on the sphere (normal fixed at +y). */
function sphereMean(f: (nl: number) => number, steps = 4000): number {
  let sum = 0
  for (let i = 0; i < steps; i++) sum += f(-1 + (2 * (i + 0.5)) / steps)      // cos θ uniform on [-1, 1] = uniform on the sphere
  return sum / steps
}

describe('wrappedDiffuse', () => {
  it('is plain Lambert without wrap', () => {
    expect(wrappedDiffuse(0.6, 0)).toBeCloseTo(0.6)
    expect(wrappedDiffuse(-0.2, 0)).toBe(0)
  })

  it('keeps the energy of Lambert over all light directions for every channel (tone unchanged)', () => {
    const lambert = sphereMean((nl) => Math.max(0, nl))
    for (const w of [SKIN_WRAP.x, SKIN_WRAP.y, SKIN_WRAP.z]) {
      expect(Math.abs(sphereMean((nl) => wrappedDiffuse(nl, w)) / lambert - 1)).toBeLessThan(0.01)
    }
  })

  it('reaches furthest past the shadow edge in the red', () => {
    expect(SKIN_WRAP.x).toBeGreaterThan(SKIN_WRAP.y)
    expect(SKIN_WRAP.y).toBeGreaterThanOrEqual(SKIN_WRAP.z)
    expect(wrappedDiffuse(-0.2, SKIN_WRAP.x)).toBeGreaterThan(0)
    expect(wrappedDiffuse(-0.2, SKIN_WRAP.z)).toBe(0)
  })
})

describe('transmission', () => {
  const normal = new THREE.Vector3(0, 0, 1)
  const toEye = new THREE.Vector3(0, 0, 1)

  it('is zero when the light comes from the viewer\'s side', () => {
    expect(transmission(toEye, new THREE.Vector3(0, 0, 1), normal, 1)).toBe(0)
  })

  it('glows when the light is behind the thin part', () => {
    expect(transmission(toEye, new THREE.Vector3(0, 0, -1), normal, 1)).toBeGreaterThan(0.1)
  })

  it('scales with thickness and is off where the body is thick', () => {
    const back = new THREE.Vector3(0, 0, -1)
    expect(transmission(toEye, back, normal, 0.5)).toBeCloseTo(transmission(toEye, back, normal, 1) / 2)
    expect(transmission(toEye, back, normal, 0)).toBe(0)
  })
})

describe('skinLightChunk', () => {
  it('replaces the direct diffuse of three.js once', () => {
    const chunk = skinLightChunk()
    expect(chunk).toContain('skinWrap')
    expect(chunk).toContain('vSkinThickness')
    expect(chunk).not.toContain('reflectedLight.directDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );')
  })

  it('refuses a chunk without the line it replaces (a three.js update must be looked at)', () => {
    expect(() => skinLightChunk('void main() {}')).toThrow(/changed/)
  })
})
