// The files of a photorealistic scene as tools/figures/ writes them (specs/034-photoreal-pipeline/contracts/figure-files.md, page-files.md).
import type { CameraPathMeta } from '../camera-path'
import { readCameraPathMeta } from '../camera-path'
import { readFile } from '../read-file'
import { createMovement, partReader } from './stream'
import type { Movement, ReadPart } from './stream'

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

/** The shirt number at the end of a player's name ("Wir 18"), null when nobody read it. */
export const shirtNumber = (name: string): string | null => / (\d+)$/.exec(name)?.[1] ?? null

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

/** The levels a figure starts with; finer ones are fetched when it is drawn large. */
export const FIRST_LEVEL = 2

export interface FigureData {
  id: string
  /** Splats per level. */
  counts: number[]
  /** null until the level has been fetched. */
  levels: Array<Level | null>
  fetchLevel: (level: number) => Promise<void>
  frames: number
  /** Ground position x, z per frame. */
  hip: Point2[]
  /** FRAME_VALUES per frame: where each bone is, in the axes of the viewer. */
  movement: Movement
}

export interface FigureDescription { levels: Array<{ n: number, offset: number }>, frames: number, hip: Point2[] }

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

/** One level from a part of PLAYER.bin that starts at byte `start` of the file. */
export function readLevel(id: string, { n, offset }: { n: number, offset: number }, buffer: ArrayBuffer, start: number): Level {
  const o = offset - start
  if (o < 0 || o + n * SPLAT_BYTES > buffer.byteLength) throw new Error(`${id}: the figure is shorter than its description`)
  return {
    n,
    position: new Float32Array(buffer, o, n * 3),
    colour: new Uint8Array(buffer, o + n * 12, n * 4),
    covariance: new Uint16Array(buffer, o + n * 16, n * 6),
    bone: new Uint8Array(buffer, o + n * 28, n * 4),
    weight: new Uint8Array(buffer, o + n * 32, n * 4),
  }
}

/** A figure with its coarse levels; `splats` reads PLAYER.bin, `bones` PLAYER.bones. */
export async function readFigure(id: string, description: FigureDescription, splats: ReadPart, bones: ReadPart): Promise<FigureData> {
  const { frames, hip, levels: listed } = description
  if (hip.length !== frames) throw new Error(`${id}: the movement does not have ${frames} frames`)
  if (!listed.length) throw new Error(`${id}: the figure has no splats`)
  const coarse = listed.slice(Math.min(FIRST_LEVEL, listed.length - 1))
  const start = Math.min(...coarse.map(({ offset }) => offset))
  const buffer = await splats(start, Math.max(...coarse.map(({ n, offset }) => offset + n * SPLAT_BYTES)))
  const levels = listed.map((level) => (coarse.includes(level) ? readLevel(id, level, buffer, start) : null))
  return {
    id,
    counts: listed.map(({ n }) => n),
    levels,
    async fetchLevel(index) {
      const level = listed[index]!
      levels[index] = readLevel(id, level, await splats(level.offset, level.offset + level.n * SPLAT_BYTES), level.offset)
    },
    frames,
    hip,
    movement: createMovement(frames, FRAME_VALUES, bones),
  }
}

export async function loadPicture(url: string, fetchFn: typeof fetch = fetch): Promise<HTMLImageElement> {
  const address = URL.createObjectURL(await readFile(url, (response) => response.blob(), fetchFn))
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
  const description: FigureDescription = await readFile(`${base}${id}.json`, (response) => response.json(), fetchFn)
  return readFigure(id, description, partReader(`${base}${id}.bin`, fetchFn), partReader(`${base}${id}.bones`, fetchFn))
}
