import { describe, expect, it } from 'vitest'
import { createFrameMeter } from './frame-meter'

describe('createFrameMeter', () => {
  it('reports the mean frame time once per window', () => {
    const meter = createFrameMeter(100)
    const out: Array<number | null> = []
    for (let t = 0; t <= 220; t += 20) out.push(meter.tick(t))
    expect(out.filter((v) => v !== null)).toEqual([20, 20])
    expect(out[5]).toBe(20)      // t = 100: the first window is complete
  })
})
