// Page hook of the match viewer for the fidelity report (tools/fidelity_report.py; contracts/viewer.md of specs/019). With fidelity=1 the
// page exposes window.__fidelity: the report puts the camera at the video lens (setView), steps to a frame (setFrame), takes the canvas as
// the normal picture, and reads the `ids` passes (capture). Every picture is a pure function of (frame, view, pass, shift): the match scene
// runs in its fidelity mode (match-scene.ts), Math.random is seeded (the ambient occlusion's noise texture), and setFrame resolves only once
// every figure of the frame exists with all its textures.
import * as THREE from 'three'
import { applyIds, legend } from './id-pass'
import type { IdFigure, IdLegend } from './id-pass'

export interface FidelityView {
  /** Three coordinates (x length, y up, z −width). */
  position: [number, number, number]
  quaternion: [number, number, number, number]
  /** Off-axis pinhole: the edges of the picture at distance `near` (metres). */
  frustum: { left: number, right: number, top: number, bottom: number, near: number, far: number }
  /** Render size in CSS pixels (device pixel ratio 1); the page must have exactly this size. */
  width: number
  height: number
}

export type FidelityPass = 'beauty' | 'background'

export interface FidelityHook {
  frames: number
  legend: () => IdLegend
  setView: (view: FidelityView) => void
  shift: (dx: number, dy: number) => void
  /** 'background' hides players and ball in the normal picture (the canvas); 'beauty' shows them. */
  setPass: (pass: FidelityPass) => void
  setFrame: (frame: number) => Promise<void>
  /** Flat id colours of every figure ('ids') or of one ('solo'), as a lossless PNG data url of the view's size. */
  capture: (pass: 'ids' | 'solo', id?: string) => { width: number, height: number, png: string }
}

export interface FidelityScene {
  setFrame: (frame: number) => void
  shift: (dx: number, dy: number) => void
  setHidden: (hidden: boolean) => void
  /** The figures drawn at the moment (entity index or the ball, and the object to draw). */
  figures: () => IdFigure[]
  /** Resolves once the figures of the current frame exist with all their textures. */
  ready: () => Promise<void>
}

export interface FidelityDeps {
  renderer: THREE.WebGLRenderer
  scene: THREE.Scene
  camera: THREE.PerspectiveCamera
  frames: number
  entityIds: readonly string[]
  match: FidelityScene
  /** Waits one drawn frame (tests pass a stub). */
  nextFrame?: () => Promise<void>
}

/** Deterministic random numbers (mulberry32). */
export function seededRandom(seed: number): () => number {
  let a = seed >>> 0
  return () => {
    a = (a + 0x6d2b79f5) >>> 0
    let t = a
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

/** Replaces Math.random for the page (fidelity mode only); returns the undo. */
export function seedMathRandom(seed = 19): () => void {
  const original = Math.random
  Math.random = seededRandom(seed)
  return () => { Math.random = original }
}

/** Puts the camera at the view with an off-axis frustum that survives every later updateProjectionMatrix (resize, mode changes). */
export function applyView(camera: THREE.PerspectiveCamera, view: FidelityView): void {
  const { left, right, top, bottom, near, far } = view.frustum
  if (!(right > left && top > bottom && near > 0 && far > near && view.width > 0 && view.height > 0)) throw new RangeError('fidelity view is not a valid frustum')
  camera.position.set(...view.position)
  camera.quaternion.set(...view.quaternion).normalize()
  camera.near = near
  camera.far = far
  camera.updateProjectionMatrix = function (this: THREE.PerspectiveCamera) {
    this.projectionMatrix.makePerspective(left, right, top, bottom, near, far)
    this.projectionMatrixInverse.copy(this.projectionMatrix).invert()
  }
  camera.updateProjectionMatrix()
  camera.updateMatrixWorld(true)
}

/** Rows of a WebGL read (bottom row first) in image order (top row first). */
export function flipRows(pixels: Uint8Array, width: number, height: number): Uint8ClampedArray<ArrayBuffer> {
  const out = new Uint8ClampedArray(new ArrayBuffer(pixels.length))
  const row = width * 4
  for (let y = 0; y < height; y++) out.set(pixels.subarray((height - 1 - y) * row, (height - y) * row), y * row)
  return out
}

/** Counts the loads of three's default loading manager (textures, images) so that a frame is only taken when none is pending. */
export function trackLoading(manager: THREE.LoadingManager = THREE.DefaultLoadingManager): { pending: () => number } {
  let active = 0
  const start = manager.itemStart.bind(manager)
  const end = manager.itemEnd.bind(manager)
  const error = manager.itemError.bind(manager)
  manager.itemStart = (url) => { active++; start(url) }
  manager.itemEnd = (url) => { active = Math.max(0, active - 1); end(url) }
  manager.itemError = (url) => { error(url) }
  return { pending: () => active }
}

function pngOf(pixels: Uint8ClampedArray<ArrayBuffer>, width: number, height: number): string {
  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = height
  const ctx = canvas.getContext('2d')
  if (!ctx) throw new Error('no 2D canvas for the ids picture')
  ctx.putImageData(new ImageData(pixels, width, height), 0, 0)
  return canvas.toDataURL('image/png')
}

const nextAnimationFrame = () => new Promise<void>((resolve) => requestAnimationFrame(() => resolve()))

export function createFidelityHook(deps: FidelityDeps): FidelityHook {
  const { renderer, scene, camera, match } = deps
  const next = deps.nextFrame ?? nextAnimationFrame
  const ids = legend(deps.entityIds)
  let view: FidelityView | null = null

  function readIds(figures: IdFigure[]) {
    if (!view) throw new Error('setView first')
    const { width, height } = view
    const target = new THREE.WebGLRenderTarget(width, height, { samples: 0, type: THREE.UnsignedByteType, depthBuffer: true })
    const restore = applyIds(scene, figures)
    const previous = renderer.getRenderTarget()
    try {
      renderer.setRenderTarget(target)
      renderer.render(scene, camera) // clears to the black background applyIds set
      const pixels = new Uint8Array(width * height * 4)
      renderer.readRenderTargetPixels(target, 0, 0, width, height, pixels)
      return { width, height, png: pngOf(flipRows(pixels, width, height), width, height) }
    } finally {
      renderer.setRenderTarget(previous)
      restore()
      target.dispose()
    }
  }

  return {
    frames: deps.frames,
    legend: () => ids,
    setView(v) {
      applyView(camera, v)
      view = v
    },
    shift: (dx, dy) => match.shift(dx, dy),
    setPass: (pass) => match.setHidden(pass === 'background'),
    async setFrame(frame) {
      if (!Number.isInteger(frame) || frame < 0 || frame >= deps.frames) throw new RangeError(`frame ${frame} is not in the scene`)
      match.setFrame(frame)
      await next()
      await match.ready()
      await next()
      await next()
    },
    capture(pass, id) {
      const all = match.figures()
      if (pass === 'ids') return readIds(all)
      const index = deps.entityIds.indexOf(id ?? '')
      const one = all.filter((f) => f.entity === index)
      if (index < 0 || one.length === 0) throw new RangeError(`figure ${id} is not drawn in this frame`)
      return readIds(one)
    },
  }
}
