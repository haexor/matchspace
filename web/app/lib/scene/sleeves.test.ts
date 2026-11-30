import { describe, expect, it } from 'vitest'
import { hiddenGarments, sleevesOf } from './sleeves'

const MESHES = ['Body', 'Garment_shirt', 'Garment_shirtLong', 'Garment_baseLayer', 'Garment_shorts']

describe('sleevesOf', () => {
  it('reads the sleeve length the kit sheet records', () => {
    expect(sleevesOf({ sleeves: 'long' })).toBe('long')
    expect(sleevesOf({ sleeves: 'short' })).toBe('short')
  })

  it('is short without a sheet, without the flag or with an unknown value', () => {
    expect(sleevesOf(null)).toBe('short')
    expect(sleevesOf(undefined)).toBe('short')
    expect(sleevesOf({})).toBe('short')
    expect(sleevesOf({ sleeves: 'Long' })).toBe('short')
  })
})

describe('hiddenGarments', () => {
  it('shows the long shirt without the base layer under it for long sleeves', () => {
    expect(hiddenGarments('long', MESHES)).toEqual(new Set(['Garment_shirt', 'Garment_baseLayer']))
  })

  it('shows the short shirt and keeps the base layer for short sleeves', () => {
    expect(hiddenGarments('short', MESHES)).toEqual(new Set(['Garment_shirtLong']))
  })

  it('keeps the short shirt of a model built without the long one', () => {
    const old = MESHES.filter((m) => m !== 'Garment_shirtLong')
    expect(hiddenGarments('long', old)).toEqual(new Set())
    expect(hiddenGarments('short', old)).toEqual(new Set())
  })
})
