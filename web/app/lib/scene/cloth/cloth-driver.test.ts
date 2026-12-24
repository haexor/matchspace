import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { createClothDriver } from './cloth-driver'
import type { ClothScenes } from './cloth-player'
import { BLEND_SECONDS } from './cloth-lod'

/** A stand-in for the engine: players that record their switch and blend level. */
function fakeScene() {
  const cost = { ms: null as number | null }
  const made: Array<{ on: boolean, level: number, resets: number }> = []
  const scene = {
    add: () => {
      const p = { on: false, level: 1, resets: 0, carry: new THREE.Vector3(), setEnabled(v: boolean) { p.on = v }, setLevel(v: number) { p.level = v }, reset() { p.resets++ } }
      made.push(p)
      return p
    },
    remove: () => {},
    setEnabled: () => {},
    advance: () => 0,
    stepCost: () => cost.ms,
    stepBudget: 25,
    dispose: () => {},
  }
  return { scene: scene as unknown as ClothScenes, made, cost }
}

/** A figure root whose hips stand at z (the camera looks down -z from z = 10). */
function figure(z: number) {
  const bone = new THREE.Bone()
  bone.position.set(0, 1, z)
  bone.updateMatrixWorld()
  const root = new THREE.Object3D()
  root.userData.cloth = { shirt: { skeleton: { bones: [bone] } } }
  return root
}

const flush = () => new Promise((resolve) => setTimeout(resolve, 0))

describe('the cloth driver under a limit', () => {
  const camera = new THREE.PerspectiveCamera(50, 1.5, 0.1, 500)
  camera.position.set(0, 2, 10)
  camera.lookAt(0, 1, 0)

  it('simulates only the nearest players and blends them in', async () => {
    const { scene, made } = fakeScene()
    let clock = 0
    const driver = createClothDriver({ on: true, onFailed: () => {}, create: async () => scene, limit: 1, now: () => clock })
    await flush()
    driver.figure('near', figure(5), true)
    driver.figure('far', figure(-20), true)
    driver.advance(0, true, camera)
    const [near, far] = made
    expect(near!.on).toBe(true)
    expect(far!.on).toBe(false)
    expect(near!.level).toBe(0) // the first frame: nothing blended yet
    clock = BLEND_SECONDS / 2
    driver.advance(0.04, true, camera)
    expect(near!.level).toBeCloseTo(0.1 / BLEND_SECONDS, 6) // a frame moves at most 0.1 s of the blend
    for (let k = 0; k < 10; k++) { clock += 0.05; driver.advance(0.04, true, camera) }
    expect(near!.level).toBe(1)
  })

  it('keeps a player simulated while it blends out, then switches it off', async () => {
    const { scene, made } = fakeScene()
    let clock = 0
    const driver = createClothDriver({ on: true, onFailed: () => {}, create: async () => scene, limit: 1, now: () => clock })
    await flush()
    const a = figure(5), b = figure(-20)
    driver.figure('a', a, true)
    driver.figure('b', b, true)
    for (let k = 0; k < 10; k++) { clock += 0.05; driver.advance(0, true, camera) }
    // b comes much nearer than a: a blends out, still simulated until its level reaches 0
    b.userData.cloth.shirt.skeleton.bones[0].position.set(0, 1, 8)
    b.userData.cloth.shirt.skeleton.bones[0].updateMatrixWorld()
    clock += 0.05
    driver.advance(0, true, camera)
    expect(made[0]!.on).toBe(true)
    expect(made[0]!.level).toBeLessThan(1)
    for (let k = 0; k < 10; k++) { clock += 0.05; driver.advance(0, true, camera) }
    expect(made[0]!.on).toBe(false)
    expect(made[0]!.level).toBe(0)
    expect(made[1]!.on).toBe(true)
  })

  it('simulates fewer players when the measured cost does not fit them', async () => {
    const { scene, made, cost } = fakeScene()
    let clock = 0
    const driver = createClothDriver({ on: true, onFailed: () => {}, create: async () => scene, limit: 3, now: () => clock })
    await flush()
    for (let k = 0; k < 3; k++) driver.figure(k, figure(5 - 5 * k), true)
    for (let k = 0; k < 10; k++) { clock += 0.05; driver.advance(0, true, camera) }
    expect(made.map((p) => p.on)).toEqual([true, true, true])
    cost.ms = 10                                                       // two players fit into 25 ms per step
    for (let k = 0; k < 10; k++) { clock += 0.05; driver.advance(0, true, camera) }
    expect(made.map((p) => p.on)).toEqual([true, true, false])         // the farthest blended out
    expect(made[2]!.level).toBe(0)
  })

  it('passes on a failure after the start, but not once disposed', async () => {
    const { scene } = fakeScene()
    let failures = 0
    const driver = createClothDriver({ on: true, onFailed: () => { failures++ }, create: async () => scene })
    await flush()
    scene.onFailed!(new Error('worker'))
    expect(failures).toBe(1)
    driver.dispose()
    scene.onFailed!(new Error('worker'))
    expect(failures).toBe(1)
  })

  it('simulates every shown player without a limit, a hidden one not', async () => {
    const { scene, made } = fakeScene()
    const driver = createClothDriver({ on: true, onFailed: () => {}, create: async () => scene })
    await flush()
    driver.figure(1, figure(5), true)
    driver.figure(2, figure(-20), false)
    driver.advance(0, true, camera)
    expect(made.map((p) => [p.on, p.level])).toEqual([[true, 1], [false, 1]])
  })
})
