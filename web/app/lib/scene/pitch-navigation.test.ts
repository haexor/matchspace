import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { groundPoint, keepInside, pinch, releaseDistance, turnAbout, walk, zoomAbout } from './pitch-navigation'

const LIMITS = { min: 2, max: 250 }

function looking(from: [number, number, number], at: [number, number, number]) {
  const camera = new THREE.PerspectiveCamera(55, 16 / 9, 0.1, 1000)
  const target = new THREE.Vector3(...at)
  camera.position.set(...from)
  camera.lookAt(target)
  camera.updateMatrixWorld()
  return { camera, view: { position: camera.position, target } }
}
const onScreen = (camera: THREE.PerspectiveCamera, p: THREE.Vector3) => {
  camera.updateMatrixWorld()
  return p.clone().project(camera)
}
const v2 = (x: number, y: number) => new THREE.Vector2(x, y)

describe('groundPoint', () => {
  it('finds the ground under the picture point', () => {
    const { camera } = looking([0, 30, 40], [0, 0, 0])
    const p = groundPoint(camera, v2(0.4, -0.3), 0)
    expect(p.y).toBe(0)
    expect(onScreen(camera, p).x).toBeCloseTo(0.4)
    expect(onScreen(camera, p).y).toBeCloseTo(-0.3)
  })

  it('stays near and ahead for the sky', () => {
    const { camera } = looking([0, 2, 10], [0, 1.5, 0])
    const p = groundPoint(camera, v2(0, 0.9), 0)
    expect(p.z).toBeLessThan(10)
    expect(p.z).toBeGreaterThan(-20)
  })
})

describe('zoomAbout', () => {
  it('comes closer and keeps the point under the pointer in place', () => {
    const { camera, view } = looking([5, 30, 40], [5, 0, 0])
    const p = groundPoint(camera, v2(-0.5, 0.2), 0)
    zoomAbout(view, p, 0.5, LIMITS)
    expect(camera.position.y).toBeCloseTo(15)
    expect(onScreen(camera, p).x).toBeCloseTo(-0.5)
    expect(onScreen(camera, p).y).toBeCloseTo(0.2)
  })

  it('stops at the limits and above the ground', () => {
    const { view } = looking([0, 30, 40], [0, 0, 0])
    zoomAbout(view, new THREE.Vector3(), 100, LIMITS)
    expect(view.position.length()).toBeCloseTo(250)
    zoomAbout(view, new THREE.Vector3(), 1e-6, LIMITS)
    expect(view.position.length()).toBeCloseTo(2)
    const low = looking([0, 1.7, 0], [0, 0, -60])
    zoomAbout(low.view, new THREE.Vector3(0, 0, -10), 0.01, LIMITS)
    expect(low.view.position.y).toBeGreaterThan(0.3)
  })

  it('comes closer to a player also from a level camera', () => {
    const { view } = looking([0, 1, 12], [0, 1, 0])
    zoomAbout(view, new THREE.Vector3(0, 1, 0), 0.5, LIMITS)
    expect(view.position.toArray()).toEqual([0, 1, 6])
  })
})

describe('walk', () => {
  it('goes where the camera looks, and to its right', () => {
    const { camera, view } = looking([0, 10, 20], [0, 0, 0])
    walk(view, camera, new Set(['KeyW']), 0.1)
    expect(view.target.z).toBeLessThan(0)
    expect(view.target.x).toBeCloseTo(0)
    expect(view.position.y).toBe(10)
    walk(view, camera, new Set(['KeyD']), 0.1)
    expect(view.target.x).toBeGreaterThan(0)
  })

  it('follows a turned camera and works straight from above', () => {
    const side = looking([20, 10, 0], [0, 0, 0])
    walk(side.view, side.camera, new Set(['KeyW']), 0.1)
    expect(side.view.target.x).toBeLessThan(0)
    const top = looking([0, 95, 0.01], [0, 0, 0])
    walk(top.view, top.camera, new Set(['KeyW']), 0.1)
    expect(top.view.target.z).toBeLessThan(0)
  })

  it('is faster from far away, with Shift, and not faster diagonally', () => {
    const way = (height: number, ...codes: string[]) => {
      const { camera, view } = looking([0, height, height], [0, 0, 0])
      walk(view, camera, new Set(codes), 0.1)
      return view.target.length()
    }
    expect(way(40, 'KeyW')).toBeGreaterThan(way(5, 'KeyW'))
    expect(way(5, 'KeyW', 'ShiftLeft')).toBeGreaterThan(way(5, 'KeyW'))
    expect(way(5, 'KeyW', 'KeyD')).toBeCloseTo(way(5, 'KeyW'))
  })
})

describe('pinch and turn', () => {
  it('reads zoom, turn and tilt apart', () => {
    const apart = pinch([v2(100, 100), v2(200, 100)], [v2(50, 100), v2(250, 100)])
    expect(apart).toMatchObject({ scale: 0.5, tilt: 0 })
    expect(apart.turn).toBeCloseTo(0)
    expect(pinch([v2(100, 100), v2(200, 100)], [v2(100, 80), v2(200, 70)]).tilt).toBe(-20)
    expect(pinch([v2(100, 100), v2(200, 100)], [v2(100, 80), v2(200, 120)]).tilt).toBe(0)
  })

  it('turns the ground with the fingers and keeps the point between them', () => {
    const { camera, view } = looking([0, 40, 20], [0, 0, 0])
    const middle = new THREE.Vector3(0, 0, 0)
    const right = new THREE.Vector3(5, 0, 0)
    const { turn } = pinch([v2(-50, 0), v2(50, 0)], [v2(-50, -10), v2(50, 10)]) // right finger down: clockwise
    turnAbout(view, middle, turn)
    camera.lookAt(view.target)
    expect(onScreen(camera, middle).x).toBeCloseTo(0)
    expect(onScreen(camera, right).y).toBeLessThan(0) // it went down with the finger
  })
})

describe('releaseDistance', () => {
  it('is the ground ahead, but near in a flat or rising view', () => {
    expect(releaseDistance(20, -0.5)).toBe(40)
    expect(releaseDistance(1.7, -0.01)).toBeCloseTo(10.2)
    expect(releaseDistance(1.7, 0.2)).toBeCloseTo(10.2)
  })
})

describe('keepInside', () => {
  it('brings the centre back to the edge without changing the direction', () => {
    const { view } = looking([100, 10, 20], [90, 0, 0])
    keepInside(view, { x: 60, z: 40 }, new THREE.Vector3(60, 0, 0))
    expect(view.target.toArray()).toEqual([60, 0, 0])
    expect(view.position.toArray()).toEqual([70, 10, 20])
  })

  it('does not pull a view that begins outside, and lets it only come back', () => {
    const { view } = looking([0, 2, 0], [0, 0, 60])
    const before = view.target.clone()
    keepInside(view, { x: 60, z: 40 }, before)
    expect(view.position.z).toBe(0)
    view.target.z += 5
    view.position.z += 5
    keepInside(view, { x: 60, z: 40 }, before)
    expect(view.position.z).toBe(0)
    view.target.z -= 5
    view.position.z -= 5
    keepInside(view, { x: 60, z: 40 }, before)
    expect(view.position.z).toBe(-5)
  })
})
