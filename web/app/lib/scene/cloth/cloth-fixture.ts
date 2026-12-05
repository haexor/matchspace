// A test figure with cloth (025): a shirt tube on a single pelvis bone, held at the top, free (4 cm) at the hem; for the tests of the
// cloth in the page's thread and in the worker. Not imported by the app.
import * as THREE from 'three'
import { bindVertices, restOf } from './cloth-binding'
import { clothUniforms } from './cloth-material'
import type { ClothFigure } from './cloth-player'
import type { ClothMesh } from './cloth-world'

const TOP = 1.2, HEM = 0.8, RING = 24, ROWS = 9

export function clothTube(): ClothMesh {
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

export function figure(): { figure: ClothFigure, hem: number[] } {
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
