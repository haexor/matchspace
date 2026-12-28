import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { pickFigure } from './pick'

describe('pickFigure', () => {
  const ray = new THREE.Ray(new THREE.Vector3(0, 1, 10), new THREE.Vector3(0, 0, -1))
  it('takes the nearest figure the ray passes', () => {
    expect(pickFigure(ray, [{ x: 0, z: -5 }, { x: 0.2, z: 2 }, { x: 3, z: 0 }])).toBe(1)
    expect(pickFigure(ray, [{ x: 3, z: 0 }])).toBeNull()
  })
})
