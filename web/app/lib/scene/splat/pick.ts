// Which figure a click means. Splats cannot be hit by a ray, so each figure counts as an upright line from its feet to its head.
import * as THREE from 'three'

const HEIGHT = 1.8
const REACH = 0.45

/** Index of the figure the ray passes closest to its camera end, null when it misses them all. `hips`: ground position in x and z. */
export function pickFigure(ray: THREE.Ray, hips: ReadonlyArray<{ x: number, z: number }>): number | null {
  const [feet, head, onRay] = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()]
  let best: number | null = null
  let nearest = Infinity
  hips.forEach(({ x, z }, index) => {
    const apart = ray.distanceSqToSegment(feet.set(x, 0, z), head.set(x, HEIGHT, z), onRay)
    const along = onRay.distanceTo(ray.origin)
    if (apart <= REACH * REACH && along < nearest) [best, nearest] = [index, along]
  })
  return best
}
