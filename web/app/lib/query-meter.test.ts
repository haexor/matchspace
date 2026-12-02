import { describe, expect, it } from 'vitest'
import { parseMatchQuery } from './query'

// 022 T005: meter=1 shows the frame time and the GPU in the match view.
describe('meter=1 on the match page', () => {
  it('is on only for the value 1', () => {
    expect(parseMatchQuery({ meter: '1' }).meter).toBe(true)
    expect(parseMatchQuery({ meter: '0' }).meter).toBe(false)
    expect(parseMatchQuery({ meter: null }).meter).toBe(false)
    expect(parseMatchQuery({}).meter).toBe(false)
  })

  it('leaves the other parameters alone', () => {
    const q = parseMatchQuery({ meter: '1', quality: 'high', fidelity: '1' })
    expect(q.quality).toBe('high')
    expect(q.fidelity).toBe(true)
  })
})
