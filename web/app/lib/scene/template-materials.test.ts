import { describe, expect, it } from 'vitest'
import * as THREE from 'three'
import { eyebrowMaterial, FACE_EDGE_BLUR, hairLayers, numberOnShirt, prepareMaterials, tint, withFace } from './template-materials'
import type { StandardMesh } from './template-materials'

function mesh(name: string, material = new THREE.MeshStandardMaterial()): StandardMesh {
  const m = new THREE.SkinnedMesh(new THREE.BufferGeometry(), material) as StandardMesh
  m.name = name
  return m
}

describe('template materials (moved out of template.ts, feature 031)', () => {
  it('tint gives a material the target colour over the typical colour of its texture', () => {
    const material = new THREE.MeshStandardMaterial()
    tint(material, new THREE.Color(0.5, 0.25, 0.1), new THREE.Color(0.5, 0.5, 0.5))
    expect([material.color.r, material.color.g, material.color.b]).toEqual([1, 0.5, 0.2])
    tint(material, null, new THREE.Color(1, 1, 1))
    expect(material.color.r).toBe(1)
  })

  it('hair keeps a cut-out core and adds a blended edge copy that casts no shadow', () => {
    const hair = mesh('Hair_short')
    const edge = hairLayers(hair, new THREE.Color(0.2, 0.1, 0.05), new THREE.Color(0.5, 0.5, 0.5))
    expect(edge).not.toBe(hair)
    expect(edge.material).not.toBe(hair.material)
    expect(edge.material.alphaTest).toBe(0.02)
    expect(edge.material.transparent).toBe(true)
    expect(edge.material.depthWrite).toBe(false)
    expect(edge.castShadow).toBe(false)
    expect(hair.material.color.r).toBeCloseTo(0.4)
  })

  it('eyebrows get their own material in the hair colour towards the skin, and cast no shadow', () => {
    const brows = mesh('Eyebrows')
    const original = brows.material
    eyebrowMaterial(brows, new THREE.Color(0, 0, 0), new THREE.Color(1, 1, 1))
    expect(brows.material).not.toBe(original)
    expect(brows.material.color.r).toBeCloseTo(0.12)
    expect(brows.castShadow).toBe(false)
    const plain = mesh('Eyebrows')
    const before = plain.material.color.clone()
    eyebrowMaterial(plain, undefined, new THREE.Color(1, 1, 1))
    expect(plain.material.color.equals(before)).toBe(true)
  })

  it('the preset materials: skin and garments opaque, eyebrows blended, hair and lashes cut out, eyes opaque', () => {
    const body = mesh('Body'), shirt = mesh('Garment_shirt'), brows = mesh('Eyebrows'), hair = mesh('Hair_short'), lashes = mesh('Eyelashes'), eyes = mesh('Eyes')
    for (const m of [body, shirt]) m.material.transparent = true
    eyes.material.transparent = true
    prepareMaterials({ Body: body, Garment_shirt: shirt, Eyebrows: brows, Hair_short: hair, Eyelashes: lashes, Eyes: eyes }, body)
    expect(body.material.transparent).toBe(false)
    expect(shirt.material.depthWrite).toBe(true)
    expect(brows.material.transparent).toBe(true)
    expect(brows.material.side).toBe(THREE.DoubleSide)
    expect(hair.material.alphaToCoverage).toBe(true)
    expect(hair.material.alphaTest).toBe(0.85)
    expect(lashes.material.alphaTest).toBe(0.15)
    expect(eyes.material.transparent).toBe(false)
  })

  it('the shirt keeps its plain material without a number', () => {
    const material = new THREE.MeshStandardMaterial()
    expect(numberOnShirt(material, null, new THREE.Vector4(), [])).toBe(material)
    expect(material.onBeforeCompile.toString()).toBe(new THREE.MeshStandardMaterial().onBeforeCompile.toString())
  })

  it('the face edge is averaged over neighbouring taps, and blur 0 keeps the cut of before (031 S01)', () => {
    const compile = (feather?: number) => {
      const material = new THREE.MeshStandardMaterial()
      const face = { url: 'f.png', rect: [0.1, 0.1, 0.5, 0.5], target: null, skin: null } as unknown as Parameters<typeof withFace>[1]
      withFace(material, face, { get: () => new Promise(() => {}), settled: async () => {}, dispose: () => {} }, feather)
      const shader = { uniforms: {} as Record<string, { value: unknown }>, vertexShader: '', fragmentShader: '#include <common>\n#include <map_fragment>' }
      material.onBeforeCompile(shader as never, {} as never)
      return shader
    }
    const on = compile(), off = compile(0)
    expect(on.uniforms.faceBlur!.value).toBe(FACE_EDGE_BLUR)
    expect(off.uniforms.faceBlur!.value).toBe(0)
    expect(on.fragmentShader).toContain('for (int i = -2; i <= 2; i++)')
    expect(on.fragmentShader).toContain('faceAlpha = min(faceColour.a, faceAlpha / 25.0)')
  })
})
