import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { BROADCAST_ASPECT, CAMERA_PATH_FORMAT, fitFov, loadCameraPath, parseCameraPath, readCameraPathMeta } from './camera-path'

const meta = { file: 'camera-path.bin', frames: 2, fps: 25, format: CAMERA_PATH_FORMAT }

/** Two frames: at x = 0 and x = 10, both 20 m up, the second turned 90° about the vertical, field of view 20° and 30°. */
function bytes(): ArrayBuffer {
  const turn = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), Math.PI / 2)
  const values = new Float32Array([0, 20, 0, 0, 0, 0, 1, 20, 10, 20, 0, turn.x, turn.y, turn.z, turn.w, 30])
  return values.buffer
}

describe('camera path meta', () => {
  it('is null without a path and refuses a malformed one', () => {
    expect(readCameraPathMeta(undefined)).toBeNull()
    expect(readCameraPathMeta(meta)).toEqual(meta)
    expect(() => readCameraPathMeta({ ...meta, file: '../x.bin' })).toThrow()
    expect(() => readCameraPathMeta({ ...meta, format: 'other' })).toThrow()
    expect(() => readCameraPathMeta({ ...meta, frames: 0 })).toThrow()
  })
})

describe('fitFov', () => {
  it('keeps the field on a wide canvas and widens it on a narrow one so the 16:9 picture fits', () => {
    expect(fitFov(20, 2)).toBe(20)
    expect(fitFov(20, BROADCAST_ASPECT)).toBeCloseTo(20)
    const narrow = fitFov(20, 1)
    const across = (fovy: number, aspect: number) => 2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(fovy) / 2) * aspect)
    expect(across(narrow, 1)).toBeCloseTo(across(20, BROADCAST_ASPECT))
  })
})

describe('parseCameraPath', () => {
  it('refuses a file of the wrong length', () => {
    expect(() => parseCameraPath(new ArrayBuffer(12), meta)).toThrow()
  })

  it('puts the camera at a frame and blends between frames', () => {
    const path = parseCameraPath(bytes(), meta)
    const camera = new THREE.PerspectiveCamera()
    path.apply(camera, 0, 2)
    expect(camera.position.toArray()).toEqual([0, 20, 0])
    expect(camera.fov).toBeCloseTo(20)
    path.apply(camera, 0.5, 2)
    expect(camera.position.x).toBeCloseTo(5)
    expect(camera.fov).toBeCloseTo(25)
    expect(camera.quaternion.angleTo(new THREE.Quaternion())).toBeCloseTo(Math.PI / 4)
    path.apply(camera, 9, 2) // past the end: the last frame holds
    expect(camera.position.x).toBeCloseTo(10)
  })
})

describe('loadCameraPath', () => {
  it('loads the file named in meta and gives null without one', async () => {
    const seen: string[] = []
    const fetchFn = (async (url: string) => {
      seen.push(url)
      return new Response(bytes())
    }) as unknown as typeof fetch
    expect(await loadCameraPath('/data/s/', undefined, fetchFn)).toBeNull()
    const path = await loadCameraPath('/data/s/', meta, fetchFn)
    expect(path?.frames).toBe(2)
    expect(seen).toEqual(['/data/s/camera-path.bin'])
  })

  it('throws when the file is missing', async () => {
    const fetchFn = (async () => new Response('', { status: 404, statusText: 'Not Found' })) as unknown as typeof fetch
    await expect(loadCameraPath('/data/s/', meta, fetchFn)).rejects.toThrow()
  })
})
