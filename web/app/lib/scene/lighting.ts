// Sky, haze and light of a scene, the same on every page that shows the pitch: the match viewer and the play preview.
// With images from the video (backdrop, aerial photo, players) the light is as on the day of recording, overcast: a lot
// of soft sky light and only little directional sun. The colours from the video already contain their light.
import * as THREE from 'three'
import type { SceneMeta } from './meta'
import { createSkyEnvironment, skySpec } from './sky-light'

export interface LightingOptions {
  /** Haze: distance where it starts and where it covers everything. */
  fog: { near: number, far: number }
  /** A gradient dome around the camera; the caller keeps it at the camera position (`skyDome.position`). */
  skyDome: boolean
  shadow: {
    mapSize: number
    far: number
    /** Fixed half width of the shadow camera; without it the caller fits the shadow to the view. */
    half?: number
  }
  /** The sky light (022 US1): with a renderer the sky becomes the scene's environment and the hemisphere light goes dark; null or
   *  missing keeps today's lights. */
  sky?: THREE.WebGLRenderer | null
}

export interface Lighting {
  hemi: THREE.HemisphereLight
  sun: THREE.DirectionalLight
  /** From the ground to the light source. */
  sunDir: THREE.Vector3
  /** Brightness of a horizontal surface under this light, so that unlit photos (backdrop) match. */
  groundLight: THREE.Color
  skyDome: THREE.Mesh | null
  /** The scene has a backdrop from the video. */
  overcast: boolean
  /** The light as measured (tools/light_estimate.py) or today's default, and its colour grade. */
  light: SceneLight
  /** The sky light is on (scene.environment set, hemisphere light dark). */
  sky: boolean
  dispose: () => void
}

/** The scene's measured light (tools/light_estimate.py, `meta.light`) as the viewer uses it. */
export interface SceneLight {
  /** measured: a sun found in the players' shadows; default: today's lighting (no block, an invalid one, or overcast). */
  source: 'measured' | 'default'
  /** From the ground to the sun, Three coordinates (pitch x → x, pitch y → −z, up → y); null for default. */
  sunDir: THREE.Vector3 | null
  /** Share of the sky in the ground irradiance (shadow contrast), 0..1; null for default. */
  skyShare: number | null
  /** Colour grade after the output pass (postfx.ts), or null. */
  grade: { matrix: number[][], offset: number[] } | null
}

const DEFAULT_LIGHT: SceneLight = { source: 'default', sunDir: null, skyShare: null, grade: null }

function isGrade(g: unknown): g is SceneLight['grade'] {
  if (!g || typeof g !== 'object') return false
  const { matrix, offset } = g as Record<string, unknown>
  const row = (r: unknown) => Array.isArray(r) && r.length === 3 && r.every((v) => Number.isFinite(v))
  return Array.isArray(matrix) && matrix.length === 3 && matrix.every(row) && row(offset)
}

/** `meta.light` checked against data-model "Light estimate": azimuth in [0, 360), elevation in (0, 90), share in [0, 1]. Anything
 *  else, and a block without a sun (overcast), keeps today's lighting (default); a valid grade is kept either way. */
export function parseLight(raw: unknown): SceneLight {
  if (!raw || typeof raw !== 'object') return DEFAULT_LIGHT
  const l = raw as Record<string, unknown>
  const grade = isGrade(l.grade) ? l.grade : null
  const sun = l.sun as Record<string, unknown> | null | undefined
  const share = (l.ambient as Record<string, unknown> | undefined)?.share
  const az = sun?.azimuthDeg, el = sun?.elevationDeg
  if (l.source !== 'measured' || typeof az !== 'number' || typeof el !== 'number' || typeof share !== 'number'
    || !(az >= 0 && az < 360) || !(el > 0 && el < 90) || !(share >= 0 && share <= 1)) return { ...DEFAULT_LIGHT, grade }
  const a = THREE.MathUtils.degToRad(az), e = THREE.MathUtils.degToRad(el)
  return { source: 'measured', sunDir: new THREE.Vector3(Math.cos(a) * Math.cos(e), Math.sin(e), -Math.sin(a) * Math.cos(e)), skyShare: share, grade }
}

/** Intensities of sky and sun for a measured light that keep today's ground irradiance (the pitch photo keeps its video colours):
 *  sky = share · E, sun = (1 − share) · E / sin e, with E = today's sky + sun · sin e. */
export function measuredIntensities(today: { hemi: number, sun: number, sunUp: number }, light: SceneLight): { hemi: number, sun: number } {
  if (light.source !== 'measured' || !light.sunDir || light.skyShare === null) return { hemi: today.hemi, sun: today.sun }
  const total = today.hemi + today.sun * today.sunUp
  return { hemi: light.skyShare * total, sun: (1 - light.skyShare) * total / Math.max(light.sunDir.y, 0.05) }
}

export function createLighting(scene: THREE.Scene, meta: Pick<SceneMeta, 'pitch' | 'light'>, options: LightingOptions): Lighting {
  // Sky as a gradient, haze in the distance. With a backdrop from the video the horizon colour comes from there.
  const backdrop = meta.pitch.backdrop ?? null
  const horizon = new THREE.Color(backdrop?.sky ?? '#d5e2ee')
  scene.background = horizon
  scene.fog = new THREE.Fog(horizon, options.fog.near, options.fog.far)

  let skyDome: THREE.Mesh | null = null
  if (options.skyDome) {
    const zenith = new THREE.Color(backdrop ? '#8fa9c4' : '#5b93d0')
    skyDome = new THREE.Mesh(new THREE.SphereGeometry(1500, 32, 16), new THREE.ShaderMaterial({
      side: THREE.BackSide,
      depthWrite: false,
      fog: false,
      toneMapped: false,
      uniforms: { top: { value: zenith }, horizon: { value: horizon } },
      vertexShader: 'varying vec3 dir; void main() { dir = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
      fragmentShader: `uniform vec3 top; uniform vec3 horizon; varying vec3 dir;
        void main() {
          float h = max(normalize(dir).y, 0.0);
          gl_FragColor = vec4(mix(horizon, top, pow(h, 0.55)), 1.0);
          #include <colorspace_fragment>
        }`,
    }))
    skyDome.renderOrder = -10
    skyDome.frustumCulled = false
    scene.add(skyDome)
  }

  const overcast = !!backdrop
  const light = parseLight(meta.light)
  const todayDir = new THREE.Vector3(-0.42, 0.8, 0.43).normalize()
  const { hemi: hemiIntensity, sun: sunIntensity } = measuredIntensities({ hemi: overcast ? 3.6 : 2.5, sun: overcast ? 0.8 : 2.7, sunUp: todayDir.y }, light)
  const sunDir = light.sunDir?.clone() ?? todayDir
  const hemi = new THREE.HemisphereLight(0xeaf2ff, 0x6f7f58, hemiIntensity)
  scene.add(hemi)
  // The sky light replaces the hemisphere light: the same light on surfaces facing up and down, the sky's shape in between
  let skyEnvironment: { texture: THREE.Texture, dispose: () => void } | null = null
  if (options.sky) {
    // clear with a measured sun, or today's sunny default without a backdrop; otherwise overcast
    const spec = skySpec({
      overcast: overcast && light.source !== 'measured',
      sunDir,
      horizon,
      zenith: new THREE.Color(backdrop ? '#8fa9c4' : '#5b93d0'),
      today: { sky: hemi.color.clone(), ground: hemi.groundColor.clone(), intensity: hemiIntensity },
    })
    skyEnvironment = createSkyEnvironment(options.sky, spec)
    scene.environment = skyEnvironment.texture
    hemi.intensity = 0
  }
  const sun = new THREE.DirectionalLight(0xfff3e0, sunIntensity)
  sun.castShadow = true
  sun.shadow.mapSize.set(options.shadow.mapSize, options.shadow.mapSize)
  sun.shadow.camera.near = 1
  sun.shadow.camera.far = options.shadow.far
  if (options.shadow.half !== undefined) {
    const half = options.shadow.half
    Object.assign(sun.shadow.camera, { left: -half, right: half, top: half, bottom: -half })
  }
  sun.shadow.bias = -0.0004
  sun.shadow.normalBias = 0.03
  scene.add(sun, sun.target)
  const groundLight = new THREE.Color(0xeaf2ff).multiplyScalar(hemiIntensity / Math.PI)
    .add(new THREE.Color(0xfff3e0).multiplyScalar(sunIntensity * sunDir.y / Math.PI))

  return {
    hemi,
    sun,
    sunDir,
    groundLight,
    skyDome,
    overcast,
    light,
    sky: skyEnvironment !== null,
    dispose() {
      if (skyEnvironment) {
        if (scene.environment === skyEnvironment.texture) scene.environment = null
        skyEnvironment.dispose()
      }
      sun.shadow.dispose()
      if (skyDome) {
        skyDome.geometry.dispose()
        ;(skyDome.material as THREE.Material).dispose()
      }
    },
  }
}
