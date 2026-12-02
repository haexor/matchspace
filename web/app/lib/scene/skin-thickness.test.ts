import { describe, expect, it } from 'vitest'
import * as THREE from 'three'
import { addThickness, thicknessWeights } from './skin-light'

// 022 US2: where the body is thin enough for light to come through (fingers, ear rims, nose).
const BONES = ['pelvis', 'Head', 'index_02_l', 'hand_l']

/** Vertices with a position and one bone each: [x, y, z, bone]. The head bone sits at (0, 1.6, 0). */
function mesh(rows: Array<[number, number, number, number]>) {
  const position = new THREE.BufferAttribute(new Float32Array(rows.flatMap(([x, y, z]) => [x, y, z])), 3)
  const skinIndex = new THREE.BufferAttribute(new Uint16Array(rows.flatMap(([, , , b]) => [b, 0, 0, 0])), 4)
  const skinWeight = new THREE.BufferAttribute(new Float32Array(rows.flatMap(() => [1, 0, 0, 0])), 4)
  return { position, skinIndex, skinWeight }
}

const head = new THREE.Vector3(0, 1.6, 0)
const rows: Array<[number, number, number, number]> = [
  [0.075, 1.6, 0, 1],     // 0 ear rim: at the head's widest, at the head bone's height
  [-0.075, 1.6, 0, 1],    // 1 other ear
  [0.075, 1.72, 0, 1],    // 2 widest but at the crown: no ear
  [0, 1.6, 0.1, 1],       // 3 nose tip
  [0.06, 1.6, 0.1, 1],    // 4 cheek, forward but wide: no nose
  [0, 1.5, 0.02, 1],      // 5 chin
  [0.3, 1.0, 0, 2],       // 6 finger
  [0.25, 1.0, 0, 3],      // 7 palm (hand bone)
  [0, 1.0, 0.1, 0],       // 8 belly
]

describe('thicknessWeights', () => {
  const { position, skinIndex, skinWeight } = mesh(rows)
  const t = thicknessWeights(position, skinIndex, skinWeight, BONES, head)

  it('marks fingers fully, but not the palm', () => {
    expect(t[6]).toBe(1)
    expect(t[7]).toBe(0)
  })

  it('marks both ear rims and the nose tip', () => {
    expect(t[0]).toBeGreaterThan(0.9)
    expect(t[1]).toBeGreaterThan(0.9)
    expect(t[3]).toBeGreaterThan(0.9)
  })

  it('leaves crown, cheek, chin and torso thick', () => {
    for (const i of [2, 4, 5, 8]) expect(t[i]).toBe(0)
  })
})

describe('addThickness', () => {
  it('adds the attribute once and keeps it for the next figure of the template', () => {
    const { position, skinIndex, skinWeight } = mesh(rows)
    const geometry = new THREE.BufferGeometry()
    geometry.setAttribute('position', position)
    geometry.setAttribute('skinIndex', skinIndex)
    geometry.setAttribute('skinWeight', skinWeight)
    const bones = BONES.map((name) => Object.assign(new THREE.Bone(), { name }))
    bones[1]!.position.copy(head)
    bones[1]!.updateMatrixWorld(true)
    const body = new THREE.SkinnedMesh(geometry, new THREE.MeshStandardMaterial())
    body.bind(new THREE.Skeleton(bones))
    addThickness(body)
    const first = geometry.getAttribute('skinThickness')
    expect(first.count).toBe(rows.length)
    expect(first.getX(0)).toBeGreaterThan(0.9)
    addThickness(new THREE.SkinnedMesh(geometry, new THREE.MeshStandardMaterial()))
    expect(geometry.getAttribute('skinThickness')).toBe(first)
  })
})
