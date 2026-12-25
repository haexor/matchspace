import { describe, expect, it } from 'vitest'
import { ignoresKeys, readControls } from './keys'

// the camera looks along +x: forward is +x and right is +z (forward x up, as in three.js)
const forward = { x: 1, z: 0 }
const right = { x: 0, z: 1 }
const keys = (...codes: string[]) => new Set(codes)

describe('readControls', () => {
  it('gives no direction without keys', () => {
    expect(readControls(keys(), forward, right)).toEqual({ dx: 0, dz: 0, sprint: false, jump: false, shoot: false })
  })

  it('runs away from the viewer with W and the arrow up key, towards him with S', () => {
    expect(readControls(keys('KeyW'), forward, right)).toMatchObject({ dx: 1, dz: 0 })
    expect(readControls(keys('ArrowUp'), forward, right)).toMatchObject({ dx: 1, dz: 0 })
    expect(readControls(keys('KeyS'), forward, right)).toMatchObject({ dx: -1, dz: 0 })
  })

  it('runs sideways with A and D and diagonally with two keys', () => {
    expect(readControls(keys('KeyD'), forward, right)).toMatchObject({ dx: 0, dz: 1 })
    expect(readControls(keys('ArrowLeft'), forward, right)).toMatchObject({ dx: 0, dz: -1 })
    expect(readControls(keys('KeyW', 'KeyA'), forward, right)).toMatchObject({ dx: 1, dz: -1 })
  })

  it('cancels opposite keys and does not count W and the arrow twice', () => {
    expect(readControls(keys('KeyW', 'KeyS'), forward, right)).toMatchObject({ dx: 0, dz: 0 })
    expect(readControls(keys('KeyW', 'ArrowUp'), forward, right)).toMatchObject({ dx: 1 })
  })

  it('turns the directions with the camera', () => {
    const c = readControls(keys('KeyW', 'KeyD'), { x: 0, z: 1 }, { x: -1, z: 0 })
    expect([c.dx, c.dz]).toEqual([-1, 1])
  })

  it('reads sprint from either shift key, jump from space and shoot from E', () => {
    expect(readControls(keys('ShiftLeft'), forward, right).sprint).toBe(true)
    expect(readControls(keys('ShiftRight'), forward, right).sprint).toBe(true)
    expect(readControls(keys('Space', 'KeyE'), forward, right)).toMatchObject({ jump: true, shoot: true })
  })
})

describe('ignoresKeys', () => {
  const inside = (matches: boolean) => ({ closest: () => (matches ? {} : null) }) as unknown as EventTarget

  it('ignores key presses that start in controls with keys of their own', () => {
    expect(ignoresKeys(inside(true), 'KeyW')).toBe(true)
  })

  it('leaves only Space to a switch: after a click on one the figure still runs', () => {
    const element = { closest: (selector: string) => (selector.split(', ').includes('[role=switch]') ? {} : null) } as unknown as EventTarget
    expect(ignoresKeys(element, 'Space')).toBe(true)
    expect(ignoresKeys(element, 'KeyW')).toBe(false)
    expect(ignoresKeys(element, 'ShiftLeft')).toBe(false)
  })

  it('handles the page, the canvas and nothing', () => {
    expect(ignoresKeys(inside(false), 'Space')).toBe(false)
    expect(ignoresKeys(null, 'Space')).toBe(false)
    expect(ignoresKeys({} as EventTarget, 'Space')).toBe(false) // window has no closest
  })
})
