// The photorealistic viewer for any application: give it an element and where the files of a scene come from. Without Vue, so that the
// page here and vereinsfunk show a scene with the same code. Only three is needed beside this folder.
import * as THREE from 'three'
import { loadCameraPath } from './scene/camera-path'
import { loadFigure, loadScene } from './scene/splat/files'
import type { FigureData, PhotorealScene } from './scene/splat/files'
import { createPhotorealScene } from './scene/splat/photoreal-scene'
import type { PhotorealOptions, PhotorealState, PhotorealView } from './scene/splat/photoreal-scene'

export { PHOTOREAL_MODES, isPhotorealMode } from './scene/splat/options'
export type { PhotorealMode } from './scene/splat/options'
export type { PhotorealScene, PhotorealState, PhotorealView }

export interface SceneSource {
  /** Address of the folder of the scene, ending in "/". */
  base: string
  /** Used for every file, for example to add an access token. It has to pass on the headers it is given (byte ranges). */
  fetch?: typeof fetch
}

export interface ViewerOptions extends Partial<PhotorealState> {
  /** Id of the player to select. */
  player?: string | null
  /** Start time in seconds. */
  t?: number
  /** Degrees around the player at which the follow camera starts. */
  orbit?: number
  surroundings?: boolean
  labels?: boolean
  trail?: boolean
  /** Stops the loading; a viewer that is already open is closed with dispose(). */
  signal?: AbortSignal
}

export interface ViewerEvents {
  /** The description of the scene is there; the figures follow. */
  onScene?: (scene: PhotorealScene) => void
  onFigure?: (loaded: number) => void
  onFrame?: (frame: number) => void
  onChange?: (state: PhotorealState) => void
  /** Playback waits for movement that is still on the way. */
  onWaiting?: (waiting: boolean) => void
  /** Once per drawn picture, with the time in milliseconds. */
  onRender?: (now: number) => void
}

export interface Viewer {
  view: PhotorealView
  scene: PhotorealScene
  hasCameraPath: boolean
  renderer: THREE.WebGLRenderer
  dispose: () => void
}

export async function openPhotorealScene(host: HTMLElement, { base, fetch: fetchFn = fetch }: SceneSource, options: ViewerOptions = {}, events: ViewerEvents = {}): Promise<Viewer> {
  const disposers: Array<() => void> = []
  const resizers: Array<() => void> = []
  let disposed = false
  const dispose = () => {
    disposed = true
    for (const fn of disposers.splice(0).reverse()) fn()
  }
  options.signal?.addEventListener('abort', dispose, { once: true })

  try {
    const description = await loadScene(base, fetchFn)
    events.onScene?.(description)
    let loaded = 0
    const [path, ...figures] = await Promise.all([loadCameraPath(base, description.camera, fetchFn), ...description.players.map(async ({ id }): Promise<FigureData> => {
      const figure = await loadFigure(base, id, fetchFn)
      events.onFigure?.(++loaded)
      return figure
    })])
    options.signal?.throwIfAborted()

    // splats have soft edges of their own, and with edge smoothing each of their many layers costs more
    const renderer = new THREE.WebGLRenderer({ antialias: false })
    disposers.push(() => {
      renderer.setAnimationLoop(null)
      renderer.dispose()
      renderer.forceContextLoss()
      renderer.domElement.remove()
    })
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    renderer.toneMapping = THREE.NeutralToneMapping
    Object.assign(renderer.domElement.style, { position: 'absolute', inset: '0' })
    host.appendChild(renderer.domElement)

    const scene = new THREE.Scene()
    const camera = new THREE.PerspectiveCamera(30, 1, 0.1, 600)
    const resize = () => {
      const { clientWidth: width, clientHeight: height } = host
      if (!width || !height) return
      renderer.setSize(width, height)
      camera.aspect = width / height
      camera.updateProjectionMatrix()
      for (const fn of resizers) fn()
    }
    const observer = new ResizeObserver(resize)
    observer.observe(host)
    disposers.push(() => observer.disconnect())
    resize()

    const state: PhotorealOptions = {
      playing: options.playing ?? true,
      mode: options.mode ?? 'broadcast',
      selected: options.selected ?? description.players.findIndex(({ id }) => id === options.player),
      speed: options.speed ?? 1,
      frame: (options.t ?? 0) * description.fps,
      orbit: options.orbit ?? 0,
      surroundings: options.surroundings ?? true,
      labels: options.labels ?? false,
      trail: options.trail ?? true,
    }
    const stage = { renderer, scene, camera, onDispose: (fn: () => void) => { if (disposed) fn(); else disposers.push(fn) }, onResize: (fn: () => void) => { resizers.push(fn) } }
    const view = await createPhotorealScene(stage, base, description, figures, path, state, {
      onFrame: (frame) => events.onFrame?.(frame),
      onChange: (next) => events.onChange?.(next),
      onWaiting: (waiting) => events.onWaiting?.(waiting),
    }, fetchFn)
    options.signal?.throwIfAborted()

    let last = performance.now()
    renderer.setAnimationLoop((now: number) => {
      events.onRender?.(now)
      view.update(Math.max(0, (now - last) / 1000))
      last = now
      renderer.render(scene, camera)
    })
    return { view, scene: description, hasCameraPath: path !== null, renderer, dispose }
  } catch (cause) {
    dispose()
    throw cause
  }
}
