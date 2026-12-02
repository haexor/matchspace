// Sky light of the match view (022 US1, research R2): the whole sky as an environment light, so figures are lit from above more than
// from the side and from below, and glossy surfaces reflect the sky, instead of the flat hemisphere light. The sky is procedural (no
// photograph, FR-013): a CIE overcast sky, (1 + 2 sin θ) / 3 from horizon to zenith, or a clear sky with a soft glow around the sun;
// below the horizon the turf's bounce. Its strength is set per colour channel so that a horizontal surface facing up (the pitch) and one
// facing down receive exactly what today's hemisphere light gives them: the pitch keeps its colours (fidelity report, FR-012) and only
// the light on tilted and vertical surfaces changes.
import * as THREE from 'three'

export type SkyModel = 'overcast' | 'clear'

/** A sky before its strength is set: colours are linear and relative; `scale` multiplies the upper hemisphere per channel. */
export interface SkySpec {
  model: SkyModel
  zenith: THREE.Color
  horizon: THREE.Color
  /** Radiance below the horizon (turf bounce), already absolute. */
  ground: THREE.Color
  /** From the ground to the sun (clear model), null for overcast. */
  sunDir: THREE.Vector3 | null
  /** Strength of the glow around the sun relative to the zenith (clear model). */
  sunGlow: number
  /** Per channel factor on the upper hemisphere. */
  scale: THREE.Color
}

/** Today's hemisphere light: sky and ground colour (linear) and intensity. */
export interface HemisphereToday {
  sky: THREE.Color
  ground: THREE.Color
  intensity: number
}

const GLOW_WIDTH = 0.35          // radians: angular width of the sun glow
const STEPS_THETA = 48           // numerical integration over the hemisphere
const STEPS_PHI = 96

/** Relative radiance of the sky in direction `dir` (unit vector, y up), without `scale`; below the horizon the ground radiance. */
export function skyRadiance(spec: SkySpec, dir: THREE.Vector3, out = new THREE.Color()): THREE.Color {
  const up = dir.y
  if (up < 0) return out.copy(spec.ground)
  const s = Math.min(1, up)
  if (spec.model === 'overcast') {
    // CIE overcast: luminance (1 + 2 sin θ) / 3 of the zenith's; colour from horizon to zenith
    out.copy(spec.horizon).lerp(spec.zenith, Math.sqrt(s)).multiplyScalar((1 + 2 * s) / 3)
  } else {
    out.copy(spec.horizon).lerp(spec.zenith, Math.sqrt(s))
    if (spec.sunDir) {
      const angle = Math.acos(THREE.MathUtils.clamp(dir.dot(spec.sunDir), -1, 1))
      out.r += spec.horizon.r * spec.sunGlow * Math.exp(-angle / GLOW_WIDTH)
      out.g += spec.horizon.g * spec.sunGlow * Math.exp(-angle / GLOW_WIDTH)
      out.b += spec.horizon.b * spec.sunGlow * Math.exp(-angle / GLOW_WIDTH)
    }
  }
  return out.multiply(spec.scale)
}

/** Cosine-weighted mean radiance seen by a surface facing `normal` (the irradiance divided by π), by numerical integration. */
export function cosineMean(spec: SkySpec, normal: THREE.Vector3): THREE.Color {
  const n = normal.clone().normalize()
  const sum = new THREE.Color(0, 0, 0)
  const c = new THREE.Color()
  const dir = new THREE.Vector3()
  let weight = 0
  for (let i = 0; i < STEPS_THETA; i++) {
    const theta = ((i + 0.5) / STEPS_THETA) * Math.PI          // from straight up to straight down
    for (let j = 0; j < STEPS_PHI; j++) {
      const phi = ((j + 0.5) / STEPS_PHI) * 2 * Math.PI
      dir.set(Math.sin(theta) * Math.cos(phi), Math.cos(theta), Math.sin(theta) * Math.sin(phi))
      const cos = dir.dot(n)
      if (cos <= 0) continue
      const w = cos * Math.sin(theta)                              // solid angle element ∝ sin θ
      sum.add(skyRadiance(spec, dir, c).multiplyScalar(w))
      weight += w
    }
  }
  return sum.multiplyScalar(1 / weight)
}

/** The sky of a scene, scaled so that the surfaces facing up and down get today's hemisphere light (irradiance / π: sky · I / π,
 *  ground · I / π). sunDir null or `overcast` → overcast model. */
export function skySpec(options: { overcast: boolean, sunDir: THREE.Vector3 | null, horizon: THREE.Color, zenith: THREE.Color,
  today: HemisphereToday, sunGlow?: number }): SkySpec {
  const clear = !options.overcast && options.sunDir !== null
  const spec: SkySpec = {
    model: clear ? 'clear' : 'overcast',
    zenith: options.zenith.clone(),
    horizon: options.horizon.clone(),
    ground: options.today.ground.clone().multiplyScalar(options.today.intensity / Math.PI),
    sunDir: clear ? options.sunDir!.clone().normalize() : null,
    sunGlow: clear ? (options.sunGlow ?? 2) : 0,
    scale: new THREE.Color(1, 1, 1),
  }
  const want = options.today.sky.clone().multiplyScalar(options.today.intensity / Math.PI)
  const have = cosineMean(spec, new THREE.Vector3(0, 1, 0))
  spec.scale.setRGB(want.r / Math.max(have.r, 1e-6), want.g / Math.max(have.g, 1e-6), want.b / Math.max(have.b, 1e-6))
  return spec
}

const SKY_VERTEX = 'varying vec3 vDir; void main() { vDir = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }'
const SKY_FRAGMENT = `uniform vec3 zenith; uniform vec3 horizon; uniform vec3 ground; uniform vec3 scale; uniform vec3 sunDir;
  uniform float sunGlow; uniform int clear; varying vec3 vDir;
  void main() {
    vec3 d = normalize(vDir);
    if (d.y < 0.0) { gl_FragColor = vec4(ground, 1.0); return; }
    float s = min(1.0, d.y);
    vec3 c = mix(horizon, zenith, sqrt(s));
    if (clear == 1) c += horizon * sunGlow * exp(-acos(clamp(dot(d, sunDir), -1.0, 1.0)) / ${GLOW_WIDTH.toFixed(3)});
    else c *= (1.0 + 2.0 * s) / 3.0;
    gl_FragColor = vec4(c * scale, 1.0);
  }`

/** The sky pre-filtered as the scene's environment (PMREM). Dispose it with the scene. */
export function createSkyEnvironment(renderer: THREE.WebGLRenderer, spec: SkySpec): { texture: THREE.Texture, dispose: () => void } {
  const sky = new THREE.Scene()
  const material = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    uniforms: {
      zenith: { value: spec.zenith }, horizon: { value: spec.horizon }, ground: { value: spec.ground }, scale: { value: spec.scale },
      sunDir: { value: spec.sunDir ?? new THREE.Vector3(0, 1, 0) }, sunGlow: { value: spec.sunGlow }, clear: { value: spec.model === 'clear' ? 1 : 0 },
    },
    vertexShader: SKY_VERTEX,
    fragmentShader: SKY_FRAGMENT,
  })
  const dome = new THREE.Mesh(new THREE.SphereGeometry(10, 64, 32), material)
  sky.add(dome)
  const pmrem = new THREE.PMREMGenerator(renderer)
  const target = pmrem.fromScene(sky, 0, 0.1, 100)
  pmrem.dispose()
  dome.geometry.dispose()
  material.dispose()
  return { texture: target.texture, dispose: () => target.dispose() }
}
