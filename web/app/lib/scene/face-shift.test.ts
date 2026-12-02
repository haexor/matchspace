import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { FACE_SHIFT_GLSL, FACE_SHIFT_LIMIT, faceShift } from './face'

// Owner decision 2026-12-02: the skin of an image-AI face is brought to the tone measured in the video (looks.skinVideo).
const srgb = (r: number, g: number, b: number) => new THREE.Color().setRGB(r / 255, g / 255, b / 255, THREE.SRGBColorSpace)

describe('faceShift', () => {
  it('is the ratio of the measured tone to the face skin per linear channel', () => {
    const skin = srgb(210, 160, 130), target = srgb(105, 70, 50)
    const s = faceShift(target, skin)
    expect(s.x).toBeCloseTo(target.r / skin.r)
    expect(s.y).toBeCloseTo(target.g / skin.g)
    expect(s.z).toBeLessThan(1)
    expect(new THREE.Vector3(skin.r * s.x, skin.g * s.y, skin.b * s.z).distanceTo(new THREE.Vector3(target.r, target.g, target.b))).toBeLessThan(1e-6)
  })

  it('leaves the face as it is without a measured tone or a face skin', () => {
    expect(faceShift(null, srgb(200, 150, 120)).toArray()).toEqual([1, 1, 1])
    expect(faceShift(srgb(100, 70, 50), null).toArray()).toEqual([1, 1, 1])
  })

  it('is limited either way', () => {
    const s = faceShift(srgb(1, 1, 1), srgb(255, 255, 255))
    expect(s.x).toBe(1 / FACE_SHIFT_LIMIT)
  })
})

describe('FACE_SHIFT_GLSL', () => {
  it('declares the uniforms and the shift function the face shader calls', () => {
    expect(FACE_SHIFT_GLSL).toContain('uniform vec3 faceSkin')
    expect(FACE_SHIFT_GLSL).toContain('uniform vec3 faceShift')
    expect(FACE_SHIFT_GLSL).toContain('vec3 faceSkinShift(vec3 colour)')
  })
})
