import { describe, expect, it } from 'vitest'
import { parseMatchQuery } from './query'

describe('fidelity=1 on the match page', () => {
  it('is on only for the value 1', () => {
    expect(parseMatchQuery({ fidelity: '1' }).fidelity).toBe(true)
    expect(parseMatchQuery({ fidelity: '0' }).fidelity).toBe(false)
    expect(parseMatchQuery({ fidelity: 'yes' }).fidelity).toBe(false)
    expect(parseMatchQuery({}).fidelity).toBe(false)
  })
})
