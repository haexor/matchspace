// The shadow map covers only the surroundings of the view target: this keeps it sharp up close.
import * as THREE from 'three'
import type { Lighting } from './lighting'

const MIN_HALF = 9
const MAX_HALF = 75
/** The shadow camera is resized when the wanted size differs by more than this (natural logarithm of the ratio). */
const REFIT_LOG = 0.18

/** Half width of the shadow camera that suits a view from `distance`. */
export const shadowHalfFor = (distance: number): number => THREE.MathUtils.clamp(distance * 0.85, MIN_HALF, MAX_HALF)

/** Whether a shadow camera of half width `current` (0: not set yet) has to be resized to `want`. */
export const needsRefit = (want: number, current: number): boolean => Math.abs(Math.log(want / (current || 1e-3))) > REFIT_LOG

/** `value` snapped to whole texels, otherwise the shadow edges flicker when the camera moves. */
export const snapToTexel = (value: number, texel: number): number => Math.round(value / texel) * texel

/** Returns `update(focus, distance)`: fits the sun's shadow camera around `focus` for a view from `distance`. */
export function createShadowFit(lighting: Lighting, mapSize: number) {
  const { sun, sunDir } = lighting
  // the right and up axis of the shadow camera, as three.js builds them (Matrix4.lookAt with the world's up)
  const u = new THREE.Vector3().crossVectors(new THREE.Vector3(0, 1, 0), sunDir).normalize()
  const v = new THREE.Vector3().crossVectors(sunDir, u).normalize()
  let half = 0
  return function update(focus: THREE.Vector3, distance: number): void {
    const want = shadowHalfFor(distance)
    if (needsRefit(want, half)) {
      half = want
      const c = sun.shadow.camera
      c.left = c.bottom = -half
      c.right = c.top = half
      c.updateProjectionMatrix()
    }
    const texel = (2 * half) / mapSize
    const target = sun.target.position.set(focus.x, 0, focus.z)
    const a = target.dot(u)
    const b = target.dot(v)
    target
      .addScaledVector(u, snapToTexel(a, texel) - a)
      .addScaledVector(v, snapToTexel(b, texel) - b)
    sun.position.copy(sun.target.position).addScaledVector(sunDir, 200)
  }
}
