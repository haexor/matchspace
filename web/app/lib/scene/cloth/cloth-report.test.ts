import { describe, expect, it } from 'vitest'
import { REGION, motionEvents, percentile, regionsOf, stretchDelta, swingAfter } from './cloth-report'

const FPS = 25

describe('motion events (stops and turns of the root)', () => {
  it('finds a stop: the speed falls by more than 1.5 m/s within 0.3 s', () => {
    const path = Array.from({ length: 50 }, (_, f) => ({ x: 0, z: f < 20 ? f * 0.2 : 20 * 0.2 + (f - 20) * 0.01 }))
    const events = motionEvents(path, FPS)
    expect(events).toHaveLength(1)
    expect(events[0]).toBeGreaterThanOrEqual(19)
    expect(events[0]).toBeLessThanOrEqual(21)
  })

  it('finds a turn: the heading changes by more than 45° within 0.3 s while moving', () => {
    const path = Array.from({ length: 50 }, (_, f) => (f < 25 ? { x: 0, z: f * 0.12 } : { x: (f - 25) * 0.12, z: 25 * 0.12 }))
    expect(motionEvents(path, FPS)).toHaveLength(1)
  })

  it('ignores steady running and turning on the spot', () => {
    expect(motionEvents(Array.from({ length: 50 }, (_, f) => ({ x: 0, z: f * 0.2 })), FPS)).toEqual([])
    expect(motionEvents(Array.from({ length: 50 }, (_, f) => ({ x: 0.001 * Math.cos(f), z: 0.001 * Math.sin(f) })), FPS)).toEqual([])
  })

  it('does not infer movement across missing poses or from a fabricated origin', () => {
    const stoppedAwayFromOrigin = [undefined, ...Array.from({ length: 50 }, () => ({ x: 10, z: 4 }))]
    expect(motionEvents(stoppedAwayFromOrigin, FPS)).toEqual([])
    const path: Array<{ x: number, z: number } | undefined> = Array.from({ length: 50 }, (_, f) => ({ x: 0, z: f < 20 ? f * 0.2 : 4 + (f - 20) * 0.01 }))
    path[20] = undefined
    expect(motionEvents(path, FPS)).toEqual([])
  })
})

describe('swing and settling after an event', () => {
  it('takes the peak in the window and the time until the series stays below 20 % of it', () => {
    const series = Array.from({ length: 60 }, (_, f) => (f < 10 ? 0 : 0.03 * Math.exp(-(f - 12) / 3) * (f >= 12 ? 1 : (f - 9) / 3)))
    const { peaks, settles } = swingAfter(series, [10], FPS)
    expect(peaks[0]).toBeCloseTo(0.03, 3)
    const below = Math.log(1 / 0.2) * 3            // frames after the peak until 20 %
    expect(settles[0]).toBeCloseTo(Math.ceil(below) / FPS, 1)
  })

  it('gives no settling time when the series never settles in the window', () => {
    const { settles } = swingAfter(Array.from({ length: 60 }, () => 0.02), [5], FPS)
    expect(settles[0]).toBeNull()
  })

  it('does not measure swing or settling through a missing pose', () => {
    const { peaks, settles } = swingAfter([0, 0.03, undefined, 0.02, 0], [0], FPS)
    expect(peaks).toEqual([0.03])
    expect(settles).toEqual([null])
  })
})

describe('regions of a garment (rest space, y up)', () => {
  it('splits a shirt into held top, hem, sleeve ends and the rest', () => {
    const rest = new Float32Array([
      0, 1.45, 0,      // collar: held
      0, 0.70, 0.1,    // hem
      0.70, 1.30, 0,   // sleeve end, right
      -0.70, 1.30, 0,  // sleeve end, left
      0, 1.10, 0.1,    // chest: none
    ])
    expect(Array.from(regionsOf('shirt', rest))).toEqual([REGION.held, REGION.hem, REGION.sleeves, REGION.sleeves, REGION.none])
  })

  it('splits shorts into the waistband and the leg ends', () => {
    const rest = new Float32Array([0, 0.95, 0, 0.1, 0.55, 0, 0.1, 0.75, 0])
    expect(Array.from(regionsOf('shorts', rest))).toEqual([REGION.held, REGION.shortsLegs, REGION.none])
  })
})

describe('helpers', () => {
  it('percentile interpolates linearly', () => {
    expect(percentile([1, 2, 3, 4, 5], 0.5)).toBe(3)
    expect(percentile([0, 10], 0.95)).toBeCloseTo(9.5)
    expect(percentile([], 0.5)).toBe(0)
  })

  it('stretch is the edge ratio over the bound kit\'s', () => {
    const rest = new Float32Array([0, 0, 0, 1, 0, 0]), bound = new Float32Array([0, 0, 0, 1.1, 0, 0]), shown = new Float32Array([0, 0, 0, 1.2, 0, 0])
    expect(stretchDelta(rest, bound, shown, Int32Array.from([0, 1]))[0]).toBeCloseTo(0.1)
  })
})
