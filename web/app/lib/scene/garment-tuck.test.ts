import { describe, expect, it } from 'vitest'
import * as THREE from 'three'
import { FADE, blendWeights, tuckUnder, tuckWeights } from './garment-tuck'

// The shorts under the shirt take the shirt's skin weights (owner, 2026-12-03: shorts poked through the shirt in some poses).
/** A vertical tube: rings of `around` vertices from y0 to y1 every `step`, radius r, indexed triangles. */
function tube(r: number, y0: number, y1: number, step = 0.005, around = 32) {
  const rows = Math.round((y1 - y0) / step) + 1
  const positions: number[] = [], index: number[] = []
  for (let i = 0; i < rows; i++) {
    for (let j = 0; j < around; j++) {
      const a = (2 * Math.PI * j) / around
      positions.push(r * Math.cos(a), y0 + i * step, r * Math.sin(a))
    }
  }
  for (let i = 0; i + 1 < rows; i++) {
    for (let j = 0; j < around; j++) {
      const a = i * around + j, b = i * around + ((j + 1) % around), c = a + around, d = b + around
      index.push(a, c, b, b, c, d)
    }
  }
  return { positions: Float32Array.from(positions), index: Uint32Array.from(index), count: rows * around }
}

/** Every vertex fully on one bone. */
function weightsOn(count: number, bone: number) {
  const index = new Uint16Array(count * 4), weight = new Float32Array(count * 4)
  for (let v = 0; v < count; v++) { index[4 * v] = bone; weight[4 * v] = 1 }
  return { index, weight }
}

// shorts: radius 0.10, y 0 … 0.30 on bone 1 (thigh); shirt: radius 0.12, y 0.15 … 0.45 on bone 2 (spine)
const shorts = tube(0.1, 0, 0.3)
const shirt = tube(0.12, 0.15, 0.45)
const result = tuckWeights({ positions: shorts.positions, weights: weightsOn(shorts.count, 1) },
  { positions: shirt.positions, index: shirt.index, weights: weightsOn(shirt.count, 2) })
const boneShare = (v: number, bone: number) => [0, 1, 2, 3].reduce((s, k) => s + (result.index[4 * v + k] === bone ? result.weight[4 * v + k]! : 0), 0)
const at = (y: number) => Math.round(y / 0.005) * 32

describe('tuckWeights', () => {
  it('gives the shorts under the shirt the shirt\'s weights, well above its edge fully', () => {
    expect(boneShare(at(0.28), 2)).toBeCloseTo(1)
    expect(boneShare(at(0.15 + FADE + 0.01), 2)).toBeCloseTo(1)
  })

  it('keeps the shorts\' own weights below the shirt', () => {
    expect(boneShare(at(0.1), 1)).toBeCloseTo(1)
    expect(boneShare(at(0.1), 2)).toBe(0)
  })

  it('fades over FADE above the edge of the covered part', () => {
    const low = boneShare(at(0.155), 2), mid = boneShare(at(0.165), 2)
    expect(low).toBeGreaterThan(0)
    expect(low).toBeLessThan(mid)
    expect(mid).toBeLessThan(1)
  })

  it('gives the same weights to vertices at the same place (kit sheet geometry repeats corners)', () => {
    const twice = { positions: Float32Array.from([...shorts.positions.slice(0, 3 * at(0.2) + 3), ...shorts.positions.slice(3 * at(0.2), 3 * at(0.2) + 3)]) }
    const n = twice.positions.length / 3
    const r = tuckWeights({ positions: twice.positions, weights: weightsOn(n, 1) }, { positions: shirt.positions, index: shirt.index, weights: weightsOn(shirt.count, 2) })
    expect(Array.from(r.weight.slice(4 * (n - 2), 4 * (n - 1)))).toEqual(Array.from(r.weight.slice(4 * (n - 1), 4 * n)))
  })

  it('maps the shirt\'s bones onto the shorts\' skeleton', () => {
    const r = tuckWeights({ positions: shorts.positions, weights: weightsOn(shorts.count, 1) },
      { positions: shirt.positions, index: shirt.index, weights: weightsOn(shirt.count, 2) }, (b) => (b === 2 ? 7 : -1))
    expect(r.index[4 * at(0.28)]).toBe(7)
  })
})

describe('blendWeights', () => {
  it('keeps four bones summing to 1', () => {
    const a = new Map([[0, 0.4], [1, 0.3], [2, 0.3]]), b = new Map([[3, 0.5], [4, 0.5]])
    const out = blendWeights(a, b, 0.5)
    expect(out).toHaveLength(4)
    expect(out.reduce((s, [, w]) => s + w, 0)).toBeCloseTo(1)
  })
})

describe('tuckUnder', () => {
  function skinned(t: ReturnType<typeof tube>, bone: number, bones: THREE.Bone[]) {
    const g = new THREE.BufferGeometry()
    g.setAttribute('position', new THREE.BufferAttribute(t.positions, 3))
    g.setIndex(new THREE.BufferAttribute(t.index, 1))
    const w = weightsOn(t.count, bone)
    g.setAttribute('skinIndex', new THREE.BufferAttribute(w.index, 4))
    g.setAttribute('skinWeight', new THREE.BufferAttribute(w.weight, 4))
    const mesh = new THREE.SkinnedMesh(g, new THREE.MeshBasicMaterial())
    mesh.bind(new THREE.Skeleton(bones))
    return mesh
  }

  it('shares one tucked copy per pair and leaves the original alone', () => {
    const bones = ['pelvis', 'thigh_l', 'spine_01'].map((name) => Object.assign(new THREE.Bone(), { name }))
    const shirtMesh = skinned(shirt, 2, bones)
    const a = skinned(shorts, 1, bones), b = new THREE.SkinnedMesh(a.geometry, a.material)
    b.bind(a.skeleton)
    const original = a.geometry
    tuckUnder(a, shirtMesh)
    tuckUnder(b, shirtMesh)
    expect(a.geometry).not.toBe(original)
    expect(a.geometry).toBe(b.geometry)
    expect(original.getAttribute('skinIndex').getX(at(0.28))).toBe(1)
    expect(a.geometry.getAttribute('skinIndex').getX(at(0.28))).toBe(2)
  })
})
