import { describe, expect, it } from 'vitest'
import { attributeValue, percentages } from './origins'
import type { PlayerEntity } from '~/lib/scene/meta'

// 019 T069: values next to the origins on the squad page.
const own6: PlayerEntity = { kind: 'player', id: 'own-6', team: 'own', number: 6, build: { girth: 0.93, girthClass: 'slim' } }
const keeper: PlayerEntity = { kind: 'player', id: 'opponent-1002', team: 'own', label: 'S4', kit: { shirt: '#041419', shorts: '#010708', socks: '#122515' } }
const looks = {
  skin: { 'own-6': [190, 130, 100] },
  hair: { 'own-6': { style: 'short', colour: [40, 30, 20] } },
  kit: { teams: { own: { sleeves: 'short', number: { colour: '#F0F0F0' } } }, players: { 'own-6': { boots: '#b2441e', gloves: null } } },
  faceVideo: { 'own-6': { shape: 0.7812, hairline: null } },
  faceStandard: { 'own-6': { face: 'oval', use: true } },
}

describe('attributeValue', () => {
  it('shows colours, texts and nothing where the scene has no value', () => {
    expect(attributeValue(looks, own6, 'skin')).toEqual({ colour: '#be8264' })
    expect(attributeValue(looks, own6, 'girth')).toEqual({ text: 'slim (0.93)' })
    expect(attributeValue(looks, own6, 'numberPrint')).toEqual({ colour: '#f0f0f0' })
    expect(attributeValue(looks, own6, 'boots')).toEqual({ colour: '#b2441e' })
    expect(attributeValue(looks, own6, 'gloves')).toBeNull()
    expect(attributeValue(looks, own6, 'faceShape')).toEqual({ text: '0.78' })
    expect(attributeValue(looks, own6, 'hairline')).toBeNull()
    expect(attributeValue(looks, own6, 'faceDetail')).toEqual({ text: 'oval' })
    expect(attributeValue(looks, own6, 'height')).toBeNull()
  })

  it('a kit of their own instead of the team print and sleeves', () => {
    expect(attributeValue(looks, keeper, 'shirt')).toEqual({ colour: '#041419' })
    expect(attributeValue(looks, keeper, 'numberPrint')).toBeNull()
    expect(attributeValue(looks, keeper, 'sleeves')).toBeNull()
    expect(attributeValue(looks, keeper, 'number')).toBeNull()
  })
})

describe('percentages', () => {
  it('add up to 100', () => {
    expect(percentages([1 / 3, 1 / 3, 1 / 3])).toEqual([34, 33, 33])
    expect(percentages([0.555, 0.333, 0.112])).toEqual([56, 33, 11])
    expect(percentages([1, 0, 0])).toEqual([100, 0, 0])
  })
})
