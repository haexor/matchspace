// Post-processing of the 3D pages (fx=1): ambient occlusion (GTAO: shade in folds, armpits, under the hem, where figures touch the ground),
// multisampling plus SMAA against jagged edges, then tone mapping and colour space as the plain renderer does them. fx=0 renders as before.
// The match view adds the camera look (022 US4, camera-look.ts): depth of field and bloom in linear light, softness, grain and vignette
// after the edge smoothing, which would otherwise wipe them out.
import * as THREE from 'three'
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js'
import { GTAOPass } from 'three/addons/postprocessing/GTAOPass.js'
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js'
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js'
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js'
import { SMAAPass } from 'three/addons/postprocessing/SMAAPass.js'
import { BokehPass } from 'three/addons/postprocessing/BokehPass.js'
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js'
import { useLegacyBloomBlur } from './bloom-blur'
import { GRAIN_SHADER, SOFTNESS_SHADER, VIGNETTE_SHADER, softnessTexels } from './camera-look'
import type { CameraLook, LookParts } from './camera-look'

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
  /** Passes of the camera look (match view, a level that offers it); `dof` also needs a level with depth of field. */
  film?: boolean
  dof?: boolean
  /** The glow's blur: the one of three.js 0.170 (default, the look approved in features 021/022 and kept in 030) or the one three.js has now (`three`). */
  bloomBlur?: 'legacy' | 'three'
}

export type PassName = 'render' | 'ao' | 'dof' | 'bloom' | 'output' | 'grade' | 'smaa' | 'softness' | 'grain' | 'vignette'

export const DEFAULT_POSTFX: PostfxOptions = { ao: true, aoScale: 1, aoRadius: 0.3, aoIntensity: 0.85, msaa: 4, smaa: true }

/** The options for the `fx` switch of the address: null renders without post-processing (the renderer draws to the screen itself). */
export function postfxOptions(fx: boolean, overrides: Partial<PostfxOptions> = {}): PostfxOptions | null {
  if (!fx) return null
  const o = { ...DEFAULT_POSTFX, ...overrides }
  return { ...o, aoScale: Math.min(1, Math.max(0.25, o.aoScale)), aoIntensity: Math.min(1, Math.max(0, o.aoIntensity)), msaa: Math.max(0, Math.round(o.msaa)) }
}

/** Passes in order: the scene, its occlusion, tone mapping and colour space (OutputPass), the scene's colour grade (off until a scene
 *  sets one, `Postfx.setGrade`), edge smoothing on the finished colours. */
export function passPlan(options: PostfxOptions): PassName[] {
  const film = options.film === true
  return [
    'render',
    ...(options.ao ? ['ao' as const] : []),
    ...(film && options.dof ? ['dof' as const] : []),
    ...(film ? ['bloom' as const] : []),
    'output',
    'grade',
    ...(options.smaa ? ['smaa' as const] : []),
    ...(film ? ['softness' as const, 'grain' as const, 'vignette' as const] : []),
  ]
}

/** BokehPass aperture (blur in picture widths per metre off the focus) of a thin lens near its focus: A·f / s², with the focal length
 *  f in picture heights from the vertical field of view. Its largest blur from px at 1080 lines. */
export function bokehUniforms(focus: CameraLook['focus'], focusM: number, fovDeg: number, aspect: number): { aperture: number, maxblur: number } {
  const fHeights = 1 / (2 * Math.tan((fovDeg * Math.PI) / 360))
  const s = Math.max(0.5, focusM)
  return { aperture: (focus.apertureMm / 1000) * fHeights / (s * s * aspect), maxblur: focus.maxBlurPx / (1080 * aspect) }
}

/** Distance to the view target: where the view's centre ray meets the ground, or `fallback` when it looks above the horizon. */
export function focusDistance(position: THREE.Vector3, direction: THREE.Vector3, fallback = 40): number {
  if (direction.y >= -1e-3) return fallback
  return Math.min(1000, -position.y / direction.y)
}

/** Colour grade of a scene (tools/light_grade.py, `meta.light.grade`): output = matrix · rgb + offset on the display colours (sRGB 0..1). */
export interface Grade {
  matrix: number[][]
  offset: number[]
}

/** The grade as the shader's column-major mat3 elements and its offset. */
export function gradeUniforms(grade: Grade): { matrix: number[], offset: [number, number, number] } {
  const m = grade.matrix
  return { matrix: [m[0]![0]!, m[1]![0]!, m[2]![0]!, m[0]![1]!, m[1]![1]!, m[2]![1]!, m[0]![2]!, m[1]![2]!, m[2]![2]!], offset: [grade.offset[0]!, grade.offset[1]!, grade.offset[2]!] }
}

const GRADE_SHADER = {
  uniforms: { tDiffuse: { value: null }, grade: { value: new THREE.Matrix3() }, offset: { value: new THREE.Vector3() } },
  vertexShader: 'varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
  fragmentShader: `uniform sampler2D tDiffuse; uniform mat3 grade; uniform vec3 offset; varying vec2 vUv;
    void main() { vec4 c = texture2D(tDiffuse, vUv); gl_FragColor = vec4(clamp(grade * c.rgb + offset, 0.0, 1.0), c.a); }`,
}

/** Whether an object takes part in the occlusion: solid meshes only. Hair cards and other cut-out or transparent surfaces (number labels)
 * would cast occlusion with their whole quads, as dark halos around the hair. */
export function occludes(object: { isMesh?: boolean, isSprite?: boolean, material?: unknown }): boolean {
  if (!object.isMesh || object.isSprite) return false
  const materials = (Array.isArray(object.material) ? object.material : [object.material]) as Array<{ transparent?: boolean, alphaTest?: number } | undefined>
  return materials.every((m) => m && !m.transparent && !(m.alphaTest && m.alphaTest > 0))
}

/** What the occlusion pass of three.js reads and replaces (r187 keeps them private): the method that hides what its normal and depth pass must not draw,
 * and the list it restores from. */
interface AoInternals { _overrideVisibility: () => void, _visibilityCache: THREE.Object3D[] }

/** The occlusion pass draws its normal and depth image from solid meshes only (`occludes`): points, lines, sprites, hair cards and labels are hidden for
 * that one pass and shown again by the pass itself. Throws when a new three.js no longer has the two members this hooks into. */
export function limitAoToSolids(pass: GTAOPass, scene: THREE.Object3D): void {
  const internals = pass as unknown as AoInternals
  if (typeof internals._overrideVisibility !== 'function' || !Array.isArray(internals._visibilityCache)) throw new Error('postfx: the occlusion pass of three.js changed')
  internals._overrideVisibility = () => {
    scene.traverse((object) => {
      const drawn = object as THREE.Object3D & { isMesh?: boolean, isSprite?: boolean, isPoints?: boolean, isLine?: boolean, material?: unknown }
      // only drawn objects are hidden: hiding a group would hide the solid meshes in it as well
      if (!object.visible || !(drawn.isMesh || drawn.isSprite || drawn.isPoints || drawn.isLine) || occludes(drawn)) return
      object.visible = false
      internals._visibilityCache.push(object)
    })
  }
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
  /** The scene's colour grade, or null for none. */
  setGrade: (grade: Grade | null) => void
  /** The camera look's strengths and which parts are on; parts without a pass stay off. */
  setLook: (look: CameraLook, parts: LookParts) => void
  dispose: () => void
}

export function createPostfx(renderer: THREE.WebGLRenderer, scene: THREE.Scene, camera: THREE.PerspectiveCamera, options: PostfxOptions): Postfx {
  const size = renderer.getSize(new THREE.Vector2())
  const ratio = renderer.getPixelRatio()
  const target = new THREE.WebGLRenderTarget(size.x * ratio, size.y * ratio, { type: THREE.HalfFloatType, samples: options.msaa })
  const composer = new EffectComposer(renderer, target)
  let ao: GTAOPass | null = null
  const gradePass = new ShaderPass(GRADE_SHADER)
  gradePass.enabled = false
  const film = createFilmPasses(scene, camera, size, ratio, options)
  for (const name of passPlan(options)) {
    if (name === 'render') composer.addPass(new RenderPass(scene, camera))
    else if (name === 'ao') {
      const pass = new GTAOPass(scene, camera, size.x * options.aoScale, size.y * options.aoScale)
      pass.updateGtaoMaterial({ radius: options.aoRadius, thickness: 1, scale: 1, samples: 16 })
      pass.blendIntensity = options.aoIntensity
      // the occlusion at a reduced resolution; the composer sets every pass to the full size
      pass.setSize = (width: number, height: number) => GTAOPass.prototype.setSize.call(pass, Math.max(1, Math.round(width * options.aoScale)), Math.max(1, Math.round(height * options.aoScale)))
      limitAoToSolids(pass, scene)
      ao = pass
      composer.addPass(pass)
    } else if (name === 'output') composer.addPass(new OutputPass())
    else if (name === 'grade') composer.addPass(gradePass)
    else if (name === 'smaa') composer.addPass(new SMAAPass())
    else for (const pass of film.passes[name]) composer.addPass(pass)
  }
  const shown = new THREE.Color()      // the background drawn in place of the real one (reused every frame)
  return {
    render: () => {
      film.beforeRender(renderer)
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
    setGrade: (grade) => {
      gradePass.enabled = grade !== null
      if (!grade) return
      const u = gradeUniforms(grade)
      ;(gradePass.uniforms.grade!.value as THREE.Matrix3).fromArray(u.matrix)
      ;(gradePass.uniforms.offset!.value as THREE.Vector3).fromArray(u.offset)
    },
    setLook: film.setLook,
    dispose: () => {
      film.dispose()
      gradePass.dispose()
      ao?.dispose()
      composer.dispose()
    },
  }
}

type FilmPassName = 'dof' | 'bloom' | 'softness' | 'grain' | 'vignette'

/** The camera look's passes, all off until `setLook`. Softness and grain follow the picture's size in pixels. */
function createFilmPasses(scene: THREE.Scene, camera: THREE.PerspectiveCamera, size: THREE.Vector2, ratio: number, options: PostfxOptions) {
  const dof = options.film && options.dof ? new BokehPass(scene, camera, { focus: 40, aperture: 0, maxblur: 0 }) : null
  const bloom = options.film ? new UnrealBloomPass(new THREE.Vector2(size.x * ratio, size.y * ratio), 0, 0, 1) : null
  if (bloom && options.bloomBlur !== 'three') useLegacyBloomBlur(bloom)
  const across = new ShaderPass(SOFTNESS_SHADER), down = new ShaderPass(SOFTNESS_SHADER)
  const grain = new ShaderPass(GRAIN_SHADER), vignette = new ShaderPass(VIGNETTE_SHADER)
  const all = [dof, bloom, across, down, grain, vignette].filter((p) => p !== null)
  for (const pass of all) pass.enabled = false
  let look: CameraLook | null = null
  let parts: LookParts | null = null
  let seed = 0
  const target = new THREE.Vector2()
  const direction = new THREE.Vector3()
  return {
    passes: {
      dof: dof ? [dof] : [], bloom: bloom ? [bloom] : [], softness: [across, down], grain: [grain], vignette: [vignette],
    } satisfies Record<FilmPassName, Array<{ enabled: boolean }>>,
    setLook: (l: CameraLook, p: LookParts) => {
      look = l
      parts = p
      if (dof) dof.enabled = p.dof && l.focus.apertureMm > 0
      if (bloom) {
        bloom.enabled = p.bloom && l.bloom.strength > 0
        Object.assign(bloom, { threshold: l.bloom.threshold, strength: l.bloom.strength, radius: l.bloom.radius })
      }
      across.enabled = down.enabled = options.film === true && p.softness && l.softness > 0
      grain.enabled = options.film === true && p.grain && l.noise > 0
      vignette.enabled = options.film === true && p.vignette && l.vignette > 0
      grain.uniforms.amount!.value = l.noise
      vignette.uniforms.amount!.value = l.vignette
    },
    /** Per frame: the softness step and grain cells in the picture's pixels, a new grain pattern, the focus at the view target. */
    beforeRender: (renderer: THREE.WebGLRenderer) => {
      if (!look || !parts) return
      renderer.getDrawingBufferSize(target)
      const step = softnessTexels(look.softness, target.y)
      across.uniforms.direction!.value = [step / Math.max(1, target.x), 0]
      down.uniforms.direction!.value = [0, step / Math.max(1, target.y)]
      grain.uniforms.resolution!.value = [target.x, target.y]
      grain.uniforms.cell!.value = Math.max(1, target.y / 1080)
      grain.uniforms.seed!.value = (seed = (seed + 1) % 997)
      if (dof?.enabled) {
        const u = dof.uniforms as Record<string, { value: number }>
        const focusM = focusDistance(camera.position, camera.getWorldDirection(direction))
        const b = bokehUniforms(look.focus, focusM, camera.fov, camera.aspect)
        u.focus!.value = focusM
        u.aperture!.value = b.aperture
        u.maxblur!.value = b.maxblur
        u.aspect!.value = camera.aspect
      }
    },
    dispose: () => {
      for (const pass of all) pass.dispose()
    },
  }
}
