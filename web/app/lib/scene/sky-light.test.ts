import { describe, expect, it } from 'vitest'
import * as THREE from 'three'
import { cosineMean, skyRadiance, skySpec } from './sky-light'

// 022 US1 (research R2): the sky light's model and its strength.
const today = { sky: new THREE.Color(0xeaf2ff), ground: new THREE.Color(0x6f7f58), intensity: 3.6 }
const base = { horizon: new THREE.Color('#d5e2ee'), zenith: new THREE.Color('#8fa9c4'), today }
const up = new THREE.Vector3(0, 1, 0)
const down = new THREE.Vector3(0, -1, 0)
const side = new THREE.Vector3(1, 0, 0)
const near = (a: THREE.Color, b: THREE.Color, rel = 0.01) => {
  for (const k of ['r', 'g', 'b'] as const) expect(Math.abs(a[k] - b[k]) / Math.max(b[k], 1e-9)).toBeLessThan(rel)
}

describe('skyRadiance', () => {
  it('follows the CIE overcast sky: the zenith three times as bright as the horizon', () => {
    const spec = { ...skySpec({ ...base, overcast: true, sunDir: null, horizon: new THREE.Color(1, 1, 1), zenith: new THREE.Color(1, 1, 1) }) }
    const zenith = skyRadiance(spec, up)
    const horizon = skyRadiance(spec, new THREE.Vector3(1, 0, 0))
    expect(zenith.r / horizon.r).toBeCloseTo(3, 5)
  })

  it('is brighter towards the sun on a clear day', () => {
    const sun = new THREE.Vector3(1, 0.6, 0).normalize()
    const spec = skySpec({ ...base, overcast: false, sunDir: sun })
    expect(spec.model).toBe('clear')
    const towards = skyRadiance(spec, sun.clone().setY(0.5).normalize())
    const away = skyRadiance(spec, new THREE.Vector3(-1, 0.5, 0).normalize())
    expect(towards.r).toBeGreaterThan(away.r * 1.5)
  })

  it('shows the ground bounce below the horizon', () => {
    const spec = skySpec({ ...base, overcast: true, sunDir: null })
    expect(skyRadiance(spec, down).toArray()).toEqual(today.ground.clone().multiplyScalar(today.intensity / Math.PI).toArray())
  })
})

describe('skySpec', () => {
  it('gives a surface facing up exactly today\'s hemisphere light', () => {
    for (const overcast of [true, false]) {
      const spec = skySpec({ ...base, overcast, sunDir: new THREE.Vector3(-0.42, 0.8, 0.43).normalize() })
      near(cosineMean(spec, up), today.sky.clone().multiplyScalar(today.intensity / Math.PI))
    }
  })

  it('gives a surface facing down today\'s ground light', () => {
    const spec = skySpec({ ...base, overcast: true, sunDir: null })
    near(cosineMean(spec, down), today.ground.clone().multiplyScalar(today.intensity / Math.PI))
  })

  it('lights a vertical surface with a mix of sky and ground, darker than the hemisphere under an overcast sky', () => {
    const spec = skySpec({ ...base, overcast: true, sunDir: null })
    const vertical = cosineMean(spec, side)
    const hemisphere = today.sky.clone().lerp(today.ground, 0.5).multiplyScalar(today.intensity / Math.PI)
    expect(vertical.g).toBeLessThan(hemisphere.g)          // the horizon has a third of the zenith's light (CIE)
    expect(vertical.g).toBeGreaterThan(cosineMean(spec, down).g)
  })

  it('is overcast without a sun direction and never NaN', () => {
    const spec = skySpec({ ...base, overcast: false, sunDir: null })
    expect(spec.model).toBe('overcast')
    expect(spec.scale.toArray().every(Number.isFinite)).toBe(true)
  })
})
