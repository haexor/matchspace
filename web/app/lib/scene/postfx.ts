// Post-processing of the 3D pages (fx=1): ambient occlusion (GTAO: shade in folds, armpits, under the hem, where figures touch the ground),
// multisampling plus SMAA against jagged edges, then tone mapping and colour space as the plain renderer does them. fx=0 renders as before.
import * as THREE from 'three'
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js'
import { GTAOPass } from 'three/addons/postprocessing/GTAOPass.js'
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js'
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js'
import { SMAAPass } from 'three/addons/postprocessing/SMAAPass.js'

export interface PostfxOptions {
  /** Ambient occlusion on or off. */
  ao: boolean
  /** Resolution of the occlusion relative to the picture (0.5: half width and height, a quarter of the cost). */
  aoScale: number
  /** Reach of the occlusion in metres and its strength (0..1). */
  aoRadius: number
  aoIntensity: number
  /** Samples of the multisampled scene target (hair cards need it for alpha to coverage); 0 = none. */
  msaa: number
  /** SMAA after tone mapping. */
  smaa: boolean
}

export type PassName = 'render' | 'ao' | 'output' | 'smaa'

export const DEFAULT_POSTFX: PostfxOptions = { ao: true, aoScale: 1, aoRadius: 0.3, aoIntensity: 0.85, msaa: 4, smaa: true }

/** The options for the `fx` switch of the address: null renders without post-processing (the renderer draws to the screen itself). */
export function postfxOptions(fx: boolean, overrides: Partial<PostfxOptions> = {}): PostfxOptions | null {
  if (!fx) return null
  const o = { ...DEFAULT_POSTFX, ...overrides }
  return { ...o, aoScale: Math.min(1, Math.max(0.25, o.aoScale)), aoIntensity: Math.min(1, Math.max(0, o.aoIntensity)), msaa: Math.max(0, Math.round(o.msaa)) }
}

/** Passes in order: the scene, its occlusion, tone mapping and colour space (OutputPass), edge smoothing on the finished colours. */
export function passPlan(options: PostfxOptions): PassName[] {
  return ['render', ...(options.ao ? ['ao' as const] : []), 'output', ...(options.smaa ? ['smaa' as const] : [])]
}

/** Whether an object takes part in the occlusion: solid meshes only. Hair cards and other cut-out or transparent surfaces (number labels)
 * would cast occlusion with their whole quads, as dark halos around the hair. */
export function occludes(object: { isMesh?: boolean, isSprite?: boolean, material?: unknown }): boolean {
  if (!object.isMesh || object.isSprite) return false
  const materials = (Array.isArray(object.material) ? object.material : [object.material]) as Array<{ transparent?: boolean, alphaTest?: number } | undefined>
  return materials.every((m) => m && !m.transparent && !(m.alphaTest && m.alphaTest > 0))
}

/**
 * The colour to clear with so that the background looks as without post-processing. Drawn directly, the renderer clears with the background
 * colour as it is; the composer clears its linear target and its OutputPass then maps the tones of the background as well. The neutral tone
 * mapping of three.js subtracts an offset taken from the smallest channel m (m < 0.08: m - 6.25 m², else 0.04) from all channels, so a dark
 * background turned almost black. Inverse of that part (the compression of values above 0.76 is left alone); `exposure` is applied before it.
 */
export function untoned(rgb: [number, number, number], exposure = 1): [number, number, number] {
  const low = Math.max(Math.min(...rgb), 0)
  const m = low < 0.04 ? Math.sqrt(low / 6.25) : low + 0.04      // the smallest channel before the mapping
  const offset = m - low
  return rgb.map((c) => (c + offset) / exposure) as [number, number, number]
}

export interface Postfx {
  render: () => void
  setSize: (width: number, height: number) => void
  dispose: () => void
}

export function createPostfx(renderer: THREE.WebGLRenderer, scene: THREE.Scene, camera: THREE.PerspectiveCamera, options: PostfxOptions): Postfx {
  const size = renderer.getSize(new THREE.Vector2())
  const ratio = renderer.getPixelRatio()
  const target = new THREE.WebGLRenderTarget(size.x * ratio, size.y * ratio, { type: THREE.HalfFloatType, samples: options.msaa })
  const composer = new EffectComposer(renderer, target)
  let ao: GTAOPass | null = null
  for (const name of passPlan(options)) {
    if (name === 'render') composer.addPass(new RenderPass(scene, camera))
    else if (name === 'ao') {
      const pass = new GTAOPass(scene, camera, size.x * options.aoScale, size.y * options.aoScale)
      pass.updateGtaoMaterial({ radius: options.aoRadius, thickness: 1, scale: 1, samples: 16 })
      pass.blendIntensity = options.aoIntensity
      // the occlusion at a reduced resolution; the composer sets every pass to the full size
      pass.setSize = (width: number, height: number) => GTAOPass.prototype.setSize.call(pass, Math.max(1, Math.round(width * options.aoScale)), Math.max(1, Math.round(height * options.aoScale)))
      // its normal and depth pass draws only solid meshes (occludes)
      const visibility = (pass as unknown as { _visibilityCache: Map<THREE.Object3D, boolean> })._visibilityCache
      pass.overrideVisibility = () => {
        scene.traverse((object) => {
          visibility.set(object, object.visible)
          const drawn = object as THREE.Object3D & { isMesh?: boolean, isSprite?: boolean, isPoints?: boolean, isLine?: boolean, material?: unknown }
          // only drawn objects are hidden: hiding a group would hide the solid meshes in it as well
          if ((drawn.isMesh || drawn.isSprite || drawn.isPoints || drawn.isLine) && !occludes(drawn)) object.visible = false
        })
      }
      ao = pass
      composer.addPass(pass)
    } else if (name === 'output') composer.addPass(new OutputPass())
    else composer.addPass(new SMAAPass(size.x * ratio, size.y * ratio))
  }
  const shown = new THREE.Color()      // the background drawn in place of the real one (reused every frame)
  return {
    render: () => {
      const background = scene.background
      if (background instanceof THREE.Color && renderer.toneMapping === THREE.NeutralToneMapping) {
        scene.background = shown.setRGB(...untoned([background.r, background.g, background.b], renderer.toneMappingExposure))
        composer.render()
        scene.background = background
      } else composer.render()
    },
    setSize: (width, height) => {
      composer.setPixelRatio(renderer.getPixelRatio())
      composer.setSize(width, height)
    },
    dispose: () => {
      ao?.dispose()
      composer.dispose()
    },
  }
}
