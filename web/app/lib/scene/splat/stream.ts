// Parts of the files of a scene: byte ranges, and the movement in blocks of frames, so that memory and transfer do not grow with the length
// of a recording.
import { readFile } from '~/lib/scene/read-file'

/** The bytes from `from` up to, not including, `to`. */
export type ReadPart = (from: number, to: number) => Promise<ArrayBuffer>

export function partReader(url: string, fetchFn: typeof fetch = fetch): ReadPart {
  /** A server without range requests sends the whole file: it is kept, so that it is not fetched again for every part. */
  let whole: ArrayBuffer | null = null
  /** The first request shows which kind of server this is; reads that come meanwhile wait for it. */
  let first: Promise<unknown> | null = null

  async function request(from: number, to: number): Promise<ArrayBuffer> {
    const { partial, buffer } = await readFile(url, async (response) => ({ partial: response.status === 206, buffer: await response.arrayBuffer() }),
      fetchFn, { Range: `bytes=${from}-${to - 1}` })
    if (partial) return buffer
    whole = buffer
    return whole.slice(from, to)
  }

  return async (from, to) => {
    if (first) await first.catch(() => {}) // the read that asked reports it
    if (whole) return whole.slice(from, to)
    const own = request(from, to)
    if (!first) {
      first = own
      own.catch(() => { first = null })
    }
    return own
  }
}

/** Frames per block: 4 s at 25 frames per second. */
export const BLOCK_FRAMES = 100
/** Blocks in memory: the one shown, the next one and the one shown before. */
const KEPT = 3
const RETRY_MS = 2000

export interface Movement {
  /** The values of a frame, null while its block is not there. */
  at: (frame: number) => Float32Array | null
  /** Fetches the block of this frame and the one after it (the first one after the last: a scene starts again at its end). */
  want: (frame: number) => Promise<void>
}

export function createMovement(frames: number, values: number, read: ReadPart, onError: (cause: unknown) => void = console.error): Movement {
  const count = Math.ceil(frames / BLOCK_FRAMES)
  const blocks = new Map<number, Float32Array>()
  /** When each block was last asked for: an answer that comes late must not push out what is wanted now. */
  const asked = new Map<number, number>()
  let asks = 0
  const pending = new Map<number, Promise<void>>()
  const failed = new Map<number, number>()

  async function fetchBlock(block: number): Promise<void> {
    const first = block * BLOCK_FRAMES
    const length = Math.min(BLOCK_FRAMES, frames - first) * values
    const buffer = await read(first * values * 4, (first * values + length) * 4)
    if (buffer.byteLength !== length * 4) throw new Error(`the movement does not have ${frames} frames`)
    blocks.set(block, new Float32Array(buffer))
    while (blocks.size > KEPT) blocks.delete([...blocks.keys()].reduce((a, b) => (asked.get(a)! < asked.get(b)! ? a : b)))
  }

  function load(block: number): Promise<void> {
    asked.set(block, ++asks)
    if (blocks.has(block)) return Promise.resolve()
    let running = pending.get(block)
    if (!running) {
      if (Date.now() - (failed.get(block) ?? -RETRY_MS) < RETRY_MS) return Promise.resolve()
      running = fetchBlock(block).then(() => { failed.delete(block) }, (cause) => {
        failed.set(block, Date.now())
        throw cause
      }).finally(() => pending.delete(block))
      pending.set(block, running)
      running.catch(onError)
    }
    return running
  }

  return {
    at(frame) {
      const block = blocks.get(Math.floor(frame / BLOCK_FRAMES))
      const start = (frame % BLOCK_FRAMES) * values
      return block ? block.subarray(start, start + values) : null
    },
    want(frame) {
      const block = Math.floor(frame / BLOCK_FRAMES)
      const now = load(block)
      load((block + 1) % count).catch(() => {}) // reported by load
      return now
    },
  }
}
