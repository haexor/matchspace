import { describe, expect, it, vi } from 'vitest'
import { MISSING, buildMeta, stubFetch, trackBuffer } from './scene.fixture'
import { SceneLoadError, loadTrack, sceneBase } from './track'
import type { Point, TrackWarning } from './track'

const BASE = 'data/test/'
type Pos = [number, number, number] | null
const point = () => {
  const p = { x: NaN, y: NaN, z: NaN, set(x: number, y: number, z: number) { p.x = x; p.y = y; p.z = z } }
  return p
}

/** Frame f: the first player at (100 f, 200, 50) in centimetres, the second missing in frame 2, the ball at rest. */
function rows(frames: number): Pos[][] {
  return Array.from({ length: frames }, (_, f): Pos[] => [[100 * f, 200, 50], f === 2 ? null : [0, 0, 0], [10, 20, 30]])
}

function scene(options: Parameters<typeof buildMeta>[0] = {}, extra: Record<string, Parameters<typeof stubFetch>[0][string]> = {}) {
  const frames = options.frames ?? 10
  return stubFetch({ [`${BASE}meta.json`]: buildMeta(options), [`${BASE}tracks.bin`]: trackBuffer(rows(frames)), ...extra })
}

const failure = async (promise: Promise<unknown>) => {
  const error = await promise.then(() => null, (e: unknown) => e)
  expect(error).toBeInstanceOf(SceneLoadError)
  return error as SceneLoadError
}

describe('loadTrack: positions', () => {
  it('maps pitch x, y, z to Three x, z, -y and scales centimetres to metres', async () => {
    const track = await loadTrack(BASE, scene())
    const p = point()
    expect(track.sample(0, 3, p)).toBe(true)
    expect([p.x, p.y, p.z]).toEqual([3, 0.5, -2])
  })

  it('interpolates between frames and holds the last frame beyond the end', async () => {
    const track = await loadTrack(BASE, scene())
    const p = point()
    track.sample(0, 3.25, p)
    expect(p.x).toBeCloseTo(3.25)
    track.sample(0, 99, p)
    expect(p.x).toBeCloseTo(9)
  })

  it('reports a missing position and does not interpolate towards one', async () => {
    const track = await loadTrack(BASE, scene())
    const p = point()
    expect(track.sample(1, 2, p)).toBe(false)
    expect(track.sample(1, 1.5, p)).toBe(true) // frame 2 is missing: stays at frame 1
    expect(p.x).toBeCloseTo(0)
    expect(p.z).toBeCloseTo(0)
  })

  it('puts a player without a measured height on the ground', async () => {
    for (const unmeasured of [MISSING, MISSING + 1]) {
      const values = rows(10).map((row) => row.map((q): [number, number, number] | null => q && [q[0], q[1], unmeasured]))
      const track = await loadTrack(BASE, stubFetch({ [`${BASE}meta.json`]: buildMeta(), [`${BASE}tracks.bin`]: trackBuffer(values) }))
      const p = { x: 0, y: 9, z: 0, set(x: number, y: number, z: number) { Object.assign(this, { x, y, z }) } }
      expect(track.sample(0, 0.5, p)).toBe(true)
      expect(p.y).toBe(0)
    }
  })

  it('numbers the players for the pose rows, not the ball', async () => {
    const track = await loadTrack(BASE, scene())
    expect([...track.playerSlots]).toEqual([[0, 0], [1, 1]])
  })
})

describe('loadTrack: errors', () => {
  it('reports a missing scene folder as notFound with the folder', async () => {
    const error = await failure(loadTrack(BASE, stubFetch({})))
    expect(error.code).toBe('notFound')
    expect(error.params).toEqual({ path: BASE })
  })

  it('reports a network failure as notFound and keeps the cause', async () => {
    const cause = new TypeError('offline')
    const error = await failure(loadTrack(BASE, stubFetch({ [`${BASE}meta.json`]: cause })))
    expect(error.code).toBe('notFound')
    expect(error.cause).toBe(cause)
  })

  it('reports an answer that is not meta.json (an HTML page with status 200) as notFound', async () => {
    const error = await failure(loadTrack(BASE, stubFetch({ [`${BASE}meta.json`]: new ArrayBuffer(4) })))
    expect(error.code).toBe('notFound')
    expect(error.cause).toBeInstanceOf(SyntaxError)
  })

  it('reports invalid meta.json as notFound', async () => {
    const error = await failure(loadTrack(BASE, stubFetch({ [`${BASE}meta.json`]: { frames: 3 } })))
    expect(error.code).toBe('notFound')
    expect(error.cause).toBeInstanceOf(TypeError)
  })

  it('reports a missing tracks file as notFound', async () => {
    const error = await failure(loadTrack(BASE, stubFetch({ [`${BASE}meta.json`]: buildMeta() })))
    expect(error.code).toBe('notFound')
  })

  it('reports a cut-off tracks file as truncated with the counts', async () => {
    const cut = trackBuffer(rows(10)).slice(0, 2 * (10 * 3 * 3 - 5))
    const error = await failure(loadTrack(BASE, stubFetch({ [`${BASE}meta.json`]: buildMeta(), [`${BASE}tracks.bin`]: cut })))
    expect(error.code).toBe('truncated')
    expect(error.params).toEqual({ file: 'tracks.bin', got: 85, expected: 90 })
  })

  it('reports a tracks file with an odd number of bytes as truncated', async () => {
    const error = await failure(loadTrack(BASE, stubFetch({ [`${BASE}meta.json`]: buildMeta(), [`${BASE}tracks.bin`]: new ArrayBuffer(181) })))
    expect(error.code).toBe('truncated')
  })
})

describe('loadTrack: quality gate', () => {
  const far = { ok: false, near: false, leadHeightPx: 61.5, minPx: 80 }
  const bouncing = { ok: false, near: true, ballJumps: 4 }

  it('refuses a scene that is too far away, with the heights', async () => {
    const error = await failure(loadTrack(BASE, scene({ quality: far })))
    expect(error.code).toBe('tooFar')
    expect(error.params).toEqual({ height: 61.5, min: 80 })
  })

  it('refuses a scene in which the ball jumps, with the count', async () => {
    const error = await failure(loadTrack(BASE, scene({ quality: bouncing })))
    expect(error.code).toBe('ballJumps')
    expect(error.params).toEqual({ count: 4 })
  })

  it('opens both with allowFar', async () => {
    expect((await loadTrack(BASE, scene({ quality: far }), { allowFar: true })).frames).toBe(10)
    expect((await loadTrack(BASE, scene({ quality: bouncing }), { allowFar: true })).frames).toBe(10)
  })

  it('opens a scene whose gate passed', async () => {
    expect((await loadTrack(BASE, scene({ quality: { ok: true, near: true } }))).frames).toBe(10)
  })
})

describe('clockParts', () => {
  const periods = [{ id: 1, startFrame: 0, endFrame: 99 }, { id: 2, startFrame: 100, endFrame: 199, clockStartS: 3894 }]

  it('counts from the start of the period, with the half as default offset', async () => {
    const track = await loadTrack(BASE, scene({ frames: 200, periods }))
    expect(track.clockParts(0)).toEqual({ period: 1, time: '00:00' })
    expect(track.clockParts(99)).toEqual({ period: 1, time: '00:03' })
    expect(track.clockParts(100)).toEqual({ period: 2, time: '64:54' })
    expect(track.clockParts(100 + 25 * 7)).toEqual({ period: 2, time: '65:01' })
  })

  it('uses the first period before its start', async () => {
    const track = await loadTrack(BASE, scene({ periods: [{ id: 2, startFrame: 5 }] }))
    expect(track.clockParts(0).period).toBe(2)
    expect(track.clockParts(5).time).toBe('45:00')
  })
})

describe('pose chunks', () => {
  /** Two players, two joints, chunks of four frames; the value of a joint coordinate is its chunk number in millimetres. */
  const chunk = (n: number, fill?: (frame: number) => number | null) => {
    const values: number[] = []
    for (let frame = 0; frame < 4; frame++) {
      const v = fill ? fill(frame) : n
      for (let i = 0; i < 2 * 2 * 3; i++) values.push(v ?? MISSING)
    }
    return new Int16Array(values).buffer
  }
  const posed = (extra: Record<string, ArrayBuffer | number> = {}) => scene({ frames: 10, poses: true }, {
    [`${BASE}poses/000.bin`]: chunk(1000),
    [`${BASE}poses/001.bin`]: chunk(2000),
    ...extra,
  })
  const joints = () => [point(), point()]

  it('draws without a pose until the chunk has arrived, then reads it', async () => {
    const track = await loadTrack(BASE, posed())
    const out = joints()
    expect(track.samplePose(0, 1, { x: 10, z: 5 }, out)).toBe(false)
    await vi.waitFor(() => expect(track.samplePose(0, 1, { x: 10, z: 5 }, out)).toBe(true))
    // x = root.x + x * scale, y up = z * scale, z = root.z - y * scale
    expect([out[0].x, out[0].y, out[0].z]).toEqual([11, 1, 4])
  })

  it('blends with the first frame of the next chunk when it is loaded, and uses its own frame otherwise', async () => {
    const track = await loadTrack(BASE, posed())
    const out = joints()
    track.preload(0)
    track.preload(4)
    await vi.waitFor(() => expect(track.samplePose(0, 0, { x: 0, z: 0 }, out)).toBe(true))
    await vi.waitFor(() => expect(track.samplePose(0, 3.5, { x: 0, z: 0 }, out)).toBe(true))
    expect(out[0].y).toBeCloseTo(1.5)
    const alone = await loadTrack(BASE, posed({ [`${BASE}poses/001.bin`]: new ArrayBuffer(0) }))
    alone.preload(0)
    await vi.waitFor(() => expect(alone.samplePose(0, 3.5, { x: 0, z: 0 }, out)).toBe(true))
    expect(out[0].y).toBeCloseTo(1)
  })

  it('loadPoses settles once the chunk has arrived or failed and says which', async () => {
    const warnings: TrackWarning[] = []
    const track = await loadTrack(BASE, posed({ [`${BASE}poses/001.bin`]: new ArrayBuffer(0) }), { onWarning: (w) => warnings.push(w) })
    const out = joints()
    expect(track.poseState(1)).toBe('pending')
    await expect(track.loadPoses(1)).resolves.toBe('loaded')
    expect(track.poseState(1)).toBe('loaded')
    expect(track.samplePose(0, 1, { x: 0, z: 0 }, out)).toBe(true)
    await expect(track.loadPoses(5)).resolves.toBe('failed') // a chunk of the wrong length
    expect(track.poseState(5)).toBe('failed')
    expect(track.samplePose(0, 5, { x: 0, z: 0 }, out)).toBe(false)
    expect(warnings.map((w) => w.chunk)).toEqual([1])
    await expect(track.loadPoses(2)).resolves.toBe('loaded') // loaded already
  })

  it('loadPoses tells a failed download from a pose the loaded chunk marks missing', async () => {
    const track = await loadTrack(BASE, posed({ [`${BASE}poses/000.bin`]: chunk(0, (frame) => (frame === 2 ? null : 1000)), [`${BASE}poses/001.bin`]: 503 }))
    const out = joints()
    await expect(track.loadPoses(2)).resolves.toBe('loaded')
    expect(track.samplePose(0, 2, { x: 0, z: 0 }, out)).toBe(false) // no pose in the data
    await expect(track.loadPoses(4)).resolves.toBe('failed') // no pose because the download failed
  })

  it('loadPoses reports frames without pose data as none', async () => {
    const without = await loadTrack(BASE, scene())
    await expect(without.loadPoses(1)).resolves.toBe('none')
    expect(without.poseState(1)).toBe('none')
    const track = await loadTrack(BASE, posed())
    await expect(track.loadPoses(9999)).resolves.toBe('none')
  })

  it('loadPoses loads a chunk again that another chunk pushed out of the cache', async () => {
    const files = Object.fromEntries(Array.from({ length: 8 }, (_, c) => [`${BASE}poses/${String(c).padStart(3, '0')}.bin`, chunk(c)]))
    const fetchFn = scene({ frames: 32, poses: true }, files)
    const track = await loadTrack(BASE, fetchFn)
    await track.loadPoses(0)
    await track.loadPoses(28) // chunk 7 drops chunk 0
    expect(track.poseState(0)).toBe('pending')
    await expect(track.loadPoses(0)).resolves.toBe('loaded')
    expect(fetchFn.calls.filter((url) => url.endsWith('poses/000.bin'))).toHaveLength(2)
  })

  it('treats a frame marked missing as no pose', async () => {
    const track = await loadTrack(BASE, posed({ [`${BASE}poses/000.bin`]: chunk(0, (frame) => (frame === 2 ? null : 1000)) }))
    track.preload(0)
    const out = joints()
    await vi.waitFor(() => expect(track.samplePose(0, 1, { x: 0, z: 0 }, out)).toBe(true))
    expect(track.samplePose(0, 2, { x: 0, z: 0 }, out)).toBe(false)
  })

  it('returns false for frames beyond the chunks and for scenes without poses', async () => {
    const withPoses = await loadTrack(BASE, posed())
    expect(withPoses.samplePose(0, 9999, { x: 0, z: 0 }, joints())).toBe(false)
    const without = await loadTrack(BASE, scene())
    expect(without.samplePose(0, 1, { x: 0, z: 0 }, [])).toBe(false)
    expect(without.joints).toEqual([])
  })

  it('rejects a chunk of the wrong length with a warning, and asks for it once', async () => {
    const warnings: TrackWarning[] = []
    const short = chunk(1000).slice(0, 10)
    const fetchFn = posed({ [`${BASE}poses/000.bin`]: short })
    const track = await loadTrack(BASE, fetchFn, { onWarning: (w) => warnings.push(w) })
    const out = joints()
    track.preload(0)
    await vi.waitFor(() => expect(warnings).toHaveLength(1))
    expect(warnings[0].code).toBe('poseChunk')
    expect(warnings[0].chunk).toBe(0)
    expect(warnings[0].cause).toMatchObject({ code: 'truncated' })
    expect(track.samplePose(0, 1, { x: 0, z: 0 }, out)).toBe(false)
    expect(fetchFn.calls.filter((c) => c.endsWith('poses/000.bin'))).toHaveLength(1)
  })

  it('warns about a chunk that cannot be fetched', async () => {
    const warnings: TrackWarning[] = []
    const track = await loadTrack(BASE, scene({ frames: 10, poses: true }), { onWarning: (w) => warnings.push(w) })
    track.preload(5)
    await vi.waitFor(() => expect(warnings).toHaveLength(1))
    expect(warnings[0].chunk).toBe(1)
  })

  it('keeps no state between two loaded scenes', async () => {
    const a = await loadTrack(BASE, posed())
    const b = await loadTrack(BASE, posed({ [`${BASE}poses/000.bin`]: chunk(3000) }))
    const out: Point[] = joints()
    a.preload(0)
    await vi.waitFor(() => expect(a.samplePose(0, 0, { x: 0, z: 0 }, out)).toBe(true))
    expect(b.samplePose(0, 0, { x: 0, z: 0 }, out)).toBe(false)
  })
})

describe('sceneBase', () => {
  it('puts a plain scene name under the base url', () => {
    expect(sceneBase('/', 'game1')).toBe('/data/game1/')
    expect(sceneBase('/viewer/', 'veo-scene_4928.v2')).toBe('/viewer/data/veo-scene_4928.v2/')
  })

  it.each(['', '..', '.', 'a/b', '../x', 'a b', 'a?b', 'a#b', 'a%2fb', 'a\\b'])('rejects the scene name "%s"', (match) => {
    expect(() => sceneBase('/', match)).toThrow(SceneLoadError)
  })
})
