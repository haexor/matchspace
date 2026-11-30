import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { sheetSides } from './garments.js'

/** Non-indexed triangles from corner lists [x, y, z][] with normals all pointing along `normal`. */
function geometry(triangles: number[][][], normal: number[]) {
  const pos = triangles.flat(2), nrm = triangles.flatMap((t) => t.flatMap(() => normal))
  return { p: new THREE.Float32BufferAttribute(pos, 3), n: new THREE.Float32BufferAttribute(nrm, 3) }
}

describe('sheetSides', () => {
  it('splits by the middle of the garment at each height, not by the normal', () => {
    // a tube cross-section from z = -0.1 to 0.1; at the side (z slightly in front) one triangle whose normal points backwards
    const { p, n } = geometry([
      [[0, 1, 0.1], [0.05, 1, 0.1], [0, 1.01, 0.1]],          // front
      [[0, 1, -0.1], [0.05, 1, -0.1], [0, 1.01, -0.1]],       // back
      [[0.15, 1, 0.02], [0.15, 1.01, 0.03], [0.15, 1, 0.01]], // side, a little in front, normal backwards
    ], [0, 0, -1])
    expect(Array.from(sheetSides(p, n))).toEqual([1, 1, 1, 0, 0, 0, 1, 1, 1])
  })

  it('follows a middle that moves with the height', () => {
    const { p, n } = geometry([
      [[0, 0, 0.3], [0.05, 0, 0.3], [0, 0.005, 0.3]],
      [[0, 0, 0.1], [0.05, 0, 0.1], [0, 0.005, 0.1]],
      [[0, 1, 0.1], [0.05, 1, 0.1], [0, 1.005, 0.1]],
      [[0, 1, -0.1], [0.05, 1, -0.1], [0, 1.005, -0.1]],
    ], [0, 0, 1])
    expect(Array.from(sheetSides(p, n))).toEqual([1, 1, 1, 0, 0, 0, 1, 1, 1, 0, 0, 0])
  })
})
