import { describe, expect, it } from 'vitest'
import * as THREE from 'three'
import { GHOST_OPACITY, GHOST_ORDER, GHOST_TINT, makeGhost } from './ghost'

describe('makeGhost', () => {
  it('copies the materials and makes them see-through without depth write', () => {
    const shared = new THREE.MeshStandardMaterial()
    const root = new THREE.Group()
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(), shared)
    mesh.castShadow = true
    root.add(mesh)
    const solid = new THREE.Mesh(new THREE.BoxGeometry(), shared)   // the current figure uses the same material
    const made = makeGhost(root)
    expect(made).toHaveLength(1)
    const m = mesh.material as THREE.Material
    expect(m).not.toBe(shared)
    expect(m.transparent).toBe(true)
    expect(m.opacity).toBeCloseTo(GHOST_OPACITY)
    expect(m.depthWrite).toBe(false)
    expect(mesh.renderOrder).toBe(GHOST_ORDER)
    expect((m as THREE.MeshStandardMaterial).color.equals(GHOST_TINT)).toBe(true)   // white tinted
    expect(mesh.castShadow).toBe(false)
    expect(solid.material).toBe(shared)
    expect(shared.transparent).toBe(false)
  })

  it('keeps the shader changes of the material', () => {
    const shared = new THREE.MeshStandardMaterial()
    shared.onBeforeCompile = () => {}
    shared.customProgramCacheKey = () => 'kit'
    const [made] = makeGhost(new THREE.Mesh(new THREE.BoxGeometry(), shared))
    expect(made!.onBeforeCompile).toBe(shared.onBeforeCompile)
    expect(made!.customProgramCacheKey()).toBe('kit')
  })

  it('handles meshes with several materials', () => {
    const root = new THREE.Mesh(new THREE.BoxGeometry(), [new THREE.MeshBasicMaterial(), new THREE.MeshBasicMaterial({ opacity: 0.5, transparent: true })])
    makeGhost(root)
    const [a, b] = root.material as THREE.Material[]
    expect(a!.opacity).toBeCloseTo(GHOST_OPACITY)
    expect(b!.opacity).toBeCloseTo(0.5 * GHOST_OPACITY)
  })
})
