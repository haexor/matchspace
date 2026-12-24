// What the buttons and keys of the question decide, as pure functions of the spot.
import type { Answer, Decision, Spot } from './api'
import { isNumberSpot } from './geometry'

const MIN_NUMBER = 1
const MAX_NUMBER = 99

/** The letter the number question is about (the first box after the mark). */
export const numberLetter = (s: Spot): string => s.after[0]?.letter ?? ''

/** Preselected assignment of the question: the earlier answer, else the proposal of the analysis, else another person. */
export function initialMapping(s: Spot, previous: Answer | undefined): Record<string, string> {
  return Object.fromEntries(s.after.map((p) => [p.letter, previous?.mapping[p.letter] ?? s.proposal[p.letter] ?? 'other']))
}

/** Boxes that were there before the mark but not after: nothing to decide for them. */
export const lostLetters = (s: Spot): string[] => s.before.filter((b) => !s.after.some((p) => p.letter === b.letter)).map((b) => b.letter)

export const unclear = (): Decision => ({ choice: 'unclear', mapping: {}, numbers: {} })

export const confirmNumber = (s: Spot): Decision | null =>
  s.number === null ? null : { choice: 'proposed', mapping: {}, numbers: { [numberLetter(s)]: s.number } }

/** A typed number between 1 and 99 is saved; anything else (empty, out of range) counts as not readable. */
export function saveNumber(s: Spot, value: number | null | undefined): Decision {
  if (typeof value === 'number' && Number.isInteger(value) && value >= MIN_NUMBER && value <= MAX_NUMBER) {
    return { choice: 'proposed', mapping: {}, numbers: { [numberLetter(s)]: value } }
  }
  return unclear()
}

/** Enter on a number question: the typed number is saved; an empty field (the number field gives null, undefined or NaN) confirms the proposal. */
export const enterNumber = (s: Spot, typed: number | null | undefined): Decision | null =>
  typed === null || typed === undefined || Number.isNaN(typed) ? confirmNumber(s) : saveNumber(s, typed)

export const canSwap = (s: Spot): boolean => s.before.length === 2 && !isNumberSpot(s)
export const swapped = (): Decision => ({ choice: 'swapped', mapping: {}, numbers: {} })

export const canMarkOther = (s: Spot): boolean => s.after.length === 1 && !isNumberSpot(s)
export const otherPerson = (s: Spot): Decision => ({ choice: 'mapped', mapping: { [numberLetter(s)]: 'other' }, numbers: {} })

export const proposed = (): Decision => ({ choice: 'proposed', mapping: {}, numbers: {} })
export const mapped = (mapping: Record<string, string>): Decision => ({ choice: 'mapped', mapping: { ...mapping }, numbers: {} })
