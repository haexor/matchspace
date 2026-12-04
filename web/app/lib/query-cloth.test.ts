import { describe, expect, it } from 'vitest'
import { parseMatchQuery } from './query'

// 025 (contracts/viewer-switch.md): the cloth motion's address parameter.
describe('cloth parameter', () => {
  it('leaves the stored choice in charge when absent or not 0/1', () => {
    expect(parseMatchQuery({}).cloth).toBeNull()
    expect(parseMatchQuery({ cloth: 'yes' }).cloth).toBeNull()
  })

  it('switches cloth motion on and off', () => {
    expect(parseMatchQuery({ cloth: '1' }).cloth).toBe(true)
    expect(parseMatchQuery({ cloth: '0' }).cloth).toBe(false)
  })
})
