// Camera rigs of the match viewer besides the free orbit: follow a player and see through their eyes.
import * as THREE from 'three'
import type { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import type { CameraMode } from '~/lib/query'
import type { Track } from './track'

/** Field of view (degrees) of each camera mode; null: the broadcast camera brings its own per frame (camera-path.ts). */
export const CAMERA_FOV: Record<CameraMode, number | null> = { free: 55, follow: 55, fp: 75, broadcast: null }

/** The angle in (-pi, pi] that stands for `angle`. */
export const wrapAngle = (angle: number): number => Math.atan2(Math.sin(angle), Math.cos(angle))

/** The heading after `dt` seconds of turning towards `want` on the shorter way; `snap` jumps there at once. */
export function blendHeading(heading: number, want: number, dt: number, snap: boolean): number {
  const delta = wrapAngle(want - heading)
  return heading + (snap ? delta : delta * (1 - Math.exp(-dt * 4)))
}

/**
 * Where the follow camera starts relative to the player (metres). orbit: degrees rotated around the player, tilt: camera
 * height as a multiple (0 is a level camera, not "missing"), zoom: factor of the distance (below 1 is closer; not above 0: 1).
 */
export function followOffset(orbitDegrees: number, zoom: number, tilt: number): { x: number, y: number, z: number } {
  const orbit = THREE.MathUtils.degToRad(orbitDegrees)
  const k = zoom > 0 ? zoom : 1
  return { x: 12 * Math.sin(orbit) * k, y: 6 * tilt * k, z: 12 * Math.cos(orbit) * k }
}

export interface CameraRigOptions {
  zoom: number
  orbit: number
  tilt: number
}

/** What the first-person camera needs of the selected player this frame. */
export interface PovPose {
  /** The player is drawn with a pose: the eyes are at the head joint and look where the nose points. */
  posed: boolean
  head: THREE.Vector3
  nose: THREE.Vector3
}

const LOOK_PITCH_LIMIT = 1.2
const LOOK_SPEED = 0.004
const EYE_HEIGHT = 1.7
const TOP_VIEW_HEIGHT = 95

export function createCameraRig(camera: THREE.PerspectiveCamera, controls: OrbitControls, track: Track, ballIndex: number, options: CameraRigOptions) {
  const fps = track.meta.fps
  let heading = 0
  let snap = true
  let lookYaw = 0
  let lookPitch = 0
  let followPrev: THREE.Vector3 | null = null
  const tmp = new THREE.Vector3()
  const before = new THREE.Vector3()
  const after = new THREE.Vector3()

  /** Viewing direction: from the head pose, else the direction of travel, else towards the ball. */
  function updateHeading(selected: number, t: number, dt: number, pov: PovPose): void {
    const span = Math.max(0.5, fps * 0.2)
    const hasPath = track.sample(selected, t - span, before) && track.sample(selected, t + span, after)
    let want: number | null = null
    if (pov.posed) {
      tmp.subVectors(pov.nose, pov.head)
      want = Math.atan2(tmp.x, tmp.z)
    } else if (hasPath) {
      tmp.subVectors(after, before)
      if (tmp.length() / ((2 * span) / fps) > 1.0) want = Math.atan2(tmp.x, tmp.z)
    }
    if (want === null && track.sample(ballIndex, t, after) && track.sample(selected, t, before)) {
      tmp.subVectors(after, before)
      if (tmp.length() > 0.5) want = Math.atan2(tmp.x, tmp.z)
    }
    if (want === null) return
    heading = blendHeading(heading, want, dt, snap)
    snap = false
  }

  return {
    /** A different player was selected: forget the follow reference, snap the heading, look straight ahead. */
    selectionChanged(): void {
      followPrev = null
      snap = true
      lookYaw = lookPitch = 0
    },
    /** The camera mode changed: the follow camera places itself again. */
    modeChanged(): void {
      followPrev = null
    },
    /** Pointer movement (pixels) while looking around in first person. */
    look(dx: number, dy: number): void {
      lookYaw -= dx * LOOK_SPEED
      lookPitch = Math.max(-LOOK_PITCH_LIMIT, Math.min(LOOK_PITCH_LIMIT, lookPitch - dy * LOOK_SPEED))
    },
    /** Follow `target`: the camera moves with the player and keeps the offset the user orbited to. */
    follow(target: THREE.Vector3): void {
      tmp.set(target.x, 1, target.z)
      if (followPrev) {
        camera.position.add(after.copy(tmp).sub(followPrev))
      } else {
        const o = followOffset(options.orbit, options.zoom, options.tilt)
        camera.position.copy(tmp).add(after.set(o.x, o.y, o.z))
      }
      ;(followPrev ??= new THREE.Vector3()).copy(tmp)
      controls.target.copy(tmp)
    },
    /** See through the eyes of the player at `target` (selected entity index, time t in frames). */
    firstPerson(target: THREE.Vector3, selected: number, t: number, dt: number, pov: PovPose): void {
      updateHeading(selected, t, dt, pov)
      if (pov.posed) camera.position.copy(pov.head)
      else camera.position.set(target.x, EYE_HEIGHT, target.z)
      const yaw = heading + lookYaw
      tmp.set(Math.sin(yaw) * Math.cos(lookPitch), Math.sin(lookPitch), Math.cos(yaw) * Math.cos(lookPitch))
      camera.lookAt(tmp.add(camera.position))
    },
    /** Tactical view from above the pitch centre. */
    topView(): void {
      controls.target.set(0, 0, 0)
      camera.position.set(0, TOP_VIEW_HEIGHT, 0.01)
    },
  }
}
