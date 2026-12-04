import { describe, expect, it } from 'vitest'
import { loadStoredCloth, resolveCloth, saveStoredCloth } from './cloth-setting'

describe('the cloth switch', () => {
  it('takes the address over the stored choice over on', () => {
    expect(resolveCloth({ offered: true, address: null, stored: null })).toBe(true)
    expect(resolveCloth({ offered: true, address: null, stored: false })).toBe(false)
    expect(resolveCloth({ offered: true, address: true, stored: false })).toBe(true)
    expect(resolveCloth({ offered: true, address: false, stored: true })).toBe(false)
  })

  it('is off where the level does not offer the cloth', () => {
    expect(resolveCloth({ offered: false, address: true, stored: true })).toBe(false)
  })

  it('keeps the choice in the storage and reads it back', () => {
    const items = new Map<string, string>()
    const storage = { getItem: (k: string) => items.get(k) ?? null, setItem: (k: string, v: string) => { items.set(k, v) } }
    expect(loadStoredCloth(storage)).toBeNull()
    saveStoredCloth(storage, false)
    expect(loadStoredCloth(storage)).toBe(false)
    expect(loadStoredCloth(null)).toBeNull()
    expect(() => saveStoredCloth(null, true)).toThrow()
  })
})
