import { describe, expect, it } from 'vitest'
import { ATTRIBUTES, DEFAULT_RATINGS, physicsOf, ratingsOf } from './profile'
import type { Ratings } from './profile'

describe('ratingsOf', () => {
  it('gives every attribute the default 70 without a stored profile', () => {
    for (const entity of [null, undefined, {}, { profile: null }, { profile: {} }, { profile: { ratings: null } }]) {
      const ratings = ratingsOf(entity)
      expect(Object.keys(ratings)).toEqual([...ATTRIBUTES])
      expect(Object.values(ratings).every((v) => v === 70)).toBe(true)
    }
  })

  it('overrides the defaults key by key and keeps the stored value unchanged', () => {
    const ratings = ratingsOf({ profile: { ratings: { pace: 95, stamina: 0, passing: 120 } } })
    expect(ratings.pace).toBe(95)
    expect(ratings.stamina).toBe(0)
    expect(ratings.passing).toBe(120)
    expect(ratings.agility).toBe(70)
  })

  it('ignores stored values that are no numbers and unknown keys', () => {
    const ratings = ratingsOf({ profile: { ratings: { pace: '99', jumping: Number.NaN, shooting: null, speed: 99 } } })
    expect(ratings).toEqual(DEFAULT_RATINGS)
  })

  it('does not change the shared defaults', () => {
    ratingsOf({ profile: { ratings: { pace: 1 } } }).pace = 5
    expect(DEFAULT_RATINGS.pace).toBe(70)
  })
})

describe('physicsOf', () => {
  const at = (key: keyof Ratings, value: number) => physicsOf({ ...DEFAULT_RATINGS, [key]: value })

  it('gives the documented values for the default profile', () => {
    const ph = physicsOf(DEFAULT_RATINGS)
    expect(ph.sprintSpeed * 3.6).toBeCloseTo(27.25, 1) // 7.57 m/s, about 27 km/h
    expect(ph.jogSpeed).toBeCloseTo(0.62 * ph.sprintSpeed)
    expect(ph.jumpSpeed).toBeCloseTo(Math.sqrt(2 * 9.81 * ph.jumpHeight))
  })

  it('reaches the ends of the ranges at 0 and 99', () => {
    expect(at('pace', 0).sprintSpeed).toBeCloseTo(4.6)
    expect(at('pace', 99).sprintSpeed).toBeCloseTo(8.8)
    expect(at('jumping', 99).jumpHeight).toBeCloseTo(0.9)
    expect(at('stamina', 0).sprintSeconds).toBeCloseTo(5)
    expect(at('stamina', 99).recoverSeconds).toBeCloseTo(6)
  })

  it('never gets slower, weaker or less agile with a higher rating (monotonic)', () => {
    const rising: Array<[keyof Ratings, (ph: ReturnType<typeof physicsOf>) => number]> = [
      ['pace', (ph) => ph.sprintSpeed], ['pace', (ph) => ph.jogSpeed], ['acceleration', (ph) => ph.acceleration],
      ['agility', (ph) => ph.braking], ['agility', (ph) => ph.turnRate], ['jumping', (ph) => ph.jumpHeight],
      ['jumping', (ph) => ph.jumpSpeed], ['stamina', (ph) => ph.sprintSeconds], ['shooting', (ph) => ph.shotSpeed],
      ['dribbling', (ph) => ph.touch],
    ]
    for (const [key, read] of rising) {
      let previous = -Infinity
      for (let value = 0; value <= 99; value++) {
        const now = read(at(key, value))
        expect(now, `${key} ${value}`).toBeGreaterThanOrEqual(previous)
        previous = now
      }
    }
    for (let value = 1; value <= 99; value++) {
      expect(at('stamina', value).recoverSeconds).toBeLessThanOrEqual(at('stamina', value - 1).recoverSeconds) // recovery takes less time
    }
  })

  it('clamps values outside 0 to 99 and treats a missing attribute as 70', () => {
    expect(at('pace', 500).sprintSpeed).toBeCloseTo(8.8)
    expect(at('pace', -20).sprintSpeed).toBeCloseTo(4.6)
    expect(physicsOf({})).toEqual(physicsOf(DEFAULT_RATINGS))
  })
})
