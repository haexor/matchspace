import { describe, expect, it } from 'vitest'
import * as THREE from 'three'
import { createLighting } from './lighting'
import { createShadowFit, needsRefit, shadowHalfFor, snapToTexel } from './match-shadow'

describe('shadow fitting', () => {
  it('sizes the shadow camera with the view distance inside fixed limits', () => {
    expect(shadowHalfFor(1)).toBe(9)
    expect(shadowHalfFor(40)).toBeCloseTo(34)
    expect(shadowHalfFor(1000)).toBe(75)
  })

  it('resizes only when the wanted size changed noticeably', () => {
    expect(needsRefit(30, 0)).toBe(true)
    expect(needsRefit(30, 28)).toBe(false)
    expect(needsRefit(30, 20)).toBe(true)
    expect(needsRefit(9, 11)).toBe(true)
  })

  it('snaps to whole texels', () => {
    expect(snapToTexel(1.234, 0.1)).toBeCloseTo(1.2)
    expect(snapToTexel(-0.26, 0.1)).toBeCloseTo(-0.3)
  })

  it('places the sun above the focus and snaps its target to the texel grid', () => {
    const scene = new THREE.Scene()
    const lighting = createLighting(scene, { pitch: { length: 105, width: 68 } }, { fog: { near: 70, far: 420 }, skyDome: false, shadow: { mapSize: 2048, far: 400 } })
    const fit = createShadowFit(lighting, 2048)
    fit(new THREE.Vector3(10.123, 0, -5.456), 40)
    expect(lighting.sun.shadow.camera.right).toBeCloseTo(34)
    expect(lighting.sun.shadow.camera.left).toBeCloseTo(-34)
    const { target, position } = lighting.sun
    expect(position.clone().sub(target.position).length()).toBeCloseTo(200)
    // the target sits on the texel grid of the light's view and stays within a texel of the focus
    const texel = (2 * 34) / 2048
    const u = new THREE.Vector3().crossVectors(lighting.sunDir, new THREE.Vector3(0, 0, 1)).normalize()
    expect(target.position.dot(u) / texel).toBeCloseTo(Math.round(target.position.dot(u) / texel), 6)
    expect(Math.hypot(target.position.x - 10.123, target.position.z + 5.456)).toBeLessThan(texel * 2)
  })
})
