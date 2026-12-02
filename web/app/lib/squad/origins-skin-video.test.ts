import { describe, expect, it } from 'vitest'
import { attributeValue } from './origins'
import type { PlayerEntity } from '~/lib/scene/meta'

// Owner decision 2026-12-02: the skin tone measured in the video (looks.skinVideo) is the one the figure shows.
const own15: PlayerEntity = { kind: 'player', id: 'own-15', team: 'own', number: 15 }

describe('attributeValue skin', () => {
  it('shows the video tone when there is one, else the image-AI tone', () => {
    const looks = { skin: { 'own-15': [182, 131, 112] }, skinVideo: { 'own-15': [90, 60, 40] } }
    expect(attributeValue(looks, own15, 'skin')).toEqual({ colour: '#5a3c28' })
    expect(attributeValue({ skin: looks.skin }, own15, 'skin')).toEqual({ colour: '#b68370' })
  })
})
