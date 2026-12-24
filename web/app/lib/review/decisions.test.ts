import { describe, expect, it } from 'vitest'
import type { Answer, Participant, Spot } from './api'
import { canMarkOther, canSwap, confirmNumber, enterNumber, initialMapping, lostLetters, otherPerson, saveNumber } from './decisions'

const who = (letter: string): Participant => ({ player: letter, letter, boxes: new Map(), frames: [] })
const spot = (over: Partial<Spot>): Spot => ({
  id: 's', kinds: ['occlusion'], frame: 50, from: 35, to: 65, lens: 0, crop: [0, 0, 1, 1],
  before: [who('A'), who('B')], after: [who('A'), who('C')], proposal: { A: 'A', C: null }, number: null, ...over,
})

describe('initialMapping', () => {
  it('takes the proposal, with another person for a new one', () => {
    expect(initialMapping(spot({}), undefined)).toEqual({ A: 'A', C: 'other' })
  })
  it('prefers the earlier answer', () => {
    const previous: Answer = { spot: 's', choice: 'mapped', mapping: { C: 'B' }, numbers: {}, repeat: false, source: 'hand' }
    expect(initialMapping(spot({}), previous)).toEqual({ A: 'A', C: 'B' })
  })
})

describe('decisions', () => {
  it('finds the boxes without a successor', () => {
    expect(lostLetters(spot({}))).toEqual(['B'])
  })
  it('confirms only a number that was proposed', () => {
    expect(confirmNumber(spot({ number: null }))).toBeNull()
    expect(confirmNumber(spot({ number: 7, after: [who('C')] }))).toEqual({ choice: 'proposed', mapping: {}, numbers: { C: 7 } })
  })
  it('saves a number from 1 to 99 and calls everything else unclear', () => {
    const s = spot({ after: [who('C')] })
    expect(saveNumber(s, 10)).toEqual({ choice: 'proposed', mapping: {}, numbers: { C: 10 } })
    for (const bad of [null, undefined, 0, 100, 2.5, Number.NaN]) expect(saveNumber(s, bad).choice).toBe('unclear')
  })
  it('confirms the proposed number on Enter while the field is empty, and saves a typed one', () => {
    const s = spot({ number: 7, after: [who('C')] })
    for (const empty of [null, undefined, Number.NaN]) {
      expect(enterNumber(s, empty)?.numbers).toEqual({ C: 7 })
      expect(enterNumber({ ...s, number: null }, empty)).toBeNull()
    }
    expect(enterNumber(s, 10)?.numbers).toEqual({ C: 10 })
  })
  it('allows swapping only with two boxes before, and "other person" only with one box after', () => {
    expect(canSwap(spot({}))).toBe(true)
    expect(canSwap(spot({ before: [who('A')] }))).toBe(false)
    expect(canSwap(spot({ kinds: ['number'] }))).toBe(false)
    expect(canMarkOther(spot({}))).toBe(false)
    expect(canMarkOther(spot({ after: [who('C')] }))).toBe(true)
    expect(otherPerson(spot({ after: [who('C')] }))).toEqual({ choice: 'mapped', mapping: { C: 'other' }, numbers: {} })
  })
})
