import { describe, expect, it } from 'vitest'
import { parseMatchQuery, parseSquadQuery } from './query'

// 019 T062: the face layer of the address, on every page that shows a scene.
describe('face query', () => {
  it('is ai by default and video on request; anything else is ai', () => {
    expect(parseSquadQuery({ match: 'm' }).face).toBe('ai')
    expect(parseSquadQuery({ match: 'm', face: 'video' }).face).toBe('video')
    expect(parseMatchQuery({ face: 'none' }).face).toBe('ai')
  })
})
