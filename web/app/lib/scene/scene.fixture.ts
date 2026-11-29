// Test helper: a small scene in memory and a `fetch` that serves it.
import type { Fetcher } from './track'

export interface FixtureOptions {
  frames?: number
  /** Two players and a ball by default. */
  poses?: boolean
  chunkFrames?: number
  quality?: Record<string, unknown>
  periods?: Array<Record<string, unknown>>
}

export const MISSING = -32768

export function buildMeta(options: FixtureOptions = {}) {
  const frames = options.frames ?? 10
  const meta: Record<string, unknown> = {
    format: 'matchspace-track',
    version: 1,
    fps: 25,
    frames,
    pitch: { length: 105, width: 68 },
    teams: { home: { name: 'Home', color: '#d7263d' }, away: { name: 'Away', color: '#1b65d6' } },
    periods: options.periods ?? [{ id: 1, startFrame: 0, endFrame: frames - 1 }],
    entities: [
      { id: 'home-1', kind: 'player', team: 'home', number: 1 },
      { id: 'away-2', kind: 'player', team: 'away', label: 'S2' },
      { id: 'ball', kind: 'ball' },
    ],
    tracks: { file: 'tracks.bin', scale: 0.01, missing: MISSING },
    source: { name: 'Test scene' },
  }
  if (options.quality) meta.quality = options.quality
  if (options.poses) {
    meta.poses = {
      path: 'poses/{chunk}.bin',
      chunkFrames: options.chunkFrames ?? 4,
      chunks: Math.ceil(frames / (options.chunkFrames ?? 4)),
      scale: 0.001,
      missing: MISSING,
      skeleton: {
        joints: [{ name: 'pelvis', radius: 0.1, part: 'shorts' }, { name: 'head', radius: 0.1, part: 'skin' }],
        bones: [{ from: 0, to: 1, radius: 0.1, part: 'shirt' }],
      },
    }
  }
  return meta
}

/** Track values per frame and entity; a missing position is `null`. */
export function trackBuffer(rows: Array<Array<[number, number, number] | null>>): ArrayBuffer {
  const values = rows.flatMap((row) => row.flatMap((p) => p ?? [MISSING, MISSING, MISSING]))
  return new Int16Array(values).buffer
}

export type Served = object | ArrayBuffer | number | Error

/** A `fetch` over a map of paths: an object is JSON, a number is an error status, an Error rejects, unknown paths are 404. */
export function stubFetch(files: Record<string, Served>): Fetcher & { calls: string[] } {
  const calls: string[] = []
  const fn: Fetcher = (url) => {
    calls.push(url)
    const file = files[url]
    if (file instanceof Error) return Promise.reject(file)
    const status = typeof file === 'number' ? file : file === undefined ? 404 : 200
    return Promise.resolve({
      ok: status === 200,
      status,
      statusText: status === 200 ? 'OK' : 'Not Found',
      json: () => (file instanceof ArrayBuffer ? Promise.reject(new SyntaxError('not json')) : Promise.resolve(file)),
      arrayBuffer: () => Promise.resolve(file instanceof ArrayBuffer ? file : new ArrayBuffer(0)),
    })
  }
  return Object.assign(fn, { calls })
}
