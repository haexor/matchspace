import { describe, expect, it } from 'vitest'
import { createLooks } from './looks'

const meta = { teams: { opponent: { color: '#1fa040', kit: { shirt: '#1fa040', shorts: '#ffffff', socks: '#1fa040' } } }, looks: null }

describe('a kit of the player\'s own (tools/keeper_role.py)', () => {
  it('dresses the player in the measured colours instead of the team\'s', () => {
    const looks = createLooks(meta, '/')
    const own = { kind: 'player', id: 'opponent-1002', team: 'opponent', kit: { shirt: '#041419', shorts: '#010708', socks: '#122515' } }
    const kit = looks.kitOf(own)
    expect(kit.shirt.getHexString()).toBe('041419')
    expect(kit.shorts.getHexString()).toBe('010708')
    expect(kit.socks.getHexString()).toBe('122515')
    expect(looks.outfitOf(own).flat.shirt.getHexString()).toBe('041419')
  })

  it('keeps the team colours for everybody else', () => {
    const kit = createLooks(meta, '/').kitOf({ kind: 'player', id: 'opponent-7', team: 'opponent' })
    expect(kit.shirt.getHexString()).toBe('1fa040')
    expect(kit.shorts.getHexString()).toBe('ffffff')
  })
})
