// Match data of a scene (format matchspace-track): paths of all figures and body poses in chunks.
// Framework-free: no DOM, no module state; every call of loadTrack gets its own caches.
import { parseMeta } from './meta'
import type { BoneDef, Entity, JointDef, PosesMeta, SceneMeta } from './meta'

export { parseMeta }

export type SceneErrorCode = 'notFound' | 'truncated' | 'tooFar' | 'ballJumps'

/** A scene that cannot be shown. `code` names the catalogue entry `scene.error.<code>`, `params` fill its placeholders. */
export class SceneLoadError extends Error {
  constructor(
    readonly code: SceneErrorCode,
    readonly params: Record<string, string | number>,
    options?: { cause?: unknown },
  ) {
    super(`${code}: ${JSON.stringify(params)}`, options)
    this.name = 'SceneLoadError'
  }
}

/** The part of `fetch` the loader uses; the native `fetch` fits. */
export type Fetcher = (url: string, init?: { cache?: 'no-cache' }) => Promise<Pick<Response, 'ok' | 'status' | 'statusText' | 'json' | 'arrayBuffer'>>

/** Where a position is written: a three.js vector fits. */
export interface Point {
  set: (x: number, y: number, z: number) => unknown
}

export interface TrackOptions {
  /** Open a scene whose quality gate failed (URL parameter far=1). */
  allowFar?: boolean
  /** A pose chunk could not be loaded: its players are drawn without a pose. */
  onWarning?: (warning: TrackWarning) => void
}

export interface TrackWarning {
  code: 'poseChunk'
  chunk: number
  cause: unknown
}

export interface ClockParts {
  period: number
  /** Match clock as mm:ss. */
  time: string
}

export interface Track {
  meta: SceneMeta
  frames: number
  entities: Entity[]
  /** Pitch length and width in metres. */
  length: number
  width: number
  poses: PosesMeta | null
  /** Entity index -> index of the player among the players (row of the pose chunks). */
  playerSlots: Map<number, number>
  joints: JointDef[]
  bones: BoneDef[]
  jointIndex: Record<string, number>
  /** Position of an entity at the (fractional) frame t in Three coordinates (x length, y up, z -width); false where it is missing. */
  sample: (entity: number, t: number, out: Point) => boolean
  /** Joint positions of a player at frame t in Three coordinates, root = position on the ground; false without a pose. */
  samplePose: (slot: number, t: number, root: { x: number, z: number }, out: Point[]) => boolean
  /** Start loading the pose chunk that holds `frame` (no effect without poses or when loaded). */
  preload: (frame: number) => void
  /** State of the pose chunk that holds `frame`, now (does not start loading it). */
  poseState: (frame: number) => PoseState
  /**
   * Loads the pose chunk that holds `frame` and resolves with its state once it has arrived or failed: never 'pending'. 'loaded' says
   * nothing about a single player: the chunk may still mark their pose missing in that frame (samplePose then returns false).
   */
  loadPoses: (frame: number) => Promise<Exclude<PoseState, 'pending'>>
  clockParts: (frame: number) => ClockParts
}

/**
 * Pose data of a frame: 'loaded' (its chunk is there), 'pending' (not requested yet, on its way, or dropped from the cache again),
 * 'failed' (its chunk could not be loaded or read; the warning names it) or 'none' (the scene has no poses for this frame at all: no poses
 * in the scene, or the frame lies beyond the chunks).
 */
export type PoseState = 'loaded' | 'pending' | 'failed' | 'none'

/** Directory url of a scene under the app's base url. `match` comes from the URL and becomes part of a path: only plain names pass. */
export function sceneBase(baseURL: string, match: string): string {
  if (!/^[A-Za-z0-9._-]+$/.test(match) || match === '.' || match === '..') throw new SceneLoadError('notFound', { path: match })
  return `${baseURL}data/${match}/`
}

const NO_CACHE = { cache: 'no-cache' } as const

const statusError = (response: { status: number, statusText: string }) => new Error(`${response.status} ${response.statusText}`)

async function fetchOk(fetchFn: Fetcher, url: string, path: string) {
  let response
  try {
    response = await fetchFn(url, NO_CACHE)
  } catch (cause) {
    throw new SceneLoadError('notFound', { path }, { cause })
  }
  if (!response.ok) throw new SceneLoadError('notFound', { path }, { cause: statusError(response) })
  return response
}

async function loadMeta(base: string, fetchFn: Fetcher): Promise<SceneMeta> {
  const response = await fetchOk(fetchFn, `${base}meta.json`, base)
  try {
    return parseMeta(await response.json())
  } catch (cause) {
    // a host that answers a missing file with its HTML page ends up here
    throw new SceneLoadError('notFound', { path: base }, { cause })
  }
}

/** Distant scenes (player with the ball under ~80 px) and scenes with a bouncing ball are not reliable. */
function checkQuality(meta: SceneMeta): void {
  const q = meta.quality
  if (!q || q.ok) return
  if (!q.near) throw new SceneLoadError('tooFar', { height: q.leadHeightPx ?? '?', min: q.minPx ?? '?' })
  throw new SceneLoadError('ballJumps', { count: q.ballJumps ?? 0 })
}

/** Loads the scene at `base` (a directory url ending in '/'): meta.json and the tracks, the pose chunks later on demand. */
export async function loadTrack(base: string, fetchFn: Fetcher, options: TrackOptions = {}): Promise<Track> {
  const meta = await loadMeta(base, fetchFn)
  if (!options.allowFar) checkQuality(meta)

  const { frames, entities, tracks } = meta
  const buffer = await (await fetchOk(fetchFn, base + tracks.file, base)).arrayBuffer()
  // a cut-off file would be read as positions that are neither there nor marked missing
  const expected = frames * entities.length * 3
  if (buffer.byteLength !== expected * 2) {
    throw new SceneLoadError('truncated', { file: tracks.file, got: Math.floor(buffer.byteLength / 2), expected })
  }
  const data = new Int16Array(buffer)
  const stride = entities.length * 3
  const { scale, missing } = tracks

  const poses = meta.poses
  const playerSlots = new Map<number, number>()
  for (const [i, e] of entities.entries()) if (e.kind === 'player') playerSlots.set(i, playerSlots.size)
  const joints = poses?.skeleton.joints ?? []
  const bones = poses?.skeleton.bones ?? []
  const jointCount = joints.length
  const jointIndex = Object.fromEntries(joints.map((j, i) => [j.name, i]))

  // chunk number -> Int16Array | null (loading) | false (missing)
  const chunkCache = new Map<number, Int16Array | null | false>()
  // chunk number -> the fetch in flight and its outcome (removed once it has settled)
  const inFlight = new Map<number, Promise<'loaded' | 'failed'>>()

  async function fetchChunk(p: PosesMeta, c: number): Promise<Int16Array> {
    const file = p.path.replace('{chunk}', String(c).padStart(3, '0'))
    const buf = await (await fetchOk(fetchFn, base + file, base + file)).arrayBuffer()
    // every chunk is written for chunkFrames frames, the last one padded
    const expectedValues = p.chunkFrames * playerSlots.size * jointCount * 3
    if (buf.byteLength !== expectedValues * 2) throw new SceneLoadError('truncated', { file, got: Math.floor(buf.byteLength / 2), expected: expectedValues })
    return new Int16Array(buf)
  }

  /** Number of the chunk that holds `frame`, -1 when there is none. */
  function chunkOf(frame: number): number {
    if (!poses) return -1
    const c = Math.floor(frame / poses.chunkFrames)
    return c >= 0 && c < poses.chunks ? c : -1
  }

  function poseState(frame: number): PoseState {
    const c = chunkOf(frame)
    if (c < 0) return 'none'
    const cached = chunkCache.get(c)
    return cached ? 'loaded' : cached === false ? 'failed' : 'pending'
  }

  async function loadPoses(frame: number): Promise<Exclude<PoseState, 'pending'>> {
    for (;;) {
      const state = poseState(frame)
      if (state !== 'pending') return state
      poseChunk(frame)
      // Another chunk may evict a successful result before this continuation runs; reload that one. Preserve this fetch's failure
      // outcome even if another chunk evicts its cache marker before we resume, so a failed request cannot retry forever.
      const outcome = await inFlight.get(chunkOf(frame))
      if (outcome === 'failed') return outcome
    }
  }

  function poseChunk(frame: number): Int16Array | null {
    const c = chunkOf(frame)
    if (!poses || c < 0) return null
    const cached = chunkCache.get(c)
    if (cached !== undefined) return cached || null
    chunkCache.set(c, null)
    const fetching = fetchChunk(poses, c)
      .then((chunk) => {
        chunkCache.set(c, chunk)
        for (const key of chunkCache.keys()) if (Math.abs(key - c) > 4) chunkCache.delete(key)
        return 'loaded' as const
      })
      .catch((cause: unknown) => {
        chunkCache.set(c, false)
        options.onWarning?.({ code: 'poseChunk', chunk: c, cause })
        return 'failed' as const
      })
      .finally(() => inFlight.delete(c))
    inFlight.set(c, fetching)
    return null
  }

  const clamp = (f: number) => Math.min(frames - 1, Math.max(0, f))

  /** Height as stored; players of the own tracking carry the missing marker there (or its clamped neighbour): they are on the ground. */
  const height = (i: number) => (data[i] === missing || (missing < 0 && data[i] === missing + 1) ? 0 : data[i]!)

  function sample(entity: number, t: number, out: Point): boolean {
    const f0 = clamp(Math.floor(t))
    const f1 = Math.min(frames - 1, f0 + 1)
    const i0 = f0 * stride + entity * 3
    const i1 = f1 * stride + entity * 3
    if (data[i0] === missing) return false
    const a = data[i1] === missing ? 0 : t - f0
    const x = data[i0]! + (data[i1]! - data[i0]!) * a
    const y = data[i0 + 1]! + (data[i1 + 1]! - data[i0 + 1]!) * a
    const z = height(i0 + 2) + (height(i1 + 2) - height(i0 + 2)) * a
    out.set(x * scale, z * scale, -y * scale) // pitch: x length, y width, z up
    return true
  }

  function samplePose(slot: number, t: number, root: { x: number, z: number }, out: Point[]): boolean {
    if (!poses) return false // a scene without poses: the caller draws the simple figure
    const f0 = clamp(Math.floor(t))
    const f1 = Math.min(frames - 1, f0 + 1)
    const c0 = poseChunk(f0)
    if (!c0) return false
    const perFrame = playerSlots.size * jointCount * 3
    const o0 = (f0 % poses.chunkFrames) * perFrame + slot * jointCount * 3
    if (c0[o0] === poses.missing) return false
    let c1 = poseChunk(f1)
    let o1 = (f1 % poses.chunkFrames) * perFrame + slot * jointCount * 3
    if (!c1 || c1[o1] === poses.missing) {
      c1 = c0
      o1 = o0
    }
    const a = t - f0
    const k = poses.scale
    for (let j = 0; j < jointCount; j++) {
      const i0 = o0 + j * 3
      const i1 = o1 + j * 3
      const x = c0[i0]! + (c1[i1]! - c0[i0]!) * a
      const y = c0[i0 + 1]! + (c1[i1 + 1]! - c0[i0 + 1]!) * a
      const z = c0[i0 + 2]! + (c1[i1 + 2]! - c0[i0 + 2]!) * a
      out[j]!.set(root.x + x * k, z * k, root.z - y * k)
    }
    return true
  }

  function clockParts(frame: number): ClockParts {
    const p = meta.periods.findLast((q) => frame >= q.startFrame) ?? meta.periods[0]!
    const sec = Math.floor((frame - p.startFrame) / meta.fps) + (p.clockStartS ?? (p.id - 1) * 45 * 60)
    const mm = String(Math.floor(sec / 60)).padStart(2, '0')
    return { period: p.id, time: `${mm}:${String(sec % 60).padStart(2, '0')}` }
  }

  return {
    meta,
    frames,
    entities,
    length: meta.pitch.length,
    width: meta.pitch.width,
    poses,
    playerSlots,
    joints,
    bones,
    jointIndex,
    sample,
    samplePose,
    preload: (frame) => { poseChunk(frame) },
    poseState,
    loadPoses,
    clockParts,
  }
}
