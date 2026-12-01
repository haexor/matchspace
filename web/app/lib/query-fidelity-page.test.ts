import { describe, expect, it } from 'vitest'
import { DEFAULT_MATCH, parseFidelityQuery } from './query'

describe('parseFidelityQuery', () => {
  it('has defaults', () => {
    expect(parseFidelityQuery({})).toEqual({ match: DEFAULT_MATCH, run: 'latest', moment: null, player: null })
  })

  it('reads match, run, moment and player; a moment must be a whole frame', () => {
    expect(parseFidelityQuery({ match: 's', run: 'baseline', moment: '62', player: 'own-6' })).toEqual({ match: 's', run: 'baseline', moment: 62, player: 'own-6' })
    expect(parseFidelityQuery({ moment: '1.5' }).moment).toBeNull()
    expect(parseFidelityQuery({ moment: '-3' }).moment).toBeNull()
    expect(parseFidelityQuery({ moment: 'x' }).moment).toBeNull()
  })
})
