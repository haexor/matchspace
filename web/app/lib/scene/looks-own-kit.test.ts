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

describe('a scene without video textures (broadcast)', () => {
  const face = { file: 'faces/own-5.png', version: 'a1', rect: [0.1, 0.2, 0.3, 0.4], skin: [140, 108, 73] }
  const looks = createLooks({ ...meta, looks: { players: { 'own-5': 0 }, face: { 'own-5': face } } } as never, '/')

  it('still gives the figure its face and skin', () => {
    const own = { kind: 'player', id: 'own-5', team: 'own' }
    expect(looks.lookOf(own)).toBeNull()
    expect(looks.faceLookOf(own)?.face.url).toContain('faces/own-5.png')
    expect(looks.faceLookOf(own)?.skin).not.toBeNull()
  })

  it('gives nothing to a figure without a face', () => {
    expect(looks.faceLookOf({ kind: 'player', id: 'own-9', team: 'own' })).toBeNull()
  })
})
