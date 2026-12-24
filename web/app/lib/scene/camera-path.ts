// The broadcast camera of a scene (tools/camera_path.py, feature 032): per scene frame position, rotation and vertical field of view in the
// viewer's world, so the scene can be seen as the broadcast showed it (camera mode `broadcast`). The broadcast picture is 16:9; on a canvas
// of another shape the whole 16:9 picture stays visible and the rest of the canvas shows more of the scene around it.
import * as THREE from 'three'

export const CAMERA_PATH_FORMAT = 'pos3-quat4-fovy1-f32'
/** Aspect of the broadcast picture. */
export const BROADCAST_ASPECT = 16 / 9
const VALUES = 8

export interface CameraPathMeta {
  file: string
  frames: number
  fps: number
  format: string
}

export interface CameraPath {
  frames: number
  /** Puts the camera at the broadcast view of (fractional) frame t for a canvas of this aspect; the caller updates the projection. */
  apply: (camera: THREE.PerspectiveCamera, t: number, aspect: number) => void
}

/** meta.cameraPath, or null when the scene has none; throws when it is there but malformed. */
export function readCameraPathMeta(value: unknown): CameraPathMeta | null {
  if (value == null) return null
  const m = value as Partial<CameraPathMeta>
  if (typeof m.file !== 'string' || !/^[A-Za-z0-9._-]+$/.test(m.file)) throw new Error('cameraPath.file is not a plain file name')
  if (m.format !== CAMERA_PATH_FORMAT) throw new Error(`cameraPath.format ${String(m.format)} is not ${CAMERA_PATH_FORMAT}`)
  if (!Number.isInteger(m.frames) || (m.frames ?? 0) < 1) throw new Error('cameraPath.frames must be a positive whole number')
  if (typeof m.fps !== 'number' || !(m.fps > 0)) throw new Error('cameraPath.fps must be positive')
  return { file: m.file, frames: m.frames as number, fps: m.fps, format: m.format }
}

/** Vertical field of view (degrees) at which a 16:9 picture of vertical field `fovy` fits whole into a canvas of `aspect`. */
export function fitFov(fovy: number, aspect: number): number {
  if (aspect >= BROADCAST_ASPECT) return fovy
  const half = THREE.MathUtils.degToRad(fovy) / 2
  return THREE.MathUtils.radToDeg(2 * Math.atan(Math.tan(half) * BROADCAST_ASPECT / aspect))
}

/** The path from the file's bytes (little-endian float32, VALUES per frame). */
export function parseCameraPath(buffer: ArrayBuffer, meta: CameraPathMeta): CameraPath {
  if (buffer.byteLength !== meta.frames * VALUES * 4) {
    throw new Error(`${meta.file}: ${buffer.byteLength} bytes, expected ${meta.frames * VALUES * 4}`)
  }
  const view = new DataView(buffer)
  const values = new Float32Array(meta.frames * VALUES)
  for (let i = 0; i < values.length; i++) values[i] = view.getFloat32(i * 4, true)
  const qa = new THREE.Quaternion()
  const qb = new THREE.Quaternion()
  const at = (frame: number, k: number) => values[frame * VALUES + k] as number
  return {
    frames: meta.frames,
    apply(camera, t, aspect) {
      const clamped = Math.min(meta.frames - 1, Math.max(0, t))
      const a = Math.floor(clamped)
      const b = Math.min(meta.frames - 1, a + 1)
      const s = clamped - a
      const mix = (k: number) => at(a, k) + (at(b, k) - at(a, k)) * s
      camera.position.set(mix(0), mix(1), mix(2))
      qa.set(at(a, 3), at(a, 4), at(a, 5), at(a, 6))
      qb.set(at(b, 3), at(b, 4), at(b, 5), at(b, 6))
      camera.quaternion.slerpQuaternions(qa, qb, s).normalize()
      camera.fov = fitFov(mix(7), aspect)
    },
  }
}

/** Loads the scene's camera path; null when the scene has none. Throws when the file cannot be read or does not fit. */
export async function loadCameraPath(base: string, value: unknown, fetchFn: typeof fetch = fetch): Promise<CameraPath | null> {
  const meta = readCameraPathMeta(value)
  if (!meta) return null
  const response = await fetchFn(base + meta.file, { cache: 'no-cache' })
  if (!response.ok) throw new Error(`${meta.file}: ${response.status} ${response.statusText}`)
  return parseCameraPath(await response.arrayBuffer(), meta)
}
