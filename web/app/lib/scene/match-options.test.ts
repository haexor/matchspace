import { describe, expect, it } from 'vitest'
import { isCameraMode, isLookMode, offeredCameraModes, parseSpeed, playerChoices } from './match-options'
import { parseMeta } from './meta'
import { buildMeta } from './scene.fixture'

describe('match viewer choices', () => {
  it('accepts exactly the camera modes and look modes of the controls', () => {
    expect(['free', 'follow', 'fp'].every(isCameraMode)).toBe(true)
    expect(isCameraMode('top')).toBe(false)
    expect(isCameraMode('broadcast')).toBe(true)
    expect(['body', 'sticks', 'simple'].every(isLookMode)).toBe(true)
    expect(isLookMode('')).toBe(false)
  })

  it('offers the broadcast camera only where the scene has a camera path', () => {
    expect(offeredCameraModes(false)).toEqual(['free', 'follow', 'fp'])
    expect(offeredCameraModes(true)).toEqual(['free', 'follow', 'fp', 'broadcast'])
  })

  it('maps a control value to a speed and refuses others', () => {
    expect(parseSpeed('0.25')).toBe(0.25)
    expect(parseSpeed('8')).toBe(8)
    expect(parseSpeed('3')).toBeNull()
    expect(parseSpeed('')).toBeNull()
  })
})

describe('playerChoices', () => {
  it('lists the players with team and number or track name, keyed by entity index', () => {
    const meta = parseMeta(buildMeta())
    expect(playerChoices({ meta, entities: meta.entities })).toEqual([
      { value: '0', label: 'Home 1' },
      { value: '1', label: 'Away ? (S2)' },
    ])
  })
})
