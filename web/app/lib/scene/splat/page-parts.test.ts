import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { ballAt, patternLimit } from './ball'
import { createFigure } from './figure'
import { FRAME_VALUES, readFigure } from './files'
import { parsePhotorealQuery } from './options'
import { posts, wallPlace } from './surroundings'

describe('ballAt', () => {
  const out = new THREE.Vector3()
  it('goes in a straight line between two frames and is missing where it is unknown', () => {
    expect(ballAt([[0, 0, 0], [1, 2, 4]], 0.5, out)?.toArray()).toEqual([0.5, 1, 2])
    expect(ballAt([[0, 0, 0], null], 0.5, out)?.toArray()).toEqual([0, 0, 0])
    expect(ballAt([null, [1, 1, 1]], 0.5, out)).toBeNull()
    expect(ballAt([[0, 0, 0], [1, 2, 4]], 7, out)?.toArray()).toEqual([1, 2, 4])
  })
})

it('covers more of the ball with the second colour below a lower limit', () => {
  expect(patternLimit(0.4)).toBeLessThan(patternLimit(0.2))
})

describe('surroundings', () => {
  it('stands a wall between its two points', () => {
    const { x, z, length, turn } = wallPlace([-4, 3], [-4, -3])
    expect([x, z, length]).toEqual([-4, 0, 6])
    const along = new THREE.Vector3(1, 0, 0).applyAxisAngle(new THREE.Vector3(0, 1, 0), turn) // the picture runs from the first to the second
    expect(along.z).toBeCloseTo(-1)
  })
  it('spreads the posts of the railing over the pitch', () => {
    expect(posts(10, -8, 4)).toEqual([-4, 0, 4])
    expect(posts(10, -5, 5)).toEqual([-5, 0, 5])
  })
})

describe('parsePhotorealQuery', () => {
  it('starts with the camera of the recording', () => {
    expect(parsePhotorealQuery({ match: 'a' })).toMatchObject({ match: 'a', mode: 'broadcast', t: 0, ui: true, surroundings: true })
  })
  it('takes the cameras and the switches of the address', () => {
    expect(parsePhotorealQuery({ mode: 'fp' }).mode).toBe('fp')
    expect(parsePhotorealQuery({ mode: 'follow', surroundings: '0' })).toMatchObject({ mode: 'follow', surroundings: false, labels: false, trail: true })
    expect(parsePhotorealQuery({ labels: '1', trail: '0' })).toMatchObject({ labels: true, trail: false })
  })
})

it('keeps room for the largest level, also when a coarser one has more splats', async () => {
  const description = { levels: [{ n: 1, offset: 0 }, { n: 3, offset: 36 }], frames: 1, hip: [[0, 0]] as Array<[number, number]> }
  const data = await readFigure('a', description, async (from, to) => new ArrayBuffer(to - from), async () => new Float32Array(FRAME_VALUES).buffer)
  expect(createFigure(data, new THREE.Vector2(1, 1), 1).spare).toHaveLength(3)
})
