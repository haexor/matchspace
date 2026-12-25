// Keyboard of the play preview: which keys steer the figure, and which key events belong to other controls.

export interface PlayControls {
  /** Desired direction in world coordinates (each key adds 1, the mover limits the length). */
  dx: number
  dz: number
  sprint: boolean
  /** Held, not an edge: the caller turns it into one jump or shot per key press. */
  jump: boolean
  shoot: boolean
}

/** A horizontal direction (world x and z). */
interface Heading {
  x: number
  z: number
}

const down = (keys: ReadonlySet<string>, ...codes: string[]) => (codes.some((code) => keys.has(code)) ? 1 : 0)

/** W A S D (or the arrow keys) relative to the camera: `forward` points away from the viewer, `right` to the viewer's right. */
export function readControls(keys: ReadonlySet<string>, forward: Heading, right: Heading): PlayControls {
  const f = down(keys, 'KeyW', 'ArrowUp') - down(keys, 'KeyS', 'ArrowDown')
  const r = down(keys, 'KeyD', 'ArrowRight') - down(keys, 'KeyA', 'ArrowLeft')
  return {
    dx: forward.x * f + right.x * r,
    dz: forward.z * f + right.z * r,
    sprint: keys.has('ShiftLeft') || keys.has('ShiftRight'),
    jump: keys.has('Space'),
    shoot: keys.has('KeyE'),
  }
}

/** Controls that use keys themselves (typing, the open list of a select, a slider): the figure ignores key presses that start there. */
const OWN_KEYS = 'input, textarea, select, [contenteditable], [role=combobox], [role=listbox], [role=slider]'

/** A switch uses only Space: it keeps the focus after a click, and the other keys must go on steering the figure. */
export function ignoresKeys(target: EventTarget | null, code: string): boolean {
  if (target === null || !('closest' in target) || typeof target.closest !== 'function') return false
  return target.closest(code === 'Space' ? `${OWN_KEYS}, [role=switch]` : OWN_KEYS) !== null
}
