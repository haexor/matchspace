// Which splats of a figure are drawn, and in which order: the level of detail and the sorting from back to front.
import { BONE_VALUES, BONES } from './files'

/** Height of a figure on the screen (device pixels) from which level 0, 1 and 2 are drawn; below, level 3. */
const LEVEL_FROM = [600, 220, 80] as const
/** A figure at a boundary keeps its level within this share, so that it does not flicker between two. */
const KEEP = 0.08

export function chooseLevel(pixels: number, current: number | null, levels: number): number {
  const found = LEVEL_FROM.findIndex((from) => pixels > from)
  const level = found < 0 ? LEVEL_FROM.length : found
  if (current !== null && Math.abs(level - current) === 1) {
    const boundary = LEVEL_FROM[Math.min(level, current)] as number
    if (Math.abs(pixels - boundary) < boundary * KEEP) return current
  }
  return Math.min(level, levels - 1)
}

/** The level to draw while `wanted` may still be on the way: the next coarser one that is there, else the next finer one. */
export function presentLevel(wanted: number, levels: ReadonlyArray<unknown>): number {
  for (let i = wanted; i < levels.length; i++) if (levels[i]) return i
  for (let i = wanted - 1; i >= 0; i--) if (levels[i]) return i
  throw new Error('a figure has no level at all')
}

const STEPS = 65536
/** The sorted depth range reaches this far (metres) around the hip. */
const REACH = 1.5
const count = new Uint32Array(STEPS + 1)
let keys = new Uint16Array(0)

/**
 * Writes the indices of `n` splats into `out`, the furthest along `forward` first. The depth comes from the strongest bone of each splat
 * alone, which is enough for the order. bones: BONE_VALUES per bone, rows of a 3 x 4 matrix.
 */
export function backToFront(position: Float32Array, bone: Uint8Array, n: number, bones: Float32Array, forward: ArrayLike<number>, hip: ArrayLike<number>, out: Uint32Array): void {
  const [fx, fy, fz] = [forward[0] as number, forward[1] as number, forward[2] as number]
  const depth = new Float32Array(BONES * 4) // depth of a point = depth[bone] · (x, y, z, 1)
  for (let j = 0; j < BONES; j++) {
    for (let c = 0; c < 4; c++) {
      const m = j * BONE_VALUES + c
      depth[j * 4 + c] = fx * bones[m]! + fy * bones[m + 4]! + fz * bones[m + 8]!
    }
  }
  if (keys.length < n) keys = new Uint16Array(n)
  count.fill(0)
  const nearest = fx * (hip[0] as number) + fy * (hip[1] as number) + fz * (hip[2] as number) - REACH
  const scale = (STEPS - 1) / (2 * REACH)
  for (let i = 0; i < n; i++) {
    const j = bone[i]! * 4
    const z = depth[j]! * position[i * 3]! + depth[j + 1]! * position[i * 3 + 1]! + depth[j + 2]! * position[i * 3 + 2]! + depth[j + 3]!
    const key = STEPS - 1 - Math.max(0, Math.min(STEPS - 1, Math.floor((z - nearest) * scale)))
    keys[i] = key
    count[key + 1]!++
  }
  for (let i = 0; i < STEPS; i++) count[i + 1]! += count[i]!
  for (let i = 0; i < n; i++) out[count[keys[i]!]!++] = i
}
