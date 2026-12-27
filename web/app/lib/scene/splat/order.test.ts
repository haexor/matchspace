import { describe, expect, it } from 'vitest'
import { BONES, BONE_VALUES } from './files'
import { backToFront, chooseLevel, presentLevel } from './order'

describe('chooseLevel', () => {
  it('draws large figures with more splats', () => {
    expect([900, 300, 100, 20].map((pixels) => chooseLevel(pixels, null, 4))).toEqual([0, 1, 2, 3])
    expect(chooseLevel(20, null, 2)).toBe(1)
  })
  it('keeps the level close to a boundary', () => {
    expect(chooseLevel(590, 0, 4)).toBe(0)
    expect(chooseLevel(610, 1, 4)).toBe(1)
    expect(chooseLevel(500, 0, 4)).toBe(1)
  })
})

describe('backToFront', () => {
  const still = new Float32Array(BONES * BONE_VALUES)
  for (let j = 0; j < BONES; j++) still.set([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0], j * BONE_VALUES)
  const position = new Float32Array([0, 1, 0.2, 0, 1, -0.3, 0, 1, 0.5, 0, 1, 0])

  it('puts the furthest splat first', () => {
    const order = new Uint32Array(4)
    backToFront(position, new Uint8Array(4), 4, still, [0, 0, -1], [0, 1, 0], order)
    expect([...order]).toEqual([1, 3, 0, 2])
    backToFront(position, new Uint8Array(4), 4, still, [0, 0, 1], [0, 1, 0], order)
    expect([...order]).toEqual([2, 0, 3, 1])
  })
  it('follows the bones', () => {
    const moved = still.slice()
    moved[BONE_VALUES + 11] = -1 // bone 1 is a metre further along -z
    const order = new Uint32Array(4)
    backToFront(position, Uint8Array.of(0, 0, 1, 0), 4, moved, [0, 0, -1], [0, 1, 0], order)
    expect(order[0]).toBe(2)
  })
})

describe('presentLevel', () => {
  it('draws the wanted level, else the finest one that is there', () => {
    expect(presentLevel(3, [1, null, 1, 1])).toBe(3)
    expect(presentLevel(1, [1, null, 1, 1])).toBe(0)
    expect(presentLevel(0, [null, null, 1, 1])).toBe(2)
  })
})
