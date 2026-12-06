import { describe, expect, it } from 'vitest'
import { HOLD_SECONDS, PlayerBudget, WORKER_STEP_MS, smoothed } from './cloth-budget'
import { RATE } from './cloth-time'

// 025 T036: the players the cloth simulates follow its measured cost, so the steps keep their rate.

describe('the player budget of the cloth', () => {
  it('leaves room in every step of the worker', () => {
    expect(WORKER_STEP_MS).toBeLessThan(1000 / RATE)
  })

  it('keeps the most players until a cost is measured', () => {
    const budget = new PlayerBudget(12)
    expect(budget.update(null, 25, 0)).toBe(12)
  })

  it('drops at once to the players that fit', () => {
    const budget = new PlayerBudget(12)
    expect(budget.update(3.4, 25, 0)).toBe(7) // the balanced power profile of 2026-12-06: 40 ms per step at 12 players
  })

  it('holds a change before the next, then rises one player at a time with room to spare', () => {
    const budget = new PlayerBudget(12)
    budget.update(3.4, 25, 0)
    expect(budget.update(1.5, 25, HOLD_SECONDS / 2)).toBe(7)         // held
    expect(budget.update(1.5, 25, HOLD_SECONDS)).toBe(8)
    expect(budget.update(1.5, 25, 2 * HOLD_SECONDS)).toBe(9)
    expect(budget.update(2.4, 25, 3 * HOLD_SECONDS)).toBe(9)          // ten would fit, but without room: stays
    for (let k = 4; k < 20; k++) budget.update(1, 25, k * HOLD_SECONDS)
    expect(budget.limit).toBe(12)                                      // never above the most
  })

  it('simulates one player however slow the machine', () => {
    expect(new PlayerBudget(12).update(60, 25, 0)).toBe(1)
  })

  it('leaves an unlimited driver unlimited', () => {
    expect(new PlayerBudget(Infinity).update(3, 25, 0)).toBe(Infinity)
  })

  it('smooths the measured cost', () => {
    expect(smoothed(null, 2)).toBe(2)
    const after = smoothed(2, 4)
    expect(after).toBeGreaterThan(2)
    expect(after).toBeLessThan(3)
  })
})
