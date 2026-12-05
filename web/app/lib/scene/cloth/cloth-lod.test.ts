import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { BLEND_SECONDS, MARGIN, blendLevel, chooseSimulated, screenSizes } from './cloth-lod'

const sizes = (...values: number[]) => new Map(values.map((v, i) => [i, v]))

describe('the players chosen for cloth', () => {
  it('takes the largest on screen up to the limit', () => {
    expect([...chooseSimulated(sizes(1, 5, 3, 4, 2), new Set(), 3)].sort()).toEqual([1, 2, 3])
  })

  it('leaves out players outside the view', () => {
    expect([...chooseSimulated(sizes(0, 5, 0), new Set([0]), 3)]).toEqual([1])
  })

  it('keeps a chosen player until another is clearly larger', () => {
    const current = new Set([0, 1])
    // player 2 is a little larger than player 0, not by the margin: no change
    expect([...chooseSimulated(sizes(1, 3, 1.1), current, 2)].sort()).toEqual([0, 1])
    // larger by more than the margin: it takes the smallest one's place
    expect([...chooseSimulated(sizes(1, 3, MARGIN * 1.01), current, 2)].sort()).toEqual([1, 2])
  })

  it('does not flip a player at the edge back and forth', () => {
    let current = new Set<number>()
    const flips: number[] = []
    for (let frame = 0; frame < 40; frame++) {
      const wobble = 1 + 0.1 * Math.sin(frame) // two players about the same size, their order changing every frame
      const next = chooseSimulated(sizes(2, wobble, 1 / wobble), current, 2)
      if (current.size && [...next].some((k) => !current.has(k))) flips.push(frame)
      current = next
    }
    expect(flips).toEqual([])
  })

  it('drops the smallest when the limit falls', () => {
    expect([...chooseSimulated(sizes(1, 2, 3), new Set([0, 1, 2]), 2)].sort()).toEqual([1, 2])
  })
})

describe('the blend between bound and simulated cloth', () => {
  it('takes BLEND_SECONDS each way and stays within 0 and 1', () => {
    let level = 0
    for (let t = 0; t < BLEND_SECONDS - 1e-9; t += 0.1) level = blendLevel(level, true, 0.1)
    expect(level).toBeCloseTo(1, 6)
    expect(blendLevel(1, true, 0.1)).toBe(1)
    expect(blendLevel(0.5, false, BLEND_SECONDS / 2)).toBeCloseTo(0, 6)
    expect(blendLevel(0.1, false, 1)).toBe(0)
  })

  it('moves no more than a frame allows', () => {
    expect(blendLevel(0, true, 1 / 60)).toBeCloseTo(1 / 60 / BLEND_SECONDS, 6)
  })
})

describe('the size on screen', () => {
  it('is larger for nearer players and 0 behind the camera', () => {
    const camera = new THREE.PerspectiveCamera(50, 1.5, 0.1, 500)
    camera.position.set(0, 2, 10)
    camera.lookAt(0, 1, 0)
    camera.updateMatrixWorld()
    const hips = new Map([['near', new THREE.Vector3(0, 1, 5)], ['far', new THREE.Vector3(0, 1, -20)], ['behind', new THREE.Vector3(0, 1, 20)]])
    const s = screenSizes(camera, hips)
    expect(s.get('near')!).toBeGreaterThan(s.get('far')!)
    expect(s.get('far')!).toBeGreaterThan(0)
    expect(s.get('behind')).toBe(0)
  })
})
