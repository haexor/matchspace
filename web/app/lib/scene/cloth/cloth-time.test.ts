import { describe, expect, it } from 'vitest'
import { JUMP, MAX_STEPS, RATE, advance, clothClock } from './cloth-time'

const dt = 1 / RATE

describe('cloth time (research R6)', () => {
  it('starts with a reset', () => {
    expect(advance(clothClock(), 3, true)).toEqual({ steps: 0, reset: true })
  })

  it('steps at the fixed rate while playing, carrying the remainder', () => {
    const clock = clothClock()
    advance(clock, 0, true)
    expect(advance(clock, 1 / 60, true)).toEqual({ steps: 0, reset: false })
    expect(advance(clock, 2 / 60, true)).toEqual({ steps: 1, reset: false })
    expect(advance(clock, 2 / 60 + 3 * dt, true)).toEqual({ steps: 3, reset: false })
  })

  it('does not step while paused or when the time stands still', () => {
    const clock = clothClock()
    advance(clock, 1, true)
    expect(advance(clock, 1, true)).toEqual({ steps: 0, reset: false })
    expect(advance(clock, 1 + dt, false)).toEqual({ steps: 1, reset: false })
    expect(advance(clock, 1 + dt, false)).toEqual({ steps: 0, reset: false })
  })

  it('steps one frame forward while paused', () => {
    const clock = clothClock()
    advance(clock, 2, false)
    expect(advance(clock, 2 + 0.04, false).steps).toBe(1)
  })

  it('resets on a jump forward, any step backwards and after a long gap', () => {
    const clock = clothClock()
    advance(clock, 1, true)
    expect(advance(clock, 1 + JUMP + 0.01, true)).toEqual({ steps: 0, reset: true })
    expect(advance(clock, 1, true)).toEqual({ steps: 0, reset: true })
    expect(advance(clock, 0.99, true)).toEqual({ steps: 0, reset: true })
  })

  it('never steps more than MAX_STEPS in a frame short of a jump, and carries the remainder', () => {
    const clock = clothClock()
    advance(clock, 0, true)
    const first = advance(clock, JUMP, true).steps
    expect(first).toBeLessThanOrEqual(MAX_STEPS)
    expect(first).toBe(Math.min(MAX_STEPS, Math.floor(JUMP * RATE + 1e-9)))
    expect(advance(clock, JUMP + dt, true).steps).toBe(1)
  })

  it('can be reset from outside (switching on, a scene change)', () => {
    const clock = clothClock()
    advance(clock, 1, true)
    clock.pendingReset = true
    expect(advance(clock, 1 + dt, true)).toEqual({ steps: 0, reset: true })
  })
})
