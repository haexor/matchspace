import { describe, expect, it } from 'vitest'
import * as THREE from 'three'
import { STUDIO, addStudioLights, studioFloor } from './studio'

describe('studio', () => {
  it('sets the background and adds the sky light and a shadow-casting sun', () => {
    const scene = new THREE.Scene()
    const sun = addStudioLights(scene)
    expect((scene.background as THREE.Color).getHexString()).toBe(STUDIO.background.slice(1))
    const hemi = scene.children.find((c): c is THREE.HemisphereLight => c instanceof THREE.HemisphereLight)
    expect(hemi?.intensity).toBe(STUDIO.skyIntensity)
    expect(sun.parent).toBe(scene)
    expect(sun.castShadow).toBe(true)
    expect(sun.intensity).toBe(STUDIO.sunIntensity)
  })

  it('lays the floor flat, in the studio colour, receiving shadows', () => {
    const floor = studioFloor(new THREE.CircleGeometry(1, 8))
    expect(floor.rotation.x).toBeCloseTo(-Math.PI / 2)
    expect(floor.receiveShadow).toBe(true)
    expect(floor.material.color.getHexString()).toBe(STUDIO.floor.slice(1))
    expect(floor.parent).toBeNull()
  })
})
