// Moving over the pitch as over a map: W A S D, dragging with the right button or one finger, zooming towards the pointer,
// turning and tilting with the left button (while walking also without a button), and two fingers to zoom, turn and tilt.
import * as THREE from 'three'
import type { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import type { CameraMode } from '~/lib/query'
import { ignoresKeys, readControls } from '~/lib/play/keys'

/** Camera position and the point it turns around; every move shifts both, so that the viewing direction only changes on purpose. */
export interface View {
  position: THREE.Vector3
  target: THREE.Vector3
}

export interface NavigationOptions {
  /** How far the view's centre may leave the pitch centre (metres, world x and z). */
  bounds: { x: number, z: number }
  mode: () => CameraMode
  /** Dragging or walking in a mode that places the camera itself: the page changes to the free camera, from where it is now. */
  release: () => void
}

/** Flattest ray (height per metre) that still meets the ground: towards the horizon a pixel would otherwise be worth hundreds of metres. */
const MIN_SLOPE = 0.12
/** A pointer movement up to this (pixels) is a click or a tap. */
const DRAG_START = 5
const WALK_PER_DISTANCE = 0.4
const WALK_SPEED = { min: 5, max: 30, sprint: 2.5 }
const WHEEL_SPEED = 0.0015
/** Trackpads report a pinch as small wheel steps with ctrlKey. */
const PINCH_WHEEL_SPEED = 0.01
const WHEEL_LINE_PIXELS = 16
const TILT_SPEED = 0.005
const LOWEST_CAMERA = 0.4
const WALK_KEYS = new Set(['KeyW', 'KeyA', 'KeyS', 'KeyD', 'ShiftLeft', 'ShiftRight'])

const ray = new THREE.Raycaster()
const UP = new THREE.Vector3(0, 1, 0)

/** Where the picture point `ndc` (-1..1) meets the horizontal plane at `height`; on and above the horizon a point far ahead. */
export function groundPoint(camera: THREE.PerspectiveCamera, ndc: THREE.Vector2, height: number, out = new THREE.Vector3()): THREE.Vector3 {
  camera.updateMatrixWorld()
  ray.setFromCamera(ndc, camera)
  const { origin, direction } = ray.ray
  const across = Math.hypot(direction.x, direction.z)
  const above = Math.max(LOWEST_CAMERA, origin.y - height)
  const reach = across < 1e-6 ? 0 : above / Math.max(MIN_SLOPE, -direction.y / across) / across
  return out.set(origin.x + direction.x * reach, height, origin.z + direction.z * reach)
}

/** Scales the distance to `anchor`, which keeps its place in the picture; `scale` below 1 comes closer. Distances stay within `limits`. */
export function zoomAbout(view: View, anchor: THREE.Vector3, scale: number, limits: { min: number, max: number }): void {
  const distance = view.position.distanceTo(view.target)
  // towards an anchor near the ground the camera stops above it; at a higher anchor (a player) it cannot get too low
  const above = view.position.y - anchor.y
  const lowest = anchor.y < LOWEST_CAMERA && above > 0 ? Math.min(1, (LOWEST_CAMERA - anchor.y) / above) : 0
  const k = Math.max(lowest, Math.min(limits.max / distance, Math.max(limits.min / distance, scale)))
  view.position.sub(anchor).multiplyScalar(k).add(anchor)
  view.target.sub(anchor).multiplyScalar(k).add(anchor)
}

/** Turns the view around the vertical axis through `anchor`. */
export function turnAbout(view: View, anchor: THREE.Vector3, angle: number): void {
  view.position.sub(anchor).applyAxisAngle(UP, angle).add(anchor)
  view.target.sub(anchor).applyAxisAngle(UP, angle).add(anchor)
}

/** Moves the view over the ground for `dt` seconds of the held keys, faster from further away. */
export function walk(view: View, camera: THREE.Camera, keys: ReadonlySet<string>, dt: number): void {
  camera.updateMatrixWorld()
  const e = camera.matrixWorld.elements
  // from the camera's right side, which is level in every view, also straight down
  const { dx, dz, sprint } = readControls(keys, { x: e[2]!, z: -e[0]! }, { x: e[0]!, z: e[2]! })
  const length = Math.hypot(dx, dz)
  if (length < 1e-6) return
  const pace = Math.min(WALK_SPEED.max, Math.max(WALK_SPEED.min, view.position.distanceTo(view.target) * WALK_PER_DISTANCE))
  const step = (pace * (sprint ? WALK_SPEED.sprint : 1) * dt) / length
  shift(view, dx * step, dz * step)
}

function shift(view: View, x: number, z: number): void {
  view.position.x += x
  view.position.z += z
  view.target.x += x
  view.target.z += z
}

/** Stops the view's centre at the bounds. A centre that was already outside at `before` may stay there, but not go further out. */
export function keepInside(view: View, bounds: { x: number, z: number }, before: THREE.Vector3): void {
  const { x, z } = view.target
  const within = (value: number, bound: number, was: number) => THREE.MathUtils.clamp(value, Math.min(-bound, was), Math.max(bound, was))
  shift(view, within(x, bounds.x, before.x) - x, within(z, bounds.z, before.z) - z)
}

/** How far ahead (metres) the free camera turns and walks around when it takes over at `height` with the viewing direction's `down` (y): the
 *  ground it looks at, but nearer in a flat view, where the ground is far away and turning would swing the camera across the pitch. */
export function releaseDistance(height: number, down: number): number {
  const reach = Math.max(5, height * 6)
  return down < 0 ? Math.min(reach, -height / down) : reach
}

/** What two fingers did since the last frame: distance ratio, turn on the screen (radians, clockwise) and the shared movement. */
export function pinch(from: [THREE.Vector2, THREE.Vector2], to: [THREE.Vector2, THREE.Vector2]): { scale: number, turn: number, tilt: number } {
  const a = from[1].clone().sub(from[0])
  const b = to[1].clone().sub(to[0])
  const dy0 = to[0].y - from[0].y
  const dy1 = to[1].y - from[1].y
  return {
    scale: a.length() / Math.max(1, b.length()),
    turn: Math.atan2(a.x * b.y - a.y * b.x, a.dot(b)),
    // only what both fingers moved the same way tilts; fingers moving apart zoom
    tilt: dy0 * dy1 > 0 ? Math.sign(dy0) * Math.min(Math.abs(dy0), Math.abs(dy1)) : 0,
  }
}

interface Pointer {
  /** Now, and as of the last frame (pixels in the window). */
  at: THREE.Vector2
  before: THREE.Vector2
  /** A mouse drag that turns the view instead of moving it. */
  turns: boolean
}

export function createPitchNavigation(camera: THREE.PerspectiveCamera, controls: OrbitControls, canvas: HTMLElement, options: NavigationOptions) {
  // all input is handled here; the controls only turn, tilt and keep their limits
  controls.mouseButtons = { LEFT: null, MIDDLE: null, RIGHT: null }
  controls.touches = { ONE: null, TWO: null }
  controls.enableZoom = false

  const view: View = { position: camera.position, target: controls.target }
  const keys = new Set<string>()
  const pointers = new Map<number, Pointer>()
  const from = new THREE.Vector3()
  const to = new THREE.Vector3()
  const ndc = new THREE.Vector2()
  /** The mouse without a button: where it was, and how far it moved since the last frame (pixels). */
  const hover = { last: null as THREE.Vector2 | null, moved: new THREE.Vector2() }
  /** The view's centre after the last update in the free camera; null: another mode placed it since. */
  let settled: THREE.Vector3 | null = null
  let dragging = false

  const ground = (at: THREE.Vector2, out: THREE.Vector3) => {
    const r = canvas.getBoundingClientRect()
    ndc.set(((at.x - r.left) / r.width) * 2 - 1, 1 - ((at.y - r.top) / r.height) * 2)
    return groundPoint(camera, ndc, 0, out)
  }
  /** What a zoom or turn at `at` keeps in place: the followed player, else the ground there. */
  const anchor = (at: THREE.Vector2) => (options.mode() === 'follow' ? from.copy(controls.target) : ground(at, from))
  const zoom = (at: THREE.Vector2, scale: number) => zoomAbout(view, anchor(at), scale, { min: controls.minDistance, max: controls.maxDistance })
  /** Turns and tilts by a mouse movement in pixels: the canvas height is a full turn. */
  const turnBy = (x: number, y: number) => {
    const perPixel = (2 * Math.PI) / canvas.clientHeight
    controls.rotateLeft(x * perPixel)
    controls.rotateUp(y * perPixel)
  }
  const isWalking = () => [...keys].some((code) => !code.startsWith('Shift'))
  const toFree = () => { if (options.mode() !== 'free') options.release() }

  const onDown = (e: PointerEvent) => {
    // a capture that fails (the pointer is already gone) only loses the drag outside the canvas
    try { canvas.setPointerCapture(e.pointerId) } catch { /* see above */ }
    const at = new THREE.Vector2(e.clientX, e.clientY)
    pointers.set(e.pointerId, { at, before: at.clone(), turns: e.pointerType !== 'touch' && e.button !== 2 })
    dragging = false
  }
  const onMove = (e: PointerEvent) => {
    pointers.get(e.pointerId)?.at.set(e.clientX, e.clientY)
    if (e.pointerType === 'touch') return
    // with a button held the movement belongs to a drag, here or in the page (the timeline)
    if (hover.last && e.buttons === 0 && isWalking()) hover.moved.add(ndc.set(e.clientX, e.clientY).sub(hover.last))
    hover.last = (hover.last ?? new THREE.Vector2()).set(e.clientX, e.clientY)
  }
  const onUp = (e: PointerEvent) => {
    if (!pointers.has(e.pointerId)) return
    onMove(e)
    applyPointers() // what moved since the last frame
    pointers.delete(e.pointerId)
    dragging = false
  }
  const onCancel = (e: PointerEvent) => { // its position may be 0, 0: not a movement
    pointers.delete(e.pointerId)
    dragging = false
  }
  const onWheel = (e: WheelEvent) => {
    e.preventDefault()
    if (options.mode() === 'fp') return
    if (options.mode() === 'broadcast') options.release()
    const steps = e.deltaY * (e.deltaMode === WheelEvent.DOM_DELTA_LINE ? WHEEL_LINE_PIXELS : 1)
    const pinching = e.ctrlKey && Math.abs(steps) < 50
    const pixels = e.deltaMode === WheelEvent.DOM_DELTA_PAGE && !pinching ? e.deltaY * canvas.clientHeight : steps
    zoom(new THREE.Vector2(e.clientX, e.clientY), Math.exp(pixels * (pinching ? PINCH_WHEEL_SPEED : WHEEL_SPEED)))
  }
  const onContextMenu = (e: Event) => e.preventDefault() // the right button moves
  const onKeyDown = (e: KeyboardEvent) => {
    if (e.ctrlKey || e.metaKey || e.altKey || !WALK_KEYS.has(e.code) || ignoresKeys(e.target, e.code)) return
    keys.add(e.code)
  }
  const onKeyUp = (e: KeyboardEvent) => { keys.delete(e.code) }
  /** The mouse was elsewhere meanwhile: its next position is not a movement. */
  const forgetMouse = () => { hover.last = null }
  const onPointerOut = (e: PointerEvent) => { if (!e.relatedTarget) forgetMouse() } // left the window
  const onBlur = () => {
    keys.clear() // a key released in another window never reports back
    forgetMouse()
  }

  function applyPointers(): void {
    const [first, second, ...others] = [...pointers.values()]
    for (const other of others) other.before.copy(other.at) // so that it does not jump when it takes over
    if (!first) return
    if (options.mode() === 'fp') { // through the eyes of a player a drag looks around (match-scene.ts)
      for (const pointer of pointers.values()) pointer.before.copy(pointer.at)
      return
    }
    if (second) {
      if (options.mode() === 'broadcast') {
        if ([first, second].every((p) => p.at.distanceTo(p.before) <= DRAG_START)) return // a tap with two fingers
        options.release()
      }
      const { scale, turn, tilt } = pinch([first.before, second.before], [first.at, second.at])
      const middle = first.at.clone().add(second.at).multiplyScalar(0.5)
      if (options.mode() === 'free') {
        // the ground follows the fingers sideways; up and down tilts instead
        const moved = middle.x - (first.before.x + second.before.x) / 2
        ground(new THREE.Vector2(middle.x - moved, middle.y), from).sub(ground(middle, to))
        shift(view, from.x, from.z)
      }
      zoom(middle, scale)
      turnAbout(view, anchor(middle), turn)
      if (tilt) controls.rotateUp(tilt * TILT_SPEED)
      second.before.copy(second.at)
    } else {
      if (!dragging && first.at.distanceTo(first.before) <= DRAG_START) return
      if (!dragging) {
        dragging = true
        // turning keeps following the player, moving does not
        if (!first.turns || options.mode() !== 'follow') toFree()
      }
      if (first.turns) {
        turnBy(first.at.x - first.before.x, first.at.y - first.before.y)
      } else {
        ground(first.before, from).sub(ground(first.at, to))
        shift(view, from.x, from.z)
      }
    }
    first.before.copy(first.at)
  }

  canvas.addEventListener('pointerdown', onDown)
  canvas.addEventListener('contextmenu', onContextMenu)
  window.addEventListener('pointermove', onMove)
  window.addEventListener('pointerup', onUp)
  window.addEventListener('pointercancel', onCancel)
  window.addEventListener('pointerout', onPointerOut)
  canvas.addEventListener('wheel', onWheel, { passive: false })
  window.addEventListener('keydown', onKeyDown)
  window.addEventListener('keyup', onKeyUp)
  window.addEventListener('blur', onBlur)

  return {
    /** Applies the input since the last frame; call it before the controls are updated. */
    update(dt: number): void {
      applyPointers()
      if (isWalking()) {
        toFree()
        walk(view, camera, keys, dt)
        turnBy(hover.moved.x, hover.moved.y)
      }
      hover.moved.set(0, 0)
      if (options.mode() !== 'free') {
        settled = null
        return
      }
      keepInside(view, options.bounds, settled ?? view.target)
      settled = (settled ?? new THREE.Vector3()).copy(view.target)
    },
    dispose(): void {
      canvas.removeEventListener('pointerdown', onDown)
      canvas.removeEventListener('contextmenu', onContextMenu)
      window.removeEventListener('pointermove', onMove)
      window.removeEventListener('pointerup', onUp)
      window.removeEventListener('pointercancel', onCancel)
      window.removeEventListener('pointerout', onPointerOut)
      canvas.removeEventListener('wheel', onWheel)
      window.removeEventListener('keydown', onKeyDown)
      window.removeEventListener('keyup', onKeyUp)
      window.removeEventListener('blur', onBlur)
    },
  }
}
