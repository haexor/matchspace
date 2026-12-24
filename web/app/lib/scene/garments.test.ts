import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { collarBand, neckOpening } from './collar.js'
import { columnTop, garmentUv, profileAt, sheetSides, sheetTop } from './garment-uv.js'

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

describe('profileAt', () => {
  it('interpolates evenly spread samples and holds the ends', () => {
    expect(profileAt([0, 1, 4], 0.25)).toBeCloseTo(0.5)
    expect(profileAt([0, 1, 4], 0.75)).toBeCloseTo(2.5)
    expect(profileAt([0, 1, 4], -1)).toBe(0)
    expect(profileAt([0, 1, 4], 2)).toBe(4)
  })
})

describe('columnTop', () => {
  it('takes the highest point per column and is linear between the column centres', () => {
    const top = columnTop([0.001, 0.002, 0.007, 0.017], [1, 0.5, 2, 3], 0.005)      // columns from 0.001, centres 0.0035, 0.0085, …
    expect(top(0.0035)).toBeCloseTo(1)
    expect(top(0.006)).toBeCloseTo(1.5)
    expect(top(0.0135)).toBeCloseTo(2.5)    // the empty third column lies between its neighbours
    expect(top(0.0185)).toBeCloseTo(3)
  })
})

const SHAPE = {
  body: [0.2, 0.8, 0.02], sleeveS: [0.2, 0.3], sleeveC: [0.05, 0.4], sleeveW: [0.15, 0.2],
  top: { front: [0.1, 0.02, 0.1], back: [0.12, 0.02, 0.12] },
  collar: { front: [0.13, 0.15], back: [0.03, 0.05], height: [0.04, 0.06], ring: [0.03, 0.12, 0.16] },
}

describe('sheetTop', () => {
  it('follows the shoulder line of the sheet a little inside the outline', () => {
    expect(sheetTop(SHAPE, 0.2, true)).toBeCloseTo(0.1 + 0.012)
    expect(sheetTop(SHAPE, 0.8, false)).toBeCloseTo(0.12 + 0.012)
  })

  it('estimates the shoulder line for sheets imported without it', () => {
    const { top: _, ...old } = SHAPE
    expect(sheetTop(old, 0.5, true)).toBeCloseTo(0.02 + 0.012)
    expect(sheetTop(old, 0.2, true)).toBeCloseTo(0.02 + 0.35 * 0.28 + 0.012)
  })

  it('with the collar band leaves the drawn ring and the back rib out', () => {
    expect(sheetTop(SHAPE, 0.5, true, true)).toBeCloseTo(0.16 + 0.02)                  // under the ring's bottom edge
    const flat = { ...SHAPE, top: { front: [0.02, 0.02, 0.02], back: [0.02, 0.02, 0.02] } }
    expect(sheetTop(flat, 0.5 + 0.12 * 1.12 * 1.2, true, true)).toBeCloseTo(0.03 + 0.02)      // beside it: down to its centre row
    expect(sheetTop(flat, 0.8, true, true)).toBeCloseTo(0.02 + 0.012)                          // further out its sides are past
    expect(sheetTop(SHAPE, 0.2, true, true)).toBeCloseTo(0.1 + 0.012)                  // far away: the shoulder line
    expect(sheetTop(SHAPE, 0.5, false, true)).toBeCloseTo(0.02 + 0.012 + 0.06 + 0.02)  // under the back rib and its lower edge
  })

  it('without the band puts the drawn front collar onto the neckline (previous figure)', () => {
    const shape = { ...SHAPE, collar: undefined, neck: { depth: 0.14, half: 0.15 } }
    expect(sheetTop(shape, 0.5, true)).toBeCloseTo(0.14)
  })
})

/** A shirt without sleeves around the y axis: a tube (radius 0.15, y 0.7 to 1.176) closed at the top by shoulders falling away from a neck opening of radius 0.07 at y 1.2. */
function shirt() {
  const ring = new THREE.RingGeometry(0.07, 0.15, 64, 8).rotateX(-Math.PI / 2).translate(0, 1.2, 0).toNonIndexed()
  const rp = ring.attributes.position!
  for (let i = 0; i < rp.count; i++) rp.setY(i, 1.2 - 0.3 * (Math.hypot(rp.getX(i), rp.getZ(i)) - 0.07))      // the shoulders fall away from the opening
  const tube = new THREE.CylinderGeometry(0.15, 0.15, 0.476, 64, 10, true).translate(0, 0.938, 0).toNonIndexed()
  const pos = new Float32Array([...ring.attributes.position!.array, ...tube.attributes.position!.array])
  const nrm = new Float32Array([...ring.attributes.normal!.array, ...tube.attributes.normal!.array])
  const g = new THREE.BufferGeometry()
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3))
  g.setAttribute('normal', new THREE.BufferAttribute(nrm, 3))
  return g
}
const KIT = { size: [1000, 1000], boxes: { shirtFront: [0, 0, 400, 400], shirtBack: [500, 0, 400, 400] }, shape: SHAPE }
const CTX = { sleeve: { l: { from: new THREE.Vector3(0.155, 1.13, 0), dir: new THREE.Vector3(1, 0, 0), length: 0.1 }, r: { from: new THREE.Vector3(-0.155, 1.13, 0), dir: new THREE.Vector3(-1, 0, 0), length: 0.1 } } }

describe('neckOpening', () => {
  it('finds the edge of the opening all round', () => {
    const opening = neckOpening(shirt().attributes.position)!
    for (const [x, y, z] of opening.points) {
      expect(Math.hypot(x, z)).toBeCloseTo(0.07, 2)
      expect(y).toBeCloseTo(1.2, 2)
    }
    expect(Math.min(...opening.along)).toBeLessThan(0.005)           // measured from the front middle
    expect(Math.max(...opening.along)).toBeCloseTo(Math.PI * 0.07, 2)
  })
})

describe('collarBand', () => {
  it('lays the rib as a band of its height along the opening, front rib in front and back rib behind', () => {
    const g = shirt(), band = collarBand(g, KIT, CTX)!, p = g.attributes.position!
    const metres = (share: number) => (share / 0.94) * 0.5      // rib share of the sheet over the shirt's 0.5 m
    for (let i = 0; i < p.count; i++) {
      const r = Math.hypot(p.getX(i), p.getZ(i)), along = (r - 0.07) * Math.hypot(1, 0.3)
      if (p.getY(i) < 1.17) continue
      if (Math.abs(p.getZ(i)) < 0.06) continue      // the sides, where front and back rib blend
      const height = metres(p.getZ(i) > 0 ? 0.04 : 0.06)
      if (along < height - 0.004) expect(band.depth[i]).toBeLessThan(0)
      if (along > height + 0.004) expect(band.depth[i]).toBeGreaterThan(0)
      if (Math.abs(r - 0.07) < 1e-3 && Math.abs(p.getX(i)) < 1e-3) {
        const front = p.getZ(i) > 0
        expect(band.back[i]).toBeCloseTo(front ? 0 : 1)
        expect(band.uv[i * 4 + 1]).toBeCloseTo((0.13 * 400) / 1000, 2)     // the top of the front rib at the edge
        expect(band.uv[i * 4 + 3]).toBeCloseTo((0.03 * 400) / 1000, 2)
        if (front) expect(band.uv[i * 4]).toBeCloseTo(0.2, 2)              // the middle of the strip at the front middle
      }
    }
  })

  it('is null for a sheet without a measured collar', () => {
    expect(collarBand(shirt(), { ...KIT, shape: { ...SHAPE, collar: undefined } }, CTX)).toBeNull()
  })
})

describe('garmentUv of a shirt with the collar band', () => {
  it('reads the torso only below the top of the drawn shirt and the ring', () => {
    const g = shirt(), band = collarBand(g, KIT, CTX)!, uv = garmentUv('shirt', g, KIT, { ...CTX, collar: band })
    const p = g.attributes.position!, facing = sheetSides(p, g.attributes.normal!)
    for (let i = 0; i < p.count; i++) {
      if (band.depth[i] < 0) continue
      const front = facing[i] === 1, fx = (uv[i * 2]! * 1000 - (front ? 0 : 500)) / 400
      expect(uv[i * 2 + 1]! * 1000 / 400).toBeGreaterThanOrEqual(sheetTop(SHAPE, fx, front, true) - 1e-3)
    }
  })
})

describe('garmentUv of the chest', () => {
  it('reads one row of the sheet across the whole width below the neckline (straight lettering)', () => {
    // front panel 0.3 m wide, 0.6 m long, its top edge a V 0.1 m deep; the sheet's shoulder line is nearly flat
    const top = (x: number) => 1.2 - 0.1 * (1 - Math.min(1, Math.abs(x) / 0.1)), triangles: number[][][] = [], step = 0.01
    for (let x = -0.15; x < 0.149; x += step) for (let k = 0; k < 60; k++) {
      const y = (u: number, row: number) => 0.6 + ((top(u) - 0.6) * row) / 60
      for (const z of [0.1, -0.1]) {
        triangles.push([[x, y(x, k), z], [x + step, y(x + step, k), z], [x, y(x, k + 1), z]])
        triangles.push([[x + step, y(x + step, k), z], [x + step, y(x + step, k + 1), z], [x, y(x, k + 1), z]])
      }
    }
    const { p, n } = geometry(triangles, [0, 0, 1]), g = new THREE.BufferGeometry()
    g.setAttribute('position', p); g.setAttribute('normal', n)
    const shape = { ...SHAPE, collar: undefined, top: { front: [0.02, 0.02, 0.02], back: [0.02, 0.02, 0.02] } }
    const uv = garmentUv('shirt', g, { ...KIT, shape }, CTX), rows: number[] = []
    for (let i = 0; i < p.count; i++) if (p.getZ(i) > 0 && Math.abs(p.getY(i) - 0.93) < 0.003) rows.push(uv[i * 2 + 1]! * 1000 / 400)
    expect(rows.length).toBeGreaterThan(10)
    expect(Math.max(...rows) - Math.min(...rows)).toBeLessThan(0.02)      // 6 mm of height; column by column it was 0.09
  })
})

describe('garmentUv of socks', () => {
  it('reads the leg inside its measured outline, not the half of the rectangle', () => {
    const legs = [0.1, -0.1].map((x) => new THREE.CylinderGeometry(0.05, 0.05, 0.3, 16, 4, true).translate(x, 0.25, 0).toNonIndexed())
    const g = new THREE.BufferGeometry()
    for (const name of ['position', 'normal']) g.setAttribute(name, new THREE.BufferAttribute(new Float32Array([...legs[0]!.attributes[name]!.array, ...legs[1]!.attributes[name]!.array]), 3))
    const kit = { size: [1000, 1000], boxes: { sockL: [0, 0, 100, 300], sockR: [200, 0, 100, 300] }, shape: { ...SHAPE, sockR: Array(8).fill([0.3, 0.6]) } }
    const uv = garmentUv('socks', g, kit, CTX)
    for (let i = 0; i < uv.length / 2; i++) {
      if (uv[i * 2]! < 0.2) continue      // the left sock: no measured outline, the half of its rectangle as before
      const x = (uv[i * 2]! * 1000 - 200) / 100
      expect(x).toBeGreaterThanOrEqual(0.3 + 0.03 - 1e-6)
      expect(x).toBeLessThanOrEqual(0.6 - 0.03 + 1e-6)
    }
  })

  it('looks the outline up at the sheet row that is read, so a tapering leg stays inside it', () => {
    const geometry = new THREE.CylinderGeometry(0.05, 0.05, 0.3, 16, 8, true).translate(-0.1, 0.25, 0).toNonIndexed()
    // the left edge of the leg moves right by 0.4 of the rectangle width down the 62 % of the rectangle that the outline covers
    const outline = Array.from({ length: 8 }, (_, k) => [0.1 + 0.4 * ((k + 0.5) / 8), 0.9] as [number, number])
    const kit = { size: [1000, 1000], boxes: { sockL: [0, 0, 100, 300], sockR: [200, 0, 100, 300] }, shape: { ...SHAPE, sockL: outline } }
    const uv = garmentUv('socks', geometry, kit, CTX)
    for (let i = 0; i < uv.length / 2; i++) {
      const x = (uv[i * 2]! * 1000) / 100, y = (uv[i * 2 + 1]! * 1000) / 300      // column and row as shares of the sock rectangle
      if (y < 0.62 * 0.5 / 8 || y > 0.62 * 7.5 / 8) continue      // beyond the first and last measured row the outline is held, not extrapolated
      const left = 0.1 + 0.4 * (y / 0.62)
      expect(x).toBeGreaterThanOrEqual(left + 0.03 - 1e-4)      // inside the outline by the inset (0.03) at this very row
    }
  })
})
