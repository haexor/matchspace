import * as THREE from 'three'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { figure } from './cloth-fixture'
import { ClothScene } from './cloth-player'
import type { ClothFigure, ClothPlayer } from './cloth-player'
import { RATE } from './cloth-time'

// 025 T017: one player's cloth, with Jolt in Node (the figure: cloth-fixture.ts).

/** Shown minus bound (skinned) position of the hem vertices, mean along z (m). */
function hemLead(player: ClothPlayer, f: ClothFigure, hem: number[]): number {
  const out = new Float32Array(3 * hem.length), p = new THREE.Vector3()
  expect(player.shown(f.shirt.render, hem, out)).toBe(true)
  let s = 0
  hem.forEach((v, k) => {
    f.shirt.render.getVertexPosition(v, p).applyMatrix4(f.shirt.render.matrixWorld)
    s += out[3 * k + 2]! - p.z
  })
  return s / hem.length
}

describe('one player\'s cloth', () => {
  let scene: ClothScene
  beforeAll(async () => { scene = await ClothScene.create() })
  afterAll(() => scene.dispose())

  it('starts on the skinned kit when switched on, and shows the bound kit at once when switched off', () => {
    const { figure: f, hem } = figure()
    f.root.position.set(3, 0, -2)
    const player = scene.add(f)
    scene.advance(0)
    expect(f.shirt.uniforms.clothLevel.value).toBe(1)
    expect(Math.abs(hemLead(player, f, hem))).toBeLessThan(1e-4)
    player.setEnabled(false)
    expect(f.shirt.uniforms.clothLevel.value).toBe(0)
    expect(player.shown(f.shirt.render, hem, new Float32Array(3 * hem.length))).toBe(false)
    scene.remove(player)
  })

  it('swings the hem forward when the player stops, and lets it settle', () => {
    const { figure: f, hem } = figure()
    const player = scene.add(f)
    const speed = 4, dt = 1 / RATE, lead: number[] = []
    let time = 0
    for (let k = 0; k <= 2.5 * RATE; k++, time += dt) {
      if (time < 1) f.root.position.z = speed * time
      scene.advance(time)
      if (time >= 1) lead.push(hemLead(player, f, hem))
    }
    const peak = Math.max(...lead)
    expect(peak).toBeGreaterThan(0.004)                                 // forward after the stop
    expect(peak).toBeLessThan(0.04 + 0.006)                             // within the maximum distance
    const last = lead.slice(-Math.round(0.5 * RATE))                     // the last half second
    expect(Math.max(...last.map(Math.abs))).toBeLessThan(0.2 * peak)    // settled
    scene.remove(player)
  })

  it('follows the pose in every image between steps (slow motion), without jumps', () => {
    const { figure: f, hem } = figure()
    const player = scene.add(f)
    const frame = 1 / (4 * RATE * 2), lead: number[] = []                // eight images per step, as at a quarter speed on 60 Hz
    let time = 0
    for (let k = 0; k < 1.5 / frame; k++, time += frame) {
      f.root.position.z = 2 * time                                       // walking steadily at 2 m/s
      scene.advance(time)
      if (time >= 1) lead.push(hemLead(player, f, hem))
    }
    const jumps = lead.slice(1).map((l, k) => Math.abs(l - lead[k]!))
    expect(Math.max(...jumps)).toBeLessThan(0.0005)                      // the body moves 4 mm per image; the hem must not stand and jump
    scene.remove(player)
  })

  it('places the cloth on the skinned kit again after a seek', () => {
    const { figure: f, hem } = figure()
    const player = scene.add(f)
    let time = 10
    for (let k = 0; k < 20; k++, time += 1 / RATE) {
      f.root.position.z = 5 * (time - 10)
      scene.advance(time)
    }
    expect(Math.abs(hemLead(player, f, hem))).toBeGreaterThan(0)
    f.root.position.z = 40
    scene.advance(time + 3)                                               // a jump of 3 s
    expect(Math.abs(hemLead(player, f, hem))).toBeLessThan(1e-4)
    scene.remove(player)
  })
})
