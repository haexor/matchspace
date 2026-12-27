// The photorealistic scene: figures of splats, ball and surroundings, its time and its cameras. The page only draws the controls.
import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import type { CameraPath } from '~/lib/scene/camera-path'
import { followOffset } from '~/lib/scene/match-camera'
import { createPitchNavigation, releaseDistance } from '~/lib/scene/pitch-navigation'
import type { Stage } from '~/composables/useThreeStage'
import type { PhotorealMode } from './options'
import { createBall } from './ball'
import { createCrowd } from './crowd'
import type { FigureData, PhotorealScene } from './files'
import { createSurroundings } from './surroundings'

const FOV: Record<Exclude<PhotorealMode, 'broadcast'>, number> = { free: 30, follow: 24 }
/** Follow camera: this share of the match viewer's distance, because its field of view is narrower and the figures bear a closer look. */
const FOLLOW_ZOOM = 0.45
const OUTSIDE = 5
const TOP_VIEW_HEIGHT = 170
const LONGEST_STEP = 0.1

export interface PhotorealState {
  playing: boolean
  mode: PhotorealMode
  /** Index of the selected player, -1 for none. */
  selected: number
  speed: number
}

export interface PhotorealOptions extends PhotorealState {
  /** Start time in frames. */
  frame: number
  /** Degrees around the player at which the follow camera starts. */
  orbit: number
  /** Without it only the pitch is shown. */
  surroundings: boolean
}

export async function createPhotorealScene(
  { scene, camera, renderer, onDispose, onResize }: Stage, base: string, description: PhotorealScene, players: FigureData[], path: CameraPath | null,
  options: PhotorealOptions, events: { onFrame: (frame: number) => void, onChange: (state: PhotorealState) => void, onWaiting: (waiting: boolean) => void },
) {
  const state: PhotorealState = { playing: options.playing, mode: options.mode, selected: Math.min(options.selected, players.length - 1), speed: options.speed }
  const last = description.frames - 1
  let time = Math.min(last, Math.max(0, options.frame))
  let followed: THREE.Vector3 | null = null

  const crowd = createCrowd(scene, players, description.figureLight)
  onDispose(crowd.dispose)
  const ball = createBall(scene, description.ball, description.ballLook)
  onDispose(ball.dispose)
  const around = await createSurroundings(scene, base, description, renderer)
  onDispose(around.dispose)
  around.setVisible(options.surroundings)

  const drawn = new THREE.Vector2()
  const measure = () => {
    renderer.getDrawingBufferSize(drawn)
    crowd.setViewport(drawn.x, drawn.y)
  }
  measure()
  onResize(measure)

  const controls = new OrbitControls(camera, renderer.domElement)
  controls.maxPolarAngle = 1.56
  controls.minDistance = 1.5
  controls.maxDistance = 200
  const navigation = createPitchNavigation(camera, controls, renderer.domElement, {
    bounds: { x: description.pitch.length / 2 + OUTSIDE, z: description.pitch.width / 2 + OUTSIDE }, mode: () => state.mode, release: () => setMode('free'),
  })
  onDispose(() => {
    navigation.dispose()
    controls.dispose()
  })
  const direction = new THREE.Vector3()
  const place = new THREE.Vector3()

  function changed(): void {
    events.onChange({ ...state })
  }

  function setMode(mode: PhotorealMode): void {
    if (mode === 'broadcast' && !path) return
    if (mode === 'follow' && state.selected < 0) state.selected = players.length ? 0 : -1
    if (mode === 'follow' && state.selected < 0) return
    if (mode === 'free' && state.mode === 'broadcast') { // go on from where the recording looks
      camera.getWorldDirection(direction)
      controls.target.copy(camera.position).addScaledVector(direction, releaseDistance(camera.position.y, direction.y))
    }
    state.mode = mode
    followed = null
    changed()
  }

  function select(index: number): void {
    state.selected = index
    followed = null
    if (index < 0 && state.mode === 'follow') state.mode = 'free'
    changed()
  }

  /** The follow camera moves with the player and keeps the direction the user turned it to. */
  function follow(): void {
    place.copy(crowd.figures[state.selected]!.hip)
    if (followed) camera.position.add(direction.subVectors(place, followed))
    else {
      const { x, y, z } = followOffset(options.orbit, FOLLOW_ZOOM, 0.3)
      camera.position.set(place.x + x, place.y + y, place.z + z)
    }
    followed = (followed ?? new THREE.Vector3()).copy(place)
    controls.target.copy(place)
  }

  function placeCamera(): void {
    if (state.mode === 'broadcast' && path) path.apply(camera, time, camera.aspect)
    else {
      if (state.mode === 'follow') follow()
      camera.fov = FOV[state.mode === 'follow' ? 'follow' : 'free']
      controls.update()
    }
    camera.updateProjectionMatrix()
  }

  function setTime(frame: number): void {
    time = Math.min(last, Math.max(0, frame))
    events.onFrame(time)
  }

  // the free camera starts above the camera side and looks at the middle of the players
  const middle = new THREE.Vector3()
  for (const player of players) middle.add(place.set(player.hip[0]![0], 1, player.hip[0]![1]).divideScalar(players.length))
  controls.target.copy(middle)
  camera.position.set(middle.x + 3, 6, middle.z + 26)
  if (state.mode === 'broadcast' && !path) state.mode = 'free'
  if (state.mode === 'follow' && !players.length) state.mode = 'free' // nobody has a figure yet
  if (state.mode === 'follow' && state.selected < 0) state.selected = 0
  // a pose lies between two frames, which may belong to two blocks
  await Promise.all(players.flatMap((player) => [Math.floor(time), Math.floor(time) + 1].map((frame) => player.movement.want(Math.min(player.frames - 1, frame)))))
  for (const figure of crowd.figures) figure.setTime(time)
  placeCamera()
  ball.setTime(time)
  await crowd.first(time, camera)
  changed()
  events.onFrame(time)

  return {
    setTime,
    setMode,
    select,
    setSurroundings: around.setVisible,
    setSpeed(speed: number): void {
      state.speed = speed
      changed()
    },
    togglePlay(): void {
      state.playing = !state.playing
      if (state.playing && time >= last) time = 0
      changed()
    },
    seekBy: (seconds: number) => setTime(time + seconds * description.fps),
    step(frames: number): void {
      state.playing = false
      setTime(Math.round(time) + frames)
      changed()
    },
    topView(): void {
      setMode('free')
      controls.target.set(0, 0, 0)
      camera.position.set(0, TOP_VIEW_HEIGHT, 0.01)
    },
    update(dt: number): void {
      let waiting = !crowd.ready(time) // after a jump the figures keep their pose until the movement is there
      if (state.playing && !waiting) { // a scene is short: it starts again at its end
        const next = time + Math.min(dt, LONGEST_STEP) * description.fps * state.speed
        const to = next > last ? 0 : next
        if (crowd.ready(to)) setTime(to)
        else waiting = true
      }
      events.onWaiting(waiting)
      navigation.update(dt)
      ball.setTime(time)
      for (const figure of crowd.figures) figure.setTime(time)
      placeCamera()
      crowd.update(time, camera)
    },
  }
}

export type PhotorealView = Awaited<ReturnType<typeof createPhotorealScene>>
