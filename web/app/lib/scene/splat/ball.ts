// The ball of a photorealistic scene, in the colours read from the video. The recording does not show its pattern: the second colour covers
// swung patches, as much of the ball as in the video. Without readable colours it has the dark spots of an ordinary ball.
import * as THREE from 'three'
import type { BallLook, PhotorealScene, Point3 } from './files'

export const BALL_RADIUS = 0.11
const SHADOW_RADIUS = 0.17
const ORDER = { ball: -1, shadow: -4 } as const
/** The ball moves less than this (metres) between two pictures, or the time was changed: then it does not roll. */
const LONGEST_ROLL = 1
const ORDINARY: BallLook = { light: [242, 242, 242], second: [41, 43, 51], share: 0.2 }

const wave = (x: number, y: number, z: number) => Math.sin(x) * Math.cos(y) + Math.sin(y) * Math.cos(z) + Math.sin(z) * Math.cos(x)
const SPREAD = 3.1
const SHIFT = 0.6

/** The value of the pattern above which `share` of the ball lies. */
export function patternLimit(share: number, samples = 4000): number {
  const values: number[] = []
  for (let i = 0; i < samples; i++) { // evenly spread over the ball (Fibonacci lattice)
    const y = 1 - (2 * i + 1) / samples
    const [r, a] = [Math.sqrt(1 - y * y), i * Math.PI * (3 - Math.sqrt(5))]
    values.push(wave(r * Math.cos(a) * SPREAD + SHIFT, y * SPREAD + SHIFT, r * Math.sin(a) * SPREAD + SHIFT))
  }
  values.sort((p, q) => p - q)
  return values[Math.min(samples - 1, Math.floor((1 - share) * samples))]!
}

/** Lowest point of the ball at the (fractional) frame t, null where it is unknown. */
export function ballAt(path: PhotorealScene['ball'], t: number, out: THREE.Vector3): THREE.Vector3 | null {
  const a = Math.min(path.length - 1, Math.max(0, Math.floor(t)))
  const [from, to] = [path[a], path[Math.min(path.length - 1, a + 1)]]
  if (!from) return null
  const s = to ? t - a : 0
  const mix = (k: 0 | 1 | 2) => from[k] + ((to ?? from)[k] - from[k]) * s
  return out.set(mix(0), mix(1), mix(2))
}

const vertexShader = /* glsl */`varying vec3 place, facing;
void main() {
  place = position;
  facing = normalize(mat3(modelMatrix) * normal);
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.);
}`
const fragmentShader = /* glsl */`uniform vec3 light, second;
uniform float limit;
varying vec3 place, facing;
void main() {
  vec3 p = normalize(place) * ${SPREAD.toFixed(1)} + ${SHIFT.toFixed(1)};
  float w = sin(p.x) * cos(p.y) + sin(p.y) * cos(p.z) + sin(p.z) * cos(p.x);
  vec3 colour = mix(light, second, smoothstep(limit - .04, limit + .04, w));
  float shade = .5 + .5 * max(0., normalize(facing).y) + .08 * facing.x;
  gl_FragColor = vec4(colour * min(shade, 1.), 1.);
}`

export function createBall(scene: THREE.Scene, path: PhotorealScene['ball'], look: BallLook | null) {
  const { light, second, share } = look ?? ORDINARY
  const colour = (rgb: Point3) => new THREE.Vector3(...rgb).divideScalar(255)
  const material = new THREE.ShaderMaterial({
    vertexShader, fragmentShader, toneMapped: false,
    uniforms: { light: { value: colour(light) }, second: { value: colour(second) }, limit: { value: patternLimit(share) } },
  })
  const ball = new THREE.Mesh(new THREE.SphereGeometry(BALL_RADIUS, 28, 20), material)
  ball.renderOrder = ORDER.ball
  const dark = new THREE.MeshBasicMaterial({ color: 0x000000, transparent: true, depthWrite: false })
  const shadow = new THREE.Mesh(new THREE.CircleGeometry(SHADOW_RADIUS, 24).rotateX(-Math.PI / 2), dark)
  shadow.renderOrder = ORDER.shadow
  scene.add(ball, shadow)
  const [before, now, axis] = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()]

  return {
    setTime(t: number): void {
      const known = ballAt(path, t, now)
      ball.visible = shadow.visible = known !== null
      if (!known) return
      const height = now.y
      now.y += BALL_RADIUS
      axis.subVectors(now, before)
      const moved = axis.length()
      if (moved > 1e-4 && moved < LONGEST_ROLL && Math.hypot(axis.x, axis.z) > 1e-6) ball.rotateOnWorldAxis(axis.set(axis.z, 0, -axis.x).normalize(), moved / BALL_RADIUS)
      ball.position.copy(now)
      before.copy(now)
      shadow.position.set(now.x, 0.012, now.z)
      dark.opacity = 0.35 / (1 + 3 * height)
    },
    dispose(): void {
      ball.geometry.dispose()
      material.dispose()
      shadow.geometry.dispose()
      dark.dispose()
    },
  }
}
