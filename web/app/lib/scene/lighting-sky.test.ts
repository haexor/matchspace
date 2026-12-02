import { describe, expect, it, vi } from 'vitest'
import * as THREE from 'three'

// 022 US1: the sky light replaces the hemisphere light only when asked. PMREM needs WebGL, so the environment is a stand-in here.
const disposed = vi.fn()
vi.mock('./sky-light', async (importOriginal) => ({
  ...(await importOriginal<typeof import('./sky-light')>()),
  createSkyEnvironment: () => ({ texture: new THREE.Texture(), dispose: disposed }),
}))
const { createLighting } = await import('./lighting')

const walled = { pitch: { length: 105, width: 68, backdrop: { sky: '#f6fdff' } } }
const options = { fog: { near: 70, far: 420 }, skyDome: true, shadow: { mapSize: 4096, far: 400 } }
const renderer = {} as THREE.WebGLRenderer

describe('createLighting with the sky light', () => {
  it('sets the environment, darkens the hemisphere light and keeps the sun', () => {
    const scene = new THREE.Scene()
    const l = createLighting(scene, walled, { ...options, sky: renderer })
    expect(l.sky).toBe(true)
    expect(scene.environment).toBeInstanceOf(THREE.Texture)
    expect(l.hemi.intensity).toBe(0)
    expect(l.sun.intensity).toBe(0.8)
    expect(l.sun.castShadow).toBe(true)
  })

  it('keeps the ground light that unlit photos are matched to', () => {
    const plain = createLighting(new THREE.Scene(), walled, options)
    const sky = createLighting(new THREE.Scene(), walled, { ...options, sky: renderer })
    expect(sky.groundLight.toArray()).toEqual(plain.groundLight.toArray())
  })

  it('leaves today\'s lights without a renderer', () => {
    const scene = new THREE.Scene()
    const l = createLighting(scene, walled, { ...options, sky: null })
    expect(l.sky).toBe(false)
    expect(scene.environment).toBeNull()
    expect(l.hemi.intensity).toBe(3.6)
  })

  it('removes and disposes the environment with the lighting', () => {
    const scene = new THREE.Scene()
    const l = createLighting(scene, walled, { ...options, sky: renderer })
    l.dispose()
    expect(scene.environment).toBeNull()
    expect(disposed).toHaveBeenCalled()
  })
})
