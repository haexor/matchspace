import { describe, expect, it } from 'vitest'
import { buildMeta, stubFetch, trackBuffer } from '~/lib/scene/scene.fixture'
import { loadTrack } from '~/lib/scene/track'
import { pickPlayer, playerOptions, startFrame } from './roster'

async function scene(poses: boolean) {
  const frames = 10
  const rows = Array.from({ length: frames }, () => [[0, 0, 0], [0, 0, 0], [0, 0, 0]] as Array<[number, number, number]>)
  const fetchFn = stubFetch({ '/s/meta.json': buildMeta({ frames, poses }), '/s/tracks.bin': trackBuffer(rows) })
  return loadTrack('/s/', fetchFn)
}

describe('playerOptions', () => {
  it('lists the players of a scene with poses, labelled with number and team', async () => {
    const options = playerOptions(await scene(true))
    expect(options.map((o) => [o.id, o.slot, o.label])).toEqual([
      ['home-1', 0, 'home-1 · 1 (Home)'],
      ['away-2', 1, 'away-2 (Away)'],
    ])
    expect(options[1]?.entity).toBe(1)
  })

  it('lists nobody for a scene without poses', async () => {
    expect(playerOptions(await scene(false))).toEqual([])
  })
})

describe('pickPlayer', () => {
  const options = [
    { id: 'a', entity: 0, slot: 0, label: 'a' },
    { id: 'b', entity: 1, slot: 1, label: 'b' },
  ]

  it('takes the requested player, else the first, else nothing', () => {
    expect(pickPlayer(options, 'b')?.id).toBe('b')
    expect(pickPlayer(options, 'ball')?.id).toBe('a')
    expect(pickPlayer(options, null)?.id).toBe('a')
    expect(pickPlayer([], 'a')).toBeNull()
  })
})

describe('startFrame', () => {
  it('starts in the middle of the scene and keeps a requested frame inside it (0 is a frame)', () => {
    expect(startFrame(null, 11)).toBe(5)
    expect(startFrame(0, 11)).toBe(0)
    expect(startFrame(22, 100)).toBe(22)
    expect(startFrame(500, 100)).toBe(99)
    expect(startFrame(-3, 100)).toBe(0)
  })
})
