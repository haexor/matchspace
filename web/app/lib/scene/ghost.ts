// The previous motion drawn as a ghost (page /compare): the same figure, see-through, drawn after the current one and without
// writing depth, so the current figure stays solid and both are visible where they overlap.
import * as THREE from 'three'

export const GHOST_OPACITY = 0.35
/** Tint of the ghost (multiplied into the colour): the previous motion reads as a cool shadow next to the solid figure. */
export const GHOST_TINT = new THREE.Color(0.55, 0.75, 1)
/** Drawn after the solid figure. */
export const GHOST_ORDER = 10

type WithMaterial = THREE.Object3D & { material?: THREE.Material | THREE.Material[] }

/** Makes every mesh below `root` a ghost: its own material copies (the figure's materials are shared with other figures),
 *  transparent at `opacity`, no depth write, drawn late, casting no shadow. Returns the copied materials (to dispose). */
export function makeGhost(root: THREE.Object3D, opacity = GHOST_OPACITY): THREE.Material[] {
  const made: THREE.Material[] = []
  const copy = (m: THREE.Material): THREE.Material => {
    const c = m.clone()
    // clone() leaves the shader changes behind (kit, creases, cloth, face); without them the ghost shows another figure
    c.onBeforeCompile = m.onBeforeCompile
    c.customProgramCacheKey = m.customProgramCacheKey
    c.transparent = true
    c.opacity = Math.min(c.opacity, 1) * opacity
    c.depthWrite = false
    if ('color' in c && c.color instanceof THREE.Color) c.color.multiply(GHOST_TINT)
    made.push(c)
    return c
  }
  root.traverse((o: WithMaterial) => {
    if (!o.material) return
    o.material = Array.isArray(o.material) ? o.material.map(copy) : copy(o.material)
    o.renderOrder = GHOST_ORDER
    o.castShadow = false
  })
  return made
}
