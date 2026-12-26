import * as THREE from 'three'
import { SceneLoadError } from '~/lib/scene/track'
import { createPostfx, postfxOptions } from '~/lib/scene/postfx'
import type { Grade } from '~/lib/scene/postfx'
import type { CameraLook, LookParts } from '~/lib/scene/camera-look'
import { isSlow, LEVELS } from '~/lib/scene/quality'
import type { Quality } from '~/lib/scene/quality'
import { createFrameMeter } from '~/lib/scene/frame-meter'
import { gpuName } from '~/lib/scene/gpu-name'

export type StageStatus = 'loading' | 'ready' | 'error'

/** What `build` receives: the parts every page that draws a 3D scene shares. */
export interface Stage {
  renderer: THREE.WebGLRenderer
  scene: THREE.Scene
  camera: THREE.PerspectiveCamera
  host: HTMLElement
  /** Run `fn` when the stage is torn down (controls.dispose(), listeners, textures); runs at once if that already happened. */
  onDispose: (fn: () => void) => void
  /** Run `fn(width, height)` after the host changed its size (the renderer and camera are updated before). */
  onResize: (fn: (width: number, height: number) => void) => void
  /** The scene's colour grade after the output pass (fx=1 only; without post-processing nothing happens). */
  setGrade: (grade: Grade | null) => void
  /** The camera look's strengths and parts (022 US4); nothing happens on a stage without the `film` option or post-processing. */
  setLook: (look: CameraLook, parts: LookParts) => void
}

/** Called once per animation frame before the scene is rendered: `dt` in seconds since the last frame, `now` in ms. */
export type FrameCallback = (dt: number, now: number) => void

export interface StageOptions {
  camera?: { fov?: number, near?: number, far?: number }
  shadowType?: THREE.ShadowMapType
  toneMappingExposure?: number
  /** fx=1 of the address: ambient occlusion and edge smoothing (lib/scene/postfx.ts); false renders directly. */
  fx?: boolean
  /** quality of the address (lib/scene/quality.ts): the post-processing settings of the level; default standard. */
  quality?: Quality
  /** The camera look's passes (022 US4). Only the match view sets it; every other page keeps the plain picture. */
  film?: boolean
  /** false: no edge smoothing by the graphics card. Splats have soft edges of their own, and with it each of their many layers costs more. */
  antialias?: boolean
}

/**
 * The renderer, scene, camera and animation loop of a page, bound to the component's lifecycle.
 *
 * `build` runs after mount, builds the scene and returns the frame callback. `status` (mirrored to
 * `<html data-viewer-state>`, the language-independent ready signal of tools/viewer_shot.py) is `loading` until `build`
 * has resolved and the loop runs, `ready` afterwards, `error` when the renderer or `build` failed (`error` holds the cause,
 * which the failing code has reported itself, for example as a toast). On unmount the loop stops, the dispose callbacks
 * run and the WebGL context is released, so that navigating between pages does not leak contexts.
 */
export function useThreeStage(
  host: Ref<HTMLElement | null>,
  build: (stage: Stage) => Promise<FrameCallback>,
  options: StageOptions = {},
) {
  const status = ref<StageStatus>('loading')
  /** Two measuring windows in a row above the frame-time limit (lib/scene/quality.ts): the page names the lower level. */
  const slow = ref(false)
  const windows: number[] = []
  /** Mean frame time of the last 5 s window (null before the first one) and the GPU that renders (022 R1, meter=1). */
  const frameMs = ref<number | null>(null)
  const gpu = ref('unknown')
  const error = shallowRef<unknown>(null)
  useHead({ htmlAttrs: { 'data-viewer-state': status } })

  let disposed = false
  let renderer: THREE.WebGLRenderer | null = null
  let observer: ResizeObserver | null = null
  const disposers: Array<() => void> = []
  const resizers: Array<(width: number, height: number) => void> = []

  function teardown() {
    disposed = true
    delete document.documentElement.dataset.frameMs
    delete document.documentElement.dataset.gpu
    observer?.disconnect()
    renderer?.setAnimationLoop(null)
    for (const fn of disposers.splice(0).reverse()) fn()
    if (renderer) {
      renderer.dispose()
      renderer.forceContextLoss()
      renderer.domElement.remove()
      renderer = null
    }
  }

  async function start(el: HTMLElement) {
    const r = new THREE.WebGLRenderer({ antialias: options.antialias ?? true })
    renderer = r
    r.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    r.toneMapping = THREE.NeutralToneMapping
    r.toneMappingExposure = options.toneMappingExposure ?? 1
    r.shadowMap.enabled = true
    r.shadowMap.type = options.shadowType ?? THREE.PCFShadowMap      // r187 removed PCFSoftShadowMap (it fell back to this with a console warning)
    Object.assign(r.domElement.style, { position: 'absolute', inset: '0' })
    gpu.value = gpuName(r.getContext())
    document.documentElement.dataset.gpu = gpu.value            // tools/viewer_shot.py --frame-time
    el.appendChild(r.domElement)

    const scene = new THREE.Scene()
    const camera = new THREE.PerspectiveCamera(options.camera?.fov ?? 55, 1, options.camera?.near ?? 0.1, options.camera?.far ?? 4000)
    const resize = () => {
      const { clientWidth: width, clientHeight: height } = el
      if (!width || !height) return
      r.setSize(width, height)
      camera.aspect = width / height
      camera.updateProjectionMatrix()
      for (const fn of resizers) fn(width, height)
    }
    observer = new ResizeObserver(resize)
    observer.observe(el)
    resize()

    const level = LEVELS[options.quality ?? 'standard']
    const fx = postfxOptions(options.fx ?? false, { ...level.postfx, film: (options.film ?? false) && level.effects.film, dof: level.effects.dof })
    const postfx = fx ? createPostfx(r, scene, camera, fx) : null
    if (postfx) {
      resizers.unshift((width, height) => postfx.setSize(width, height))
      disposers.push(() => postfx.dispose())
    }
    const frame = await build({
      renderer: r,
      scene,
      camera,
      host: el,
      onDispose: (fn) => (disposed ? fn() : disposers.push(fn)),
      onResize: (fn) => resizers.push(fn),
      setGrade: (grade) => postfx?.setGrade(grade),
      setLook: (look, parts) => postfx?.setLook(look, parts),
    })
    if (disposed) return
    let last = performance.now()
    const meter = createFrameMeter()
    r.setAnimationLoop((now: number) => {
      const mean = meter.tick(now)
      if (mean !== null) {
        document.documentElement.dataset.frameMs = mean.toFixed(1)      // tools/viewer_shot.py --frame-time
        frameMs.value = mean
        windows.push(mean)
        slow.value = isSlow(windows, options.quality ?? 'standard')
      }
      const dt = Math.max(0, (now - last) / 1000)
      last = now
      frame(dt, now)
      if (postfx) postfx.render()
      else r.render(scene, camera)
    })
    status.value = 'ready'
  }

  onMounted(async () => {
    try {
      if (!host.value) throw new Error('useThreeStage: the host element is missing')
      await start(host.value)
    } catch (cause) {
      if (disposed) return
      error.value = cause
      status.value = 'error'
      // a scene that cannot be shown was reported by useSceneAssets (toast); anything else goes to Vue's error handler
      if (!(cause instanceof SceneLoadError)) throw cause
    }
  })
  onBeforeUnmount(teardown)

  return { status, error, slow, frameMs, gpu }
}
