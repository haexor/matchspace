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

  it('takes the other shortcuts on a button, but not in fields, selects and switches', () => {
    expect(keepsKey(focused('button'), 'v')).toBe(false)
    expect(keepsKey(focused('input'), 'v')).toBe(true)
    // a switch is a button too: Space and Enter are its own
    expect(keepsKey(focused('[role=switch]', 'button'), ' ')).toBe(true)
    expect(keepsKey(focused('[role=combobox]'), 'ArrowLeft')).toBe(true)
  })
})
