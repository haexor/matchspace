// Sky, haze and light of a scene, the same on every page that shows the pitch: the match viewer and the play preview.
// With images from the video (backdrop, aerial photo, players) the light is as on the day of recording, overcast: a lot
// of soft sky light and only little directional sun. The colours from the video already contain their light.
import * as THREE from 'three'
import type { SceneMeta } from './meta'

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
  dispose: () => void
}

export function createLighting(scene: THREE.Scene, meta: Pick<SceneMeta, 'pitch'>, options: LightingOptions): Lighting {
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
  const hemiIntensity = overcast ? 3.6 : 2.5
  const sunIntensity = overcast ? 0.8 : 2.7
  const sunDir = new THREE.Vector3(-0.42, 0.8, 0.43).normalize()
  const hemi = new THREE.HemisphereLight(0xeaf2ff, 0x6f7f58, hemiIntensity)
  scene.add(hemi)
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
    dispose() {
      sun.shadow.dispose()
      if (skyDome) {
        skyDome.geometry.dispose()
        ;(skyDome.material as THREE.Material).dispose()
      }
    },
  }
}
