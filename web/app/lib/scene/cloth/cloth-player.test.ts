import * as THREE from 'three'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { bindVertices, restOf } from './cloth-binding'
import { clothUniforms } from './cloth-material'
import { ClothScene } from './cloth-player'
import type { ClothFigure, ClothPlayer } from './cloth-player'
import { RATE } from './cloth-time'
import type { ClothMesh } from './cloth-world'

// 025 T017: one player's cloth, with Jolt in Node: a shirt tube on a single pelvis bone, held at the top, free (4 cm) at the hem.
const TOP = 1.2, HEM = 0.8, RING = 24, ROWS = 9

function clothTube(): ClothMesh {
  const positions: number[] = [], indices: number[] = [], max: number[] = []
  for (let r = 0; r < ROWS; r++) for (let k = 0; k < RING; k++) {
    const a = (2 * Math.PI * k) / RING, t = r / (ROWS - 1)
    positions.push(0.15 * Math.cos(a), TOP + (HEM - TOP) * t, 0.15 * Math.sin(a))
    max.push(0.04 * t)                                                  // ramps up from the top, as the template ramps it from the hem
  }
  for (let r = 0; r + 1 < ROWS; r++) for (let k = 0; k < RING; k++) {
    const a = r * RING + k, b = r * RING + ((k + 1) % RING), c = a + RING, d = b + RING
    indices.push(a, b, c, b, d, c)
  }
  const n = positions.length / 3
  return {
    positions: Float32Array.from(positions), indices: Uint32Array.from(indices), maxDistance: Float32Array.from(max),
    joints: new Uint16Array(4 * n), weights: Float32Array.from({ length: 4 * n }, (_, i) => (i % 4 === 0 ? 1 : 0)),
  }
}

function figure(): { figure: ClothFigure, hem: number[] } {
  const root = new THREE.Group(), bone = new THREE.Bone()
  bone.name = 'pelvis'
  root.add(bone)
  root.updateMatrixWorld(true)
  const skeleton = new THREE.Skeleton([bone])
  const positions: number[] = [], normals: number[] = [], hem: number[] = []
  for (let r = 0; r < 12; r++) for (let k = 0; k < 40; k++) {
    const a = (2 * Math.PI * (k + 0.5)) / 40, y = TOP - 0.01 - ((TOP - HEM - 0.02) * r) / 11
    if (r === 11) hem.push(positions.length / 3)
    positions.push(0.152 * Math.cos(a), y, 0.152 * Math.sin(a))
    normals.push(Math.cos(a), 0, Math.sin(a))
  }
  const g = new THREE.BufferGeometry()
  g.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
  g.setAttribute('normal', new THREE.Float32BufferAttribute(normals, 3))
  g.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(new Uint16Array(4 * 480), 4))
  g.setAttribute('skinWeight', new THREE.Float32BufferAttribute(Float32Array.from({ length: 4 * 480 }, (_, i) => (i % 4 === 0 ? 1 : 0)), 4))
  const render = new THREE.SkinnedMesh(g, new THREE.MeshStandardMaterial())
  root.add(render)
  render.bind(skeleton)
  const mesh = clothTube()
  const binding = bindVertices(restOf(render).positions, { positions: mesh.positions, indices: mesh.indices })
  return { figure: { root, shirt: { render, mesh, skeleton, binding, uniforms: clothUniforms() }, shorts: null }, hem }
}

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
