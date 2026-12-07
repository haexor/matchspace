import { describe, expect, it } from 'vitest'
import { THEME_HEAD_SCRIPT, THEME_KEY, storedDark } from './theme'

describe('theme', () => {
  it('is dark unless light was chosen', () => {
    expect(storedDark(null)).toBe(true)
    expect(storedDark('dark')).toBe(true)
    expect(storedDark('light')).toBe(false)
    expect(storedDark('something else')).toBe(true)
  })

  it('applies the stored choice before the app, dark when storage fails', () => {
    const run = (stored: string | null | Error) => {
      const classes = new Set<string>()
      const document = { documentElement: { classList: {
        toggle: (c: string, on: boolean) => (on ? classes.add(c) : classes.delete(c)),
        add: (c: string) => classes.add(c),
      } } }
      const localStorage = { getItem: (key: string) => {
        if (stored instanceof Error) throw stored
        return key === THEME_KEY ? stored : null
      } }
      new Function('document', 'localStorage', THEME_HEAD_SCRIPT)(document, localStorage)
      return classes.has('dark')
    }
    expect(run(null)).toBe(true)
    expect(run('light')).toBe(false)
    expect(run('dark')).toBe(true)
    expect(run(new Error('storage blocked'))).toBe(true)
  })
})
