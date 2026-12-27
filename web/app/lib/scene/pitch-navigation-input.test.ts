import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { CameraMode } from '~/lib/query'
import { createPitchNavigation } from './pitch-navigation'

/** The navigation on a stand-in canvas of 800 x 600 pixels, with the events of a browser. */
function setup(start: CameraMode) {
  const canvas = Object.assign(new EventTarget(), {
    clientHeight: 600,
    getBoundingClientRect: () => ({ left: 0, top: 0, width: 800, height: 600 }),
    setPointerCapture: () => {},
  })
  const camera = new THREE.PerspectiveCamera(55, 800 / 600, 0.1, 1000)
  camera.position.set(0, 20, 30)
  const controls = new OrbitControls(camera)
  controls.update()
  const state = { mode: start }
  const navigation = createPitchNavigation(camera, controls, canvas as unknown as HTMLElement, {
    bounds: { x: 50, z: 40 }, mode: () => state.mode, release: () => { state.mode = 'free' },
  })
  const pointer = (type: string, x: number, y: number, init: { button?: number, buttons?: number, pointerType?: string, pointerId?: number } = {}) => {
    const event = Object.assign(new Event(type), { pointerId: 1, pointerType: 'mouse', button: 0, buttons: 0, clientX: x, clientY: y, ...init })
    ;(type === 'pointerdown' ? canvas : window).dispatchEvent(event)
  }
  const key = (type: string, code: string) => window.dispatchEvent(Object.assign(new Event(type), { code }))
  return { camera, controls, state, navigation, pointer, key, azimuth: () => controls.getAzimuthalAngle() }
}

beforeEach(() => { vi.stubGlobal('window', new EventTarget()) })
afterEach(() => { vi.unstubAllGlobals() })

describe('mouse', () => {
  it('turns with the left button and keeps following', () => {
    const s = setup('follow')
    s.pointer('pointerdown', 400, 300)
    s.pointer('pointermove', 500, 300)
    s.navigation.update(0.016)
    expect(Math.abs(s.azimuth())).toBeGreaterThan(0.5)
    expect(s.controls.target.length()).toBeCloseTo(0)
    expect(s.state.mode).toBe('follow')
  })

  it('moves with the right button and stops following', () => {
    const s = setup('follow')
    s.pointer('pointerdown', 400, 300, { button: 2 })
    s.pointer('pointermove', 300, 300, { button: 2 })
    s.navigation.update(0.016)
    expect(s.controls.target.x).toBeGreaterThan(1)
    expect(s.azimuth()).toBeCloseTo(0)
    expect(s.state.mode).toBe('free')
  })

  it('does not jump when W leaves the first person during a drag', () => {
    const s = setup('fp')
    s.pointer('pointerdown', 400, 300)
    s.pointer('pointermove', 600, 300)
    s.navigation.update(0.016)
    s.key('keydown', 'KeyW')
    s.navigation.update(0.016)
    s.navigation.update(0.016)
    expect(s.state.mode).toBe('free')
    expect(s.azimuth()).toBeCloseTo(0)
  })
})

describe('keys and mouse together', () => {
  it('turns with a mouse without a button while walking', () => {
    const s = setup('free')
    s.pointer('pointermove', 400, 300)
    s.key('keydown', 'KeyW')
    s.pointer('pointermove', 500, 300)
    s.navigation.update(0.016)
    s.controls.update()
    expect(s.azimuth()).toBeLessThan(-0.5)
    expect(s.controls.target.length()).toBeGreaterThan(0.05)
  })

  it('leaves the view alone when nobody walks, also with Shift', () => {
    const s = setup('free')
    s.pointer('pointermove', 400, 300)
    s.key('keydown', 'ShiftLeft')
    s.pointer('pointermove', 500, 300)
    s.key('keydown', 'KeyW')
    s.navigation.update(0.016)
    s.controls.update()
    expect(s.azimuth()).toBeCloseTo(0)
  })

  it('does not turn while a button is held elsewhere on the page, nor jump afterwards', () => {
    const s = setup('free')
    s.pointer('pointermove', 400, 300)
    s.key('keydown', 'KeyW')
    s.pointer('pointermove', 600, 300, { buttons: 1 })
    s.pointer('pointermove', 600, 300)
    s.navigation.update(0.016)
    s.controls.update()
    expect(s.azimuth()).toBeCloseTo(0)
  })

  for (const gone of ['pointerout', 'blur']) {
    it(`does not jump when the mouse comes back elsewhere after ${gone}`, () => {
      const s = setup('free')
      s.pointer('pointermove', 100, 300)
      window.dispatchEvent(new Event(gone))
      s.key('keydown', 'KeyW')
      s.pointer('pointermove', 400, 300)
      s.navigation.update(0.016)
      s.controls.update()
      expect(s.azimuth()).toBeCloseTo(0)
    })
  }

  it('turns only once with a drag while walking', () => {
    const turn = (walking: boolean) => {
      const s = setup('free')
      if (walking) s.key('keydown', 'KeyW')
      s.pointer('pointermove', 400, 300)
      s.pointer('pointerdown', 400, 300, { buttons: 1 })
      s.pointer('pointermove', 500, 300, { buttons: 1 })
      s.navigation.update(0.016)
      s.controls.update()
      return s.azimuth()
    }
    expect(turn(true)).toBeCloseTo(turn(false))
  })
})

describe('touch', () => {
  const finger = (pointerId: number) => ({ pointerId, pointerType: 'touch' })

  it('leaves the broadcast camera with a pinch, not with a tap of two fingers', () => {
    const s = setup('broadcast')
    s.pointer('pointerdown', 300, 300, finger(1))
    s.pointer('pointerdown', 500, 300, finger(2))
    s.navigation.update(0.016)
    expect(s.state.mode).toBe('broadcast')
    s.pointer('pointermove', 560, 300, finger(2))
    s.navigation.update(0.016)
    expect(s.state.mode).toBe('free')
  })

  it('does not jump when a third finger takes over', () => {
    const s = setup('free')
    for (const [id, x] of [[1, 200], [2, 400], [3, 600]] as const) s.pointer('pointerdown', x, 300, finger(id))
    s.pointer('pointermove', 600, 500, finger(3))
    s.navigation.update(0.016)
    s.pointer('pointerup', 200, 300, finger(1))
    s.pointer('pointerup', 400, 300, finger(2))
    s.navigation.update(0.016)
    expect(s.controls.target.length()).toBeCloseTo(0)
    expect(s.camera.position.y).toBeCloseTo(20)
  })

  it('stays where it is when the browser cancels a touch at 0, 0', () => {
    const s = setup('free')
    const touch = { pointerType: 'touch' }
    s.pointer('pointerdown', 400, 300, touch)
    s.pointer('pointermove', 420, 300, touch)
    s.navigation.update(0.016)
    const before = s.controls.target.clone()
    s.pointer('pointercancel', 0, 0, touch)
    s.navigation.update(0.016)
    expect(s.controls.target.distanceTo(before)).toBeCloseTo(0)
  })
})
