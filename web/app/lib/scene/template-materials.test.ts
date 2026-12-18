import { describe, expect, it } from 'vitest'
import * as THREE from 'three'
import { eyebrowMaterial, hairLayers, numberOnShirt, prepareMaterials, tint, withFace } from './template-materials'
import type { FaceTextures } from './face'
import type { AvatarFace } from './template'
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

  it('wet eyes (031 S02): a clear coat material with a warm white and a limbal ring; without the physical shading the eyes stay as before', () => {
    const plain = mesh('Eyes'), wet = mesh('Eyes'), body = mesh('Body')
    prepareMaterials({ Body: body, Eyes: plain }, body)
    prepareMaterials({ Body: body, Eyes: wet }, body, true)
    expect(plain.material.type).toBe('MeshStandardMaterial')
    expect(plain.material.customProgramCacheKey()).toBe('matchspace-template-eyes')
    expect(wet.material.type).toBe('MeshPhysicalMaterial')
    const coat = wet.material as THREE.MeshPhysicalMaterial
    expect(coat.clearcoat).toBe(1)
    expect(coat.clearcoatRoughness).toBeLessThanOrEqual(0.1)
    expect(coat.transparent).toBe(false)
    const shader = { uniforms: {} as Record<string, { value: unknown }>, vertexShader: '', fragmentShader: '#include <common>\n#include <map_fragment>' }
    wet.material.onBeforeCompile(shader as never, {} as never)
    expect(shader.uniforms.uLimbal!.value).toBeGreaterThan(0)
    expect(shader.fragmentShader).toContain('uSclera')
    const old = { uniforms: {} as Record<string, { value: unknown }>, vertexShader: '', fragmentShader: '#include <common>\n#include <map_fragment>' }
    plain.material.onBeforeCompile(old as never, {} as never)
    expect(old.uniforms.uLimbal!.value).toBe(0)
  })

  it('the face image is lifted over the eyes to the skin colour, so the template brows are the only brows', () => {
    const material = new THREE.MeshStandardMaterial()
    const faces: FaceTextures = { get: () => new Promise(() => {}), settled: async () => {}, dispose: () => {} }
    withFace(material, { url: 'x.png', rect: [0, 0, 1, 1], skin: new THREE.Color(0.5, 0.4, 0.3) } as unknown as AvatarFace, faces)
    const shader = { uniforms: {} as Record<string, { value: unknown }>, fragmentShader: '#include <common>\n#include <map_fragment>' }
    material.onBeforeCompile(shader as never, null as never)
    expect(shader.uniforms.faceBrowLift!.value).toBeGreaterThan(0)
    expect(shader.fragmentShader).toContain('browZone')
    expect(shader.fragmentShader).toContain('uniform float faceBrowLift')
  })
})
