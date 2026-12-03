import { describe, expect, it } from 'vitest'
import { parseMatchQuery } from './query'

// 022 US4 (contracts/viewer.md): the camera look's address parameters.
describe('film parameters', () => {
  it('leave the stored choice in charge when absent', () => {
    const q = parseMatchQuery({})
    expect(q.film).toBeNull()
    expect(q.filmParts).toEqual({})
  })

  it('switch the whole look and single parts', () => {
    const q = parseMatchQuery({ 'film': '0', 'film.grain': '1', 'film.dof': '0', 'film.bloom': 'yes', 'film.bogus': '1' })
    expect(q.film).toBe(false)
    expect(q.filmParts).toEqual({ grain: true, dof: false })
    expect(parseMatchQuery({ film: '1' }).film).toBe(true)
  })
})
