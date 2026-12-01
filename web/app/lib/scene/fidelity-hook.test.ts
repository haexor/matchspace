import { describe, expect, it, vi } from 'vitest'
import * as THREE from 'three'
import { applyView, createFidelityHook, flipRows, seededRandom, seedMathRandom, trackLoading } from './fidelity-hook'
import type { FidelityScene, FidelityView } from './fidelity-hook'

const VIEW: FidelityView = {
  position: [1, 5.5, 37],
  quaternion: [0, 0, 0, 1],
  frustum: { left: -0.3, right: 0.4, top: 0.2, bottom: -0.25, near: 0.5, far: 400 },
  width: 1400,
  height: 900,
}

describe('applyView', () => {
  it('sets position, orientation and an off-axis frustum that later updates keep', () => {
    const camera = new THREE.PerspectiveCamera(55, 2, 0.1, 100)
    applyView(camera, VIEW)
    const expected = new THREE.Matrix4().makePerspective(-0.3, 0.4, 0.2, -0.25, 0.5, 400)
    expect(camera.projectionMatrix.equals(expected)).toBe(true)
    camera.aspect = 3 // what a resize does
    camera.updateProjectionMatrix()
    expect(camera.projectionMatrix.equals(expected)).toBe(true)
    expect(camera.position.toArray()).toEqual([1, 5.5, 37])
    // a point on the right edge at the near plane projects to NDC x = 1
    const p = new THREE.Vector3(0.4, 0, -0.5).applyMatrix4(camera.matrixWorld).project(camera)
    expect(p.x).toBeCloseTo(1, 9)
  })

  it('refuses a frustum that is not one', () => {
    expect(() => applyView(new THREE.PerspectiveCamera(), { ...VIEW, frustum: { ...VIEW.frustum, right: -0.5 } })).toThrow(RangeError)
  })
})

describe('determinism helpers', () => {
  it('seeded random numbers repeat and stay in [0, 1)', () => {
    const a = seededRandom(19), b = seededRandom(19)
    const xs = Array.from({ length: 100 }, () => a())
    expect(xs).toEqual(Array.from({ length: 100 }, () => b()))
    expect(Math.min(...xs)).toBeGreaterThanOrEqual(0)
    expect(Math.max(...xs)).toBeLessThan(1)
  })

  it('seedMathRandom replaces Math.random and undoes it', () => {
    const original = Math.random
    const undo = seedMathRandom(5)
    const first = Math.random()
    undo()
    expect(Math.random).toBe(original)
    const again = seedMathRandom(5)
    expect(Math.random()).toBe(first)
    again()
  })

  it('flipRows puts the bottom row of a WebGL read last', () => {
    const px = new Uint8Array([1, 1, 1, 1, 2, 2, 2, 2]) // 1 × 2, bottom row first
    expect(Array.from(flipRows(px, 1, 2))).toEqual([2, 2, 2, 2, 1, 1, 1, 1])
  })

  it('trackLoading counts pending loads of a manager', () => {
    const manager = new THREE.LoadingManager()
    const loads = trackLoading(manager)
    manager.itemStart('a')
    manager.itemStart('b')
    manager.itemEnd('a')
    expect(loads.pending()).toBe(1)
    manager.itemEnd('b')
    manager.itemEnd('b')
    expect(loads.pending()).toBe(0)
  })
})

describe('createFidelityHook', () => {
  function stub() {
    const calls: string[] = []
    const match: FidelityScene = {
      setFrame: (f) => calls.push(`frame ${f}`),
      shift: (dx, dy) => calls.push(`shift ${dx} ${dy}`),
      setHidden: (h) => calls.push(`hidden ${h}`),
      figures: () => [],
      ready: vi.fn(async () => { calls.push('ready') }),
    }
    const hook = createFidelityHook({
      renderer: {} as THREE.WebGLRenderer, scene: new THREE.Scene(), camera: new THREE.PerspectiveCamera(), frames: 250,
      entityIds: ['own-6', 'ball-1'], match, nextFrame: async () => { calls.push('tick') },
    })
    return { hook, calls }
  }

  it('steps to a frame and resolves only after the figures are ready', async () => {
    const { hook, calls } = stub()
    await hook.setFrame(12)
    expect(calls).toEqual(['frame 12', 'tick', 'ready', 'tick', 'tick'])
    await expect(hook.setFrame(250)).rejects.toThrow(RangeError)
    await expect(hook.setFrame(1.5)).rejects.toThrow(RangeError)
  })

  it('passes shift and the background pass to the scene, and gives the legend', () => {
    const { hook, calls } = stub()
    hook.shift(1, 0)
    hook.setPass('background')
    hook.setPass('beauty')
    expect(calls).toEqual(['shift 1 0', 'hidden true', 'hidden false'])
    expect(hook.legend().entities).toEqual(['own-6', 'ball-1'])
    expect(hook.legend().regions[0]).toBe('other')
  })

  it('refuses a solo capture of a figure that is not drawn', () => {
    const { hook } = stub()
    expect(() => hook.capture('solo', 'own-6')).toThrow(RangeError)
  })
})
