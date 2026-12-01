import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { createLighting, measuredIntensities, parseLight } from './lighting'

// 019 T050: meta.light from tools/light_estimate.py.
const measured = { source: 'measured', sun: { azimuthDeg: 90, elevationDeg: 30, spreadDeg: 4, samples: 40 }, ambient: { colour: [1, 1, 1], share: 0.4 } }

describe('parseLight', () => {
  it('turns azimuth and elevation into the sun direction in Three coordinates', () => {
    const l = parseLight(measured)
    expect(l.source).toBe('measured')
    expect(l.sunDir!.x).toBeCloseTo(0)
    expect(l.sunDir!.y).toBeCloseTo(0.5)                   // sin 30°
    expect(l.sunDir!.z).toBeCloseTo(-Math.cos(Math.PI / 6)) // pitch +y is Three −z
    expect(l.skyShare).toBe(0.4)
  })

  it("keeps today's light for a missing, invalid or overcast block", () => {
    expect(parseLight(undefined).source).toBe('default')
    expect(parseLight({ ...measured, sun: { azimuthDeg: 360, elevationDeg: 30 } }).source).toBe('default')
    expect(parseLight({ ...measured, ambient: { share: 1.5 } }).source).toBe('default')
    expect(parseLight({ source: 'default', sun: null, ambient: { share: 1 }, reason: 'no shadows found: overcast' }).sunDir).toBeNull()
  })

  it('keeps a valid grade, drops a broken one', () => {
    const grade = { matrix: [[1, 0, 0], [0, 1, 0], [0, 0, 1]], offset: [0.01, 0, 0] }
    expect(parseLight({ source: 'default', sun: null, grade }).grade).toEqual(grade)
    expect(parseLight({ source: 'default', grade: { matrix: [[1]], offset: [0] } }).grade).toBeNull()
  })
})

describe('measuredIntensities', () => {
  it('keeps the ground irradiance and splits it by the sky share', () => {
    const today = { hemi: 3.6, sun: 0.8, sunUp: 0.8 }
    const { hemi, sun } = measuredIntensities(today, parseLight(measured))
    expect(hemi + sun * 0.5).toBeCloseTo(3.6 + 0.8 * 0.8)
    expect(hemi / (hemi + sun * 0.5)).toBeCloseTo(0.4)
    expect(measuredIntensities(today, parseLight(undefined))).toEqual({ hemi: 3.6, sun: 0.8 })
  })

  it('createLighting points the sun along the measured direction', () => {
    const scene = new THREE.Scene()
    const l = createLighting(scene, { pitch: { length: 105, width: 68 } as never, light: measured }, { fog: { near: 1, far: 2 }, skyDome: false, shadow: { mapSize: 256, far: 10 } })
    expect(l.light.source).toBe('measured')
    expect(l.sunDir.y).toBeCloseTo(0.5)
    l.dispose()
  })
})
