// Level of detail of the cloth (025 US3, research R7, FR-011): only the players largest on screen are simulated, the others wear the
// bound kit. A player moving between the two blends over BLEND_SECONDS (the cloth's offset is scaled, `clothLevel`), so the change never
// jumps; a margin keeps a player at the edge of the chosen ones from flipping each frame.
import * as THREE from 'three'

/** Players simulated at once in the match viewer (research R7); the others wear the bound kit. */
export const CLOTH_PLAYERS = 12
/** s: the time a player takes to go from bound to simulated cloth and back. */
export const BLEND_SECONDS = 0.3
/** A player outside the chosen ones replaces the smallest chosen one only when it is this much larger on screen. */
export const MARGIN = 1.25
/** m: radius of the sphere around a player's hips that counts as the player for the view test. */
const REACH = 1

/**
 * The players to simulate: at most `limit` of those with a size above 0, the largest first. The chosen ones of the last frame (`current`)
 * stay unless a player not chosen is MARGIN times larger than the smallest of them.
 */
export function chooseSimulated<K>(sizes: ReadonlyMap<K, number>, current: ReadonlySet<K>, limit: number): Set<K> {
  const chosen = [...current].filter((k) => (sizes.get(k) ?? 0) > 0).sort((a, b) => sizes.get(a)! - sizes.get(b)!) // smallest first
  while (chosen.length > limit) chosen.shift()
  const others = [...sizes.keys()].filter((k) => sizes.get(k)! > 0 && !current.has(k)).sort((a, b) => sizes.get(b)! - sizes.get(a)!) // largest first
  let next = 0
  while (chosen.length < limit && next < others.length) {
    chosen.push(others[next++]!)
    chosen.sort((a, b) => sizes.get(a)! - sizes.get(b)!)
  }
  while (next < others.length && chosen.length > 0 && sizes.get(others[next]!)! > MARGIN * sizes.get(chosen[0]!)!) {
    chosen[0] = others[next++]!
    chosen.sort((a, b) => sizes.get(a)! - sizes.get(b)!)
  }
  return new Set(chosen)
}

/** The blend level (0 bound … 1 simulated) after `dt` seconds towards `wanted`. */
export function blendLevel(level: number, wanted: boolean, dt: number): number {
  const step = Math.max(0, dt) / BLEND_SECONDS
  return wanted ? Math.min(1, level + step) : Math.max(0, level - step)
}

const frustum = new THREE.Frustum(), viewProjection = new THREE.Matrix4(), sphere = new THREE.Sphere()

/** Size on screen of players at the given hips (world): 1 / distance to the camera, 0 outside the view. */
export function screenSizes<K>(camera: THREE.Camera, hips: ReadonlyMap<K, THREE.Vector3>): Map<K, number> {
  camera.updateMatrixWorld()
  frustum.setFromProjectionMatrix(viewProjection.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse))
  const eye = camera.getWorldPosition(new THREE.Vector3()), sizes = new Map<K, number>()
  for (const [key, at] of hips) {
    sphere.set(at, REACH)
    sizes.set(key, frustum.intersectsSphere(sphere) ? 1 / Math.max(0.1, eye.distanceTo(at)) : 0)
  }
  return sizes
}
