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
    const texel = (2 * 34) / 2048
    expect(Math.hypot(target.position.x - 10.123, target.position.z + 5.456)).toBeLessThan(texel * 2)
  })

  it('keeps a point of the pitch at the same place within its texel wherever the focus is', () => {
    const scene = new THREE.Scene()
    const lighting = createLighting(scene, { pitch: { length: 105, width: 68 } }, { fog: { near: 70, far: 420 }, skyDome: false, shadow: { mapSize: 2048, far: 400 } })
    const fit = createShadowFit(lighting, 2048)
    const texelPosition = (focus: THREE.Vector3): THREE.Vector2 => {
      fit(focus, 40)
      lighting.sun.updateMatrixWorld()
      lighting.sun.target.updateMatrixWorld()
      lighting.sun.shadow.updateMatrices(lighting.sun)
      const p = new THREE.Vector3(3, 0, 4).project(lighting.sun.shadow.camera)
      return new THREE.Vector2(p.x, p.y).multiplyScalar(2048 / 2)
    }
    const first = texelPosition(new THREE.Vector3(0, 0, 0))
    for (const focus of [new THREE.Vector3(1.234, 0, -0.77), new THREE.Vector3(5.01, 1, 3.33), new THREE.Vector3(-7.7, 1.3, 2.2)]) {
      const moved = texelPosition(focus).sub(first)
      expect(moved.x).toBeCloseTo(Math.round(moved.x), 3)
      expect(moved.y).toBeCloseTo(Math.round(moved.y), 3)
    }
  })
})
