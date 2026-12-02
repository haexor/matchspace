import { describe, expect, it } from 'vitest'
import { parseMatchQuery } from './query'
import { LEVELS } from './scene/quality'

// 022 US1: sky=0 brings back today's lights; the level decides whether the sky light is offered at all.
describe('sky on the match page', () => {
  it('is on unless sky=0', () => {
    expect(parseMatchQuery({}).sky).toBe(true)
    expect(parseMatchQuery({ sky: '1' }).sky).toBe(true)
    expect(parseMatchQuery({ sky: '0' }).sky).toBe(false)
  })

  it('is offered at standard and high, not at low', () => {
    expect(LEVELS.high.effects.sky).toBe(true)
    expect(LEVELS.standard.effects.sky).toBe(true)
    expect(LEVELS.low.effects.sky).toBe(false)
  })
})
