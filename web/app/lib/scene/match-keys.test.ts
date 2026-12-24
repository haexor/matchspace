import { describe, expect, it } from 'vitest'
import { keyAction } from './match-keys'
import type { KeyTarget } from './match-keys'

const press = (code: string, key = code) => ({ code, key })
const target = (tagName: string, role: string | null = null): KeyTarget => ({ tagName, isContentEditable: false, role })

describe('keyAction', () => {
  it('maps the shortcuts of the viewer', () => {
    expect(keyAction(press('Space', ' '), null)).toEqual({ type: 'toggle' })
    expect(keyAction(press('ArrowLeft'), target('BODY'))).toEqual({ type: 'seek', seconds: -5 })
    expect(keyAction(press('ArrowRight'), target('BODY'))).toEqual({ type: 'seek', seconds: 5 })
    expect(keyAction(press('Comma', ','), null)).toEqual({ type: 'step', frames: -1 })
    expect(keyAction(press('Period', '.'), null)).toEqual({ type: 'step', frames: 1 })
    expect(keyAction(press('KeyA', 'a'), null)).toBeNull()
  })

  it('leaves every key to text fields and to selects', () => {
    expect(keyAction(press('Space', ' '), target('INPUT'))).toBeNull()
    expect(keyAction(press('ArrowLeft'), target('select'))).toBeNull()
    expect(keyAction(press('Space', ' '), target('BUTTON', 'combobox'))).toBeNull()
    expect(keyAction(press('ArrowRight'), target('DIV', 'listbox'))).toBeNull()
    expect(keyAction(press('Space', ' '), { tagName: 'DIV', isContentEditable: true, role: null })).toBeNull()
  })

  it('leaves the arrow keys to a focused slider but plays on Space', () => {
    expect(keyAction(press('ArrowLeft'), target('SPAN', 'slider'))).toBeNull()
    expect(keyAction(press('ArrowRight'), target('SPAN', 'slider'))).toBeNull()
    expect(keyAction(press('Space', ' '), target('SPAN', 'slider'))).toEqual({ type: 'toggle' })
    expect(keyAction(press('Period', '.'), target('SPAN', 'slider'))).toEqual({ type: 'step', frames: 1 })
  })

  it('leaves Space to a focused switch, the other shortcuts still work', () => {
    expect(keyAction(press('Space', ' '), target('BUTTON', 'switch'))).toBeNull()
    expect(keyAction(press('ArrowRight'), target('BUTTON', 'switch'))).toEqual({ type: 'seek', seconds: 5 })
  })

  it('ignores combinations with a modifier (browser shortcuts)', () => {
    expect(keyAction({ ...press('ArrowLeft'), altKey: true }, null)).toBeNull()
    expect(keyAction({ ...press('Space', ' '), ctrlKey: true }, null)).toBeNull()
  })
})
