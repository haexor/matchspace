import { describe, expect, it } from 'vitest'
import * as THREE from 'three'
import { createLighting } from './lighting'

const open = { pitch: { length: 105, width: 68 } }
const walled = { pitch: { length: 105, width: 68, backdrop: { sky: '#f6fdff' } } }
const options = { fog: { near: 70, far: 420 }, skyDome: true, shadow: { mapSize: 4096, far: 400 } }

describe('createLighting', () => {
  it('lights a pitch without a backdrop as a sunny day', () => {
    const scene = new THREE.Scene()
    const l = createLighting(scene, open, options)
    expect(l.overcast).toBe(false)
    expect(l.hemi.intensity).toBe(2.5)
    expect(l.sun.intensity).toBe(2.7)
    expect((scene.background as THREE.Color).getHexString()).toBe('d5e2ee')
  })

  it('lights a scene with a backdrop as an overcast day and takes the horizon from it', () => {
    const scene = new THREE.Scene()
    const l = createLighting(scene, walled, options)
    expect(l.overcast).toBe(true)
    expect(l.hemi.intensity).toBe(3.6)
    expect(l.sun.intensity).toBe(0.8)
    expect((scene.background as THREE.Color).getHexString()).toBe('f6fdff')
  })

  it('gives the brightness of a horizontal surface under that light', () => {
    const l = createLighting(new THREE.Scene(), walled, options)
    const expected = new THREE.Color(0xeaf2ff).multiplyScalar(3.6 / Math.PI).add(new THREE.Color(0xfff3e0).multiplyScalar(0.8 * l.sunDir.y / Math.PI))
    expect(l.groundLight.toArray()).toEqual(expected.toArray())
    expect(l.sunDir.length()).toBeCloseTo(1)
  })

  it('adds the sky dome only when asked and sets the haze and shadow of the caller', () => {
    const scene = new THREE.Scene()
    const l = createLighting(scene, open, { fog: { near: 90, far: 420 }, skyDome: false, shadow: { mapSize: 2048, far: 120, half: 14 } })
    expect(l.skyDome).toBeNull()
    expect(scene.children.some((c) => c instanceof THREE.Mesh)).toBe(false)
    const fog = scene.fog as THREE.Fog
    expect([fog.near, fog.far]).toEqual([90, 420])
    expect(l.sun.shadow.mapSize.x).toBe(2048)
    const c = l.sun.shadow.camera
    expect([c.left, c.right, c.top, c.bottom, c.far]).toEqual([-14, 14, 14, -14, 120])
    expect(createLighting(new THREE.Scene(), open, options).skyDome).toBeInstanceOf(THREE.Mesh)
  })
})
