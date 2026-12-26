// The files of a photorealistic scene as tools/figures/ writes them (specs/034-photoreal-pipeline/contracts/figure-files.md, page-files.md).
import type { CameraPathMeta } from '~/lib/scene/camera-path'
import { readCameraPathMeta } from '~/lib/scene/camera-path'

export const SCENE_FORMAT = 1
/** Bones of a figure, each a 3 x 4 matrix. */
export const BONES = 55
export const BONE_VALUES = 12
export const FRAME_VALUES = BONES * BONE_VALUES
const SPLAT_BYTES = 36

export type Point2 = [number, number]
export type Point3 = [number, number, number]

/** Id (file name) and the name the page shows. */
export interface ScenePlayer { id: string, name: string }
export interface Wall { file: string, from: Point2, to: Point2, height: number }
export interface Rail { y: number, height: number, post: number, first: number }
export interface BallLook { light: Point3, second: Point3, share: number }

/** scene.json. Positions are metres of the viewer: x along the pitch, y up, z towards the camera side; points on the ground are x, z. */
export interface PhotorealScene {
  players: ScenePlayer[]
  /** Players on the pitch who have no figure: the scene is incomplete. */
  missing: ScenePlayer[]
  frames: number
  fps: number
  camera: CameraPathMeta | null
  /** Lowest point of the ball per frame, null where it is unknown. */
  ball: Array<Point3 | null>
  ballLook: BallLook | null
  /** Factor on the colours of the figures. */
  figureLight: number
  pitch: {
    length: number
    width: number
    ground: { file: string, margin: { left: number, right: number, far: number, near: number } }
  }
  surroundings: { walls: Wall[], sky: string, near: { file: string, from: Point2, to: Point2 } | null, rail: Rail | null }
}

/** One level of detail: n splats, the first level holds the most. */
export interface Level {
  n: number
  position: Float32Array
  colour: Uint8Array
  /** Upper triangle of the covariance in square centimetres, half floats. */
  covariance: Uint16Array
  bone: Uint8Array
  weight: Uint8Array
}

export interface FigureData {
  id: string
  levels: Level[]
  frames: number
  /** Ground position x, z per frame. */
  hip: Point2[]
  /** FRAME_VALUES per frame: where each bone is, in the axes of the viewer. */
  bones: Float32Array
}

const FILE_NAME = /^[A-Za-z0-9._-]+$/

function fail(what: string): never {
  throw new Error(`scene.json: ${what}`)
}

/** The checked content of scene.json. Throws with the name of what does not fit. */
export function readScene(value: unknown): PhotorealScene {
  const s = value as PhotorealScene & { format?: number }
  if (typeof s !== 'object' || s === null) fail('is not an object')
  if (s.format !== SCENE_FORMAT) fail(`format ${String(s.format)} is not ${SCENE_FORMAT}, run the step "page" again`)
  if (!Number.isInteger(s.frames) || s.frames < 1 || !(s.fps > 0)) fail('frames and fps must be positive')
  const named = (list: unknown) => Array.isArray(list) && list.every((p) => typeof p?.name === 'string' && typeof p.id === 'string' && FILE_NAME.test(p.id))
  if (!named(s.players) || !named(s.missing)) fail('players and missing must be lists of ids and names')
  if (!Array.isArray(s.ball) || s.ball.length !== s.frames) fail('ball needs one entry per frame')
  if (!(s.pitch?.length > 0 && s.pitch.width > 0)) fail('pitch has no size')
  const files = [s.pitch.ground?.file, ...(s.surroundings?.walls ?? []).map((wall) => wall.file), s.surroundings?.near?.file ?? 'none']
  if (!files.every((file) => typeof file === 'string' && FILE_NAME.test(file))) fail('a picture is not a plain file name')
  return { ...s, camera: readCameraPathMeta(s.camera) }
}

/** A figure from the content of PLAYER.json, PLAYER.bin and PLAYER.bones. Throws when they do not belong together. */
export function readFigure(id: string, description: { levels: Array<{ n: number, offset: number }>, frames: number, hip: Point2[] },
  splats: ArrayBuffer, bones: ArrayBuffer): FigureData {
  const { frames, hip } = description
  if (bones.byteLength !== frames * FRAME_VALUES * 4 || hip.length !== frames) throw new Error(`${id}: the movement does not have ${frames} frames`)
  const levels = description.levels.map(({ n, offset: o }): Level => {
    if (o + n * SPLAT_BYTES > splats.byteLength) throw new Error(`${id}: the figure is shorter than its description`)
    return {
      n,
      position: new Float32Array(splats, o, n * 3),
      colour: new Uint8Array(splats, o + n * 12, n * 4),
      covariance: new Uint16Array(splats, o + n * 16, n * 6),
      bone: new Uint8Array(splats, o + n * 28, n * 4),
      weight: new Uint8Array(splats, o + n * 32, n * 4),
    }
  })
  if (!levels.length) throw new Error(`${id}: the figure has no splats`)
  return { id, levels, frames, hip, bones: new Float32Array(bones) }
}

const TRIES = 4
const PAUSE_MS = 400

/**
 * Reads a file. A scene is some hundred megabytes in about eighty files, and a browser gives up every open request when the computer's
 * network changes (another Wi-Fi, a container that starts): what broke off is asked for again. An answer of the server is final.
 */
export async function readFile<T>(url: string, read: (response: Response) => Promise<T>, fetchFn: typeof fetch = fetch): Promise<T> {
  for (let attempt = 1; ; attempt++) {
    try {
      const response = await fetchFn(url, { cache: 'no-cache' })
      if (!response.ok) throw new Error(`${url.split('/').pop()}: ${response.status} ${response.statusText}`)
      return await read(response)
    } catch (cause) {
      if (!(cause instanceof TypeError) || attempt === TRIES) throw cause // fetch reports a broken connection as TypeError
      await new Promise((resolve) => setTimeout(resolve, PAUSE_MS * attempt))
    }
  }
}

export async function loadPicture(url: string): Promise<HTMLImageElement> {
  const address = URL.createObjectURL(await readFile(url, (response) => response.blob()))
  try {
    const picture = new Image()
    picture.src = address
    await picture.decode()
    return picture
  } finally {
    URL.revokeObjectURL(address)
  }
}

export async function loadScene(base: string, fetchFn: typeof fetch = fetch): Promise<PhotorealScene> {
  return readScene(await readFile(`${base}scene.json`, (response) => response.json(), fetchFn))
}

export async function loadFigure(base: string, id: string, fetchFn: typeof fetch = fetch): Promise<FigureData> {
  const [description, splats, bones] = await Promise.all([
    readFile(`${base}${id}.json`, (response) => response.json(), fetchFn),
    readFile(`${base}${id}.bin`, (response) => response.arrayBuffer(), fetchFn),
    readFile(`${base}${id}.bones`, (response) => response.arrayBuffer(), fetchFn),
  ])
  return readFigure(id, description, splats, bones)
}
