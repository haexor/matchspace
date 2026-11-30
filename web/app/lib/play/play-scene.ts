// The three.js scene of the play preview: pitch and light of the scene, one figure that is steered, a ball, the camera that follows.
import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import type { AvatarFactory, Looks } from '~/composables/useSceneAssets'
import type { Stage } from '~/composables/useThreeStage'
import type { PlayerOption } from '~/lib/player/roster'
import { createLighting } from '~/lib/scene/lighting'
import type { PlayerEntity } from '~/lib/scene/meta'
import { ballTexture } from '~/lib/scene/props'
import { buildStadium } from '~/lib/scene/stadium'
import type { Avatar } from '~/lib/scene/template'
import type { Track } from '~/lib/scene/track'
import { readControls } from './keys'
import { BALL_RADIUS, createBall, createMover, stepBall, stepMover } from './movement'
import type { Bounds } from './movement'
import { physicsOf, ratingsOf } from './profile'
import type { Physics, Ratings } from './profile'
import { runnerPose } from './runner'

/** The player behind a figure, with what the display shows about it. */
export interface Figure {
  entity: PlayerEntity
  ratings: Ratings
  /** The figure has face and skin from the video (otherwise the default body). */
  look: boolean
}

export interface PlayScene {
  /** Replace the figure; figure, ball and camera start again at the pitch centre. */
  select: (option: PlayerOption) => Figure
  /** One frame: reads the keys (`KeyboardEvent.code` values), moves figure, ball and camera. */
  update: (dt: number, keys: ReadonlySet<string>) => PlayState
}

/** What the display needs per frame; the object is reused. */
export interface PlayState {
  /** km/h */
  speed: number
  /** 0 to 1 */
  stamina: number
}

const UP = new THREE.Vector3(0, 1, 0)
/** The walkable area reaches 4 m behind the touchlines. */
const MARGIN = 4
const START = { x: 0, z: 0, heading: Math.PI / 2 }

export function createPlayScene(stage: Stage, track: Track, base: string, looks: Looks, factory: AvatarFactory): PlayScene {
  const { renderer, scene, camera, onDispose } = stage
  const bounds: Bounds = { x: track.length / 2 + MARGIN, z: track.width / 2 + MARGIN }

  // Light as in the scene view (overcast recording day with images from the video)
  const lighting = createLighting(scene, track.meta, { fog: { near: 90, far: 420 }, skyDome: false, shadow: { mapSize: 2048, far: 120, half: 14 } })
  buildStadium({ renderer, scene, meta: track.meta, base, groundLight: lighting.groundLight })

  const controls = new OrbitControls(camera, renderer.domElement)
  controls.enableDamping = true
  controls.enablePan = false
  controls.minDistance = 2.5
  controls.maxDistance = 30
  controls.maxPolarAngle = Math.PI / 2 - 0.05

  const ballMap = ballTexture()
  const ballMesh = new THREE.Mesh(new THREE.SphereGeometry(BALL_RADIUS, 24, 16), new THREE.MeshStandardMaterial({ map: ballMap, roughness: 0.45 }))
  ballMesh.castShadow = true
  scene.add(ballMesh)

  onDispose(() => {
    controls.dispose()
    lighting.dispose()
    ballMesh.geometry.dispose()
    ballMesh.material.dispose()
    ballMap.dispose()
  })

  const joints = Array.from({ length: track.joints.length }, () => new THREE.Vector3())
  let avatar: Avatar | null = null
  onDispose(() => avatar?.dispose())
  let physics: Physics = physicsOf({})
  let mover = createMover(START.x, START.z, START.heading)
  const ball = createBall(2, 0)
  const forward = new THREE.Vector3()
  const right = new THREE.Vector3()
  const shift = new THREE.Vector3()
  const state: PlayState = { speed: 0, stamina: 1 }
  let jumpHeld = false
  let shotHeld = false

  function select(option: PlayerOption): Figure {
    const entity = track.entities[option.entity]
    if (!entity || entity.kind !== 'player') throw new Error(`play: ${option.id} is not a player`)
    avatar?.dispose()
    const created: Avatar = looks.avatarFor(entity, factory)
    avatar = created
    scene.add(created.root)
    const ratings = ratingsOf(entity)
    physics = physicsOf(ratings)
    mover = createMover(START.x, START.z, START.heading)
    Object.assign(ball, createBall(2, 0))
    camera.position.set(-6, 3.2, 0)
    controls.target.set(0, 1.0, 0)
    return { entity, ratings, look: Boolean(looks.lookOf(entity)) }
  }

  function update(rawDt: number, keys: ReadonlySet<string>): PlayState {
    if (!avatar) return state
    const dt = Math.min(0.05, rawDt)
    // Desired direction relative to the camera: W runs away from the viewer
    forward.subVectors(controls.target, camera.position).setY(0).normalize()
    right.crossVectors(forward, UP)
    const c = readControls(keys, forward, right)
    const jump = c.jump && !jumpHeld
    const shoot = c.shoot && !shotHeld
    jumpHeld = c.jump
    shotHeld = c.shoot
    stepMover(mover, { dx: c.dx, dz: c.dz, sprint: c.sprint, jump }, physics, dt, bounds)
    stepBall(ball, mover, physics, dt, shoot, bounds)
    runnerPose(mover, physics.sprintSpeed, joints, track.jointIndex)
    avatar.setPose(joints, track.jointIndex)
    ballMesh.position.set(ball.x, ball.y, ball.z)
    ballMesh.rotation.x += ball.vz * dt / BALL_RADIUS
    ballMesh.rotation.z -= ball.vx * dt / BALL_RADIUS
    // Camera follows: move target and camera by the same distance
    const tx = mover.x
    const ty = 1.0 + mover.y * 0.5
    const tz = mover.z
    camera.position.add(shift.set(tx - controls.target.x, ty - controls.target.y, tz - controls.target.z))
    controls.target.set(tx, ty, tz)
    controls.update()
    lighting.sun.target.position.set(mover.x, 0, mover.z)
    lighting.sun.position.set(mover.x, 0, mover.z).addScaledVector(lighting.sunDir, 60)
    state.speed = Math.hypot(mover.vx, mover.vz) * 3.6
    state.stamina = mover.stamina
    return state
  }

  return { select, update }
}
