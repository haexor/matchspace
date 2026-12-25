import { describe, expect, it } from 'vitest'
import { keepsKey } from './keys'

/** A focused element, known by the selector parts it answers to. */
const focused = (...matches: string[]) => ({
  closest: (selector: string) => (selector.split(', ').some((part) => matches.includes(part)) ? {} : null),
}) as unknown as Element

describe('keepsKey', () => {
  it('leaves Enter to a focused button or link, so that it never answers for another button', () => {
    expect(keepsKey(focused('button'), 'Enter')).toBe(true)
    expect(keepsKey(focused('a[href]'), 'Enter')).toBe(true)
  })

  it('takes Enter on the page, and in the number field', () => {
    expect(keepsKey(null, 'Enter')).toBe(false)
    expect(keepsKey(focused(), 'Enter')).toBe(false)
    expect(keepsKey(focused('input'), 'Enter')).toBe(false)
  })

  it('takes the other shortcuts on a button, but not in fields and selects', () => {
    expect(keepsKey(focused('button'), 'v')).toBe(false)
    expect(keepsKey(focused('input'), 'v')).toBe(true)
    expect(keepsKey(focused('[role=combobox]'), 'ArrowLeft')).toBe(true)
  })

  it('leaves only Space and Enter to a switch: after a click on one the shortcuts still work', () => {
    const onSwitch = focused('[role=switch]', 'button')
    expect(keepsKey(onSwitch, ' ')).toBe(true)
    expect(keepsKey(onSwitch, 'Enter')).toBe(true)
    expect(keepsKey(onSwitch, 'v')).toBe(false)
    expect(keepsKey(onSwitch, 'ArrowRight')).toBe(false)
  })
})
