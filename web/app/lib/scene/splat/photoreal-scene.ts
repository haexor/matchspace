// The photorealistic scene: figures of splats, ball and surroundings, its time and its cameras. The page only draws the controls.
import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import type { CameraPath } from '~/lib/scene/camera-path'
import { followOffset } from '~/lib/scene/match-camera'
import { createPitchNavigation, releaseDistance } from '~/lib/scene/pitch-navigation'
import { createBallTrail } from '~/lib/scene/ball-trail'
import { numberSprite } from '~/lib/scene/props'
import type { Stage } from '~/composables/useThreeStage'
import type { PhotorealMode } from './options'
import { ballAt, createBall } from './ball'
import { eyes, headCentre } from './eyes'
import { shirtNumber } from './files'
import { pickFigure } from './pick'
import { createCrowd } from './crowd'
import type { FigureData, PhotorealScene } from './files'
import { createSurroundings } from './surroundings'

const FOV: Record<Exclude<PhotorealMode, 'broadcast'>, number> = { free: 30, follow: 24, fp: 70 }
/** Looking around through a player's eyes: radians per pixel, and how far up or down. */
const LOOK_SPEED = 0.004
const LOOK_PITCH_LIMIT = 1.2
/** A press that moved less (pixels) is a click. */
const CLICK_SLACK = 5
/** A name tag stands this far (metres) above the figure's eyes. */
const LABEL_RISE = 0.25
const LABEL_SIZE = 0.035
const LABEL_COLOUR = '#1f2937'
const LABEL_ORDER = 10_000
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
  /** The names above the figures. */
  labels: boolean
  /** The trail behind the ball. */
  trail: boolean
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

  // the trail samples the ball; a group of its own, so that it can be switched
  const trails = new THREE.Group()
  trails.visible = options.trail
  scene.add(trails)
  const trail = createBallTrail({
    scene: trails, ballIndex: 0, fps: description.fps,
    sample: (_: number, t: number, out: THREE.Vector3) => ballAt(description.ball, t, out) !== null,
  })
  const labels = description.players.map(({ name }) => {
    const number = shirtNumber(name)
    if (!number) return null
    const label = numberSprite(number, LABEL_COLOUR)
    label.material.sizeAttenuation = false
    label.material.depthTest = false // splats write no depth: drawn after them, or they paint over the name
    label.renderOrder = LABEL_ORDER
    label.center.set(0.5, 0) // the tag stands on its height, whatever its size on the screen
    label.scale.setScalar(LABEL_SIZE)
    label.visible = options.labels
    scene.add(label)
    onDispose(() => {
      label.material.map?.dispose()
      label.material.dispose()
    })
    return label
  })
  let showLabels = options.labels
  const heads = new Map<number, THREE.Vector3 | null>()
  let lookYaw = 0
  let lookPitch = 0
  const [eye, facing] = [new THREE.Vector3(), new THREE.Vector3()]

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
    const onPlayer = mode === 'follow' || mode === 'fp'
    if (onPlayer && state.selected < 0) state.selected = players.length ? 0 : -1
    if (onPlayer && state.selected < 0) return
    if (mode === 'free' && (state.mode === 'broadcast' || state.mode === 'fp')) { // go on from where the camera looks
      camera.getWorldDirection(direction)
      controls.target.copy(camera.position).addScaledVector(direction, releaseDistance(camera.position.y, direction.y))
    }
    state.mode = mode
    followed = null
    lookYaw = lookPitch = 0
    changed()
  }

  function select(index: number): void {
    state.selected = index
    followed = null
    lookYaw = lookPitch = 0
    if (index < 0 && (state.mode === 'follow' || state.mode === 'fp')) setMode('free')
    changed()
  }

  const raycaster = new THREE.Raycaster()
  const ndc = new THREE.Vector2()
  let press: { x: number, y: number } | null = null
  const canvas = renderer.domElement
  const onDown = (e: PointerEvent) => { if (e.button === 0) press = { x: e.clientX, y: e.clientY } }
  const onMove = (e: PointerEvent) => {
    if (state.mode !== 'fp' || !(e.buttons & 1)) return
    lookYaw -= e.movementX * LOOK_SPEED
    lookPitch = Math.max(-LOOK_PITCH_LIMIT, Math.min(LOOK_PITCH_LIMIT, lookPitch - e.movementY * LOOK_SPEED))
  }
  const onUp = (e: PointerEvent) => {
    const from = press
    press = null
    if (!from || e.button !== 0 || Math.hypot(e.clientX - from.x, e.clientY - from.y) > CLICK_SLACK) return
    const box = canvas.getBoundingClientRect()
    ndc.set(((e.clientX - box.left) / box.width) * 2 - 1, 1 - ((e.clientY - box.top) / box.height) * 2)
    raycaster.setFromCamera(ndc, camera)
    const found = pickFigure(raycaster.ray, crowd.figures.map((figure) => figure.hip))
    if (found === null || (state.mode === 'fp' && found === state.selected)) return
    select(found)
    if (state.mode !== 'fp') setMode('follow')
  }
  canvas.addEventListener('pointerdown', onDown)
  canvas.addEventListener('pointermove', onMove)
  canvas.addEventListener('pointerup', onUp)
  onDispose(() => {
    canvas.removeEventListener('pointerdown', onDown)
    canvas.removeEventListener('pointermove', onMove)
    canvas.removeEventListener('pointerup', onUp)
  })

  /** Puts `eye` and `facing` for the current pose of a figure. */
  function look(index: number): void {
    const figure = crowd.figures[index]!
    let centre = heads.get(index)
    if (centre === undefined) heads.set(index, centre = headCentre(figure.data.levels.find((level) => level !== null)!))
    if (centre) eyes(figure.pose, centre, eye, facing)
    else {
      eye.set(figure.hip.x, 1.65, figure.hip.z)
      facing.set(0, 0, 1)
    }
  }

  /** Through the selected player's eyes. */
  function firstPerson(): void {
    look(state.selected)
    const yaw = Math.atan2(facing.x, facing.z) + lookYaw
    const pitch = Math.max(-LOOK_PITCH_LIMIT, Math.min(LOOK_PITCH_LIMIT, Math.asin(THREE.MathUtils.clamp(facing.y, -1, 1)) + lookPitch))
    camera.position.copy(eye)
    camera.lookAt(place.set(Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), Math.cos(yaw) * Math.cos(pitch)).add(eye))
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
    crowd.hide(state.mode === 'fp' ? state.selected : -1)
    if (state.mode === 'broadcast' && path) path.apply(camera, time, camera.aspect)
    else if (state.mode === 'fp') {
      firstPerson()
      camera.fov = FOV.fp
    } else {
      if (state.mode === 'follow') follow()
      camera.fov = FOV[state.mode === 'follow' ? 'follow' : 'free']
      controls.update()
    }
    camera.updateProjectionMatrix()
  }

  /** The names above the heads and the ball's trail, for the current time and camera. Uses `eye`: before the camera is placed. */
  function marks(): void {
    labels.forEach((label, i) => {
      if (!label) return
      look(i)
      label.position.set(eye.x, eye.y + LABEL_RISE, eye.z)
      label.visible = showLabels && !(state.mode === 'fp' && i === state.selected)
    })
    if (trails.visible) trail.update(time, camera)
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
  if ((state.mode === 'follow' || state.mode === 'fp') && !players.length) state.mode = 'free' // nobody has a figure yet
  if ((state.mode === 'follow' || state.mode === 'fp') && state.selected < 0) state.selected = 0
  // a pose lies between two frames, which may belong to two blocks
  await Promise.all(players.flatMap((player) => [Math.floor(time), Math.floor(time) + 1].map((frame) => player.movement.want(Math.min(player.frames - 1, frame)))))
  for (const figure of crowd.figures) figure.setTime(time)
  placeCamera()
  ball.setTime(time)
  marks()
  await crowd.first(time, camera)
  changed()
  events.onFrame(time)

  return {
    setTime,
    setMode,
    select,
    setSurroundings: around.setVisible,
    setLabels(on: boolean): void { showLabels = on },
    setTrail(on: boolean): void { trails.visible = on },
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
      marks()
    },
  }
}

export type PhotorealView = Awaited<ReturnType<typeof createPhotorealScene>>
