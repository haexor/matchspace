import { describe, expect, it } from 'vitest'
import { DEFAULT_PRINT, numberPrint, printColour } from './number-print'

describe('numberPrint', () => {
  it('takes the measured place, size and colour', () => {
    expect(numberPrint({ colour: '#F0F0F0', centre: 0.45, height: 0.33, frames: 61, source: 'video' }))
      .toEqual({ centre: 0.45, height: 0.33, colour: '#f0f0f0', source: 'video' })
  })

  it('falls back to the constants without a valid block', () => {
    expect(numberPrint(undefined)).toBe(DEFAULT_PRINT)
    expect(numberPrint({ centre: 1.2, height: 0.3 })).toBe(DEFAULT_PRINT)
    expect(numberPrint({ centre: 0.5 })).toBe(DEFAULT_PRINT)
    expect(DEFAULT_PRINT).toMatchObject({ centre: 0.46, height: 0.34 })
  })

  it('keeps a measured place with an unreadable colour', () => {
    expect(numberPrint({ centre: 0.5, height: 0.3, colour: 'white' }).colour).toBeNull()
  })
})

describe('printColour', () => {
  it('uses the measured colour, otherwise the luminance rule', () => {
    expect(printColour({ ...DEFAULT_PRINT, colour: '#123456' }, 30)).toBe('#123456')
    expect(printColour(DEFAULT_PRINT, 200)).toBe('#1a1a1a')
    expect(printColour(DEFAULT_PRINT, 60)).toBe('#f4f4f4')
  })
})
