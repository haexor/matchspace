import { describe, expect, it } from 'vitest'
import { buildMeta } from './scene.fixture'
import { parseMeta, previousMotion } from './meta'

const parse = (patch: Record<string, unknown>) => parseMeta({ ...buildMeta({ poses: true }), ...patch })

describe('parseMeta', () => {
  it('accepts a scene and keeps the fields only the scene modules read', () => {
    const meta = parse({ looks: { file: 'looks.png' }, pitch: { length: 105, width: 68, texture: { file: 'ground.jpg' } } })
    expect(meta.frames).toBe(10)
    expect(meta.looks).toEqual({ file: 'looks.png' })
    expect(meta.pitch.texture).toEqual({ file: 'ground.jpg' })
    expect(meta.poses?.skeleton.joints.map((j) => j.name)).toEqual(['pelvis', 'head'])
    expect(meta.quality).toBeNull()
  })

  it('accepts a scene without poses', () => {
    expect(parseMeta(buildMeta()).poses).toBeNull()
  })

  it.each([
    ['not an object', null, /meta must be an object/],
    ['a missing frame rate', { fps: undefined }, /fps must be a number/],
    ['no frames', { frames: 0 }, /frames must be positive/],
    ['a text instead of the pitch', { pitch: 'big' }, /pitch must be an object/],
    ['no periods', { periods: [] }, /periods must be not empty/],
    ['an unknown entity kind', { entities: [{ id: 'x', kind: 'dog' }] }, /entities\[0\]\.kind/],
    ['a player of an unknown team', { entities: [{ id: 'x', kind: 'player', team: 'moon' }] }, /team must be a key of teams/],
    ['tracks without a file', { tracks: { scale: 0.01, missing: -1 } }, /tracks\.file must be a string/],
    ['a bone to a joint that does not exist', { poses: { ...(buildMeta({ poses: true }).poses as object), skeleton: { joints: [{ name: 'a', radius: 1, part: 'skin' }], bones: [{ from: 0, to: 5, radius: 1, part: 'skin' }] } } }, /bones\[0\]\.to must be a joint index/],
  ])('rejects %s', (_name, patch, message) => {
    const raw = patch === null ? null : { ...buildMeta({ poses: true }), ...patch }
    expect(() => parseMeta(raw)).toThrow(message)
  })
})

describe('previousMotion', () => {
  it('names the folder of the previous motion', () => {
    expect(previousMotion(parse({ motion: { version: 'abc', previous: 'motion.previous/' } }))).toBe('motion.previous/')
  })

  it('is null without one or for a value that is no plain folder name', () => {
    expect(previousMotion(parse({}))).toBeNull()
    expect(previousMotion(parse({ motion: { version: 'abc' } }))).toBeNull()
    expect(previousMotion(parse({ motion: { previous: '../other/' } }))).toBeNull()
    expect(previousMotion(parse({ motion: { previous: 'a/b' } }))).toBeNull()
  })
})
