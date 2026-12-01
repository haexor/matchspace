import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { skinMaterial } from './fabric'

// 019 T057: the template skin brings normal and roughness maps (tools/template_skin.py); the viewer keeps them.
describe('skinMaterial maps', () => {
  it('keeps the normal and roughness maps of the glTF material, the roughness map at factor 1', () => {
    const normal = new THREE.Texture(), rough = new THREE.Texture()
    const source = new THREE.MeshStandardMaterial({ normalMap: normal, roughnessMap: rough, normalScale: new THREE.Vector2(0.8, 0.8) })
    const skin = skinMaterial(source)
    expect(skin.normalMap).toBe(normal)
    expect(skin.roughnessMap).toBe(rough)
    expect(skin.roughness).toBe(1)
    expect(skin.normalScale.x).toBeCloseTo(0.8)
  })

  it('keeps the fixed roughness without a map', () => {
    const skin = skinMaterial(new THREE.MeshStandardMaterial())
    expect(skin.roughnessMap).toBeNull()
    expect(skin.roughness).toBeGreaterThan(0.3)
    expect(skin.roughness).toBeLessThan(0.8)
  })
})
