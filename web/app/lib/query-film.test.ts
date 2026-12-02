import { describe, expect, it } from 'vitest'
import { parseMatchQuery } from './query'

// 022 US4 (contracts/viewer.md): the camera look's address parameters.
describe('film parameters', () => {
  it('leave the stored choice in charge when absent', () => {
    const q = parseMatchQuery({})
    expect(q.film).toBeNull()
    expect(q.filmParts).toEqual({})
    expect(q.mbSamples).toBe(4)
  })

  it('switch the whole look and single parts', () => {
    const q = parseMatchQuery({ 'film': '0', 'film.grain': '1', 'film.dof': '0', 'film.bloom': 'yes', 'film.bogus': '1' })
    expect(q.film).toBe(false)
    expect(q.filmParts).toEqual({ grain: true, dof: false })
    expect(parseMatchQuery({ film: '1' }).film).toBe(true)
  })

  it('keeps the motion-blur sub-frames within 2 … 16', () => {
    expect(parseMatchQuery({ mbSamples: '8' }).mbSamples).toBe(8)
    expect(parseMatchQuery({ mbSamples: '1' }).mbSamples).toBe(2)
    expect(parseMatchQuery({ mbSamples: '99' }).mbSamples).toBe(16)
    expect(parseMatchQuery({ mbSamples: 'x' }).mbSamples).toBe(4)
  })
})
