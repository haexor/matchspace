import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { disposeFigure } from './figure-dispose'

/** Counts `dispose` events of three.js objects. */
function counter() {
  const counts = new Map<object, number>()
  const watch = <T extends THREE.EventDispatcher<{ dispose: object }>>(o: T): T => {
    o.addEventListener('dispose', () => counts.set(o, (counts.get(o) ?? 0) + 1))
    return o
  }
  return { watch, count: (o: object) => counts.get(o) ?? 0 }
}

describe('disposeFigure', () => {
  it('releases what the figure made for itself and keeps what it shares with the template', () => {
    const { watch, count } = counter()
    const sharedGeometry = watch(new THREE.BufferGeometry())
    const sharedMaterial = watch(new THREE.MeshStandardMaterial())
    const sharedMap = watch(new THREE.Texture())
    const ownMaterial = watch(new THREE.MeshStandardMaterial({ map: sharedMap }))
    const ownGeometry = watch(new THREE.BufferGeometry())
    const number = watch(new THREE.Texture())

    const bone = new THREE.Bone()
    const skeleton = new THREE.Skeleton([bone])
    skeleton.computeBoneTexture()
    const boneTexture = watch(skeleton.boneTexture!)
    const body = new THREE.SkinnedMesh(sharedGeometry, ownMaterial)
    body.add(bone)
    body.bind(skeleton)
    const eyes = new THREE.SkinnedMesh(sharedGeometry, sharedMaterial)
    eyes.bind(skeleton)
    const edge = new THREE.Mesh(sharedGeometry, ownMaterial) // a second mesh with the same own material: disposed once

    const scene = new THREE.Scene(), root = new THREE.Group()
    root.add(body, eyes, edge)
    scene.add(root)

    disposeFigure(root, { shared: new Set([sharedMaterial]), textures: [number], geometries: [ownGeometry] })

    expect(root.parent).toBeNull()
    expect(count(ownMaterial)).toBe(1)
    expect(count(boneTexture)).toBe(1)
    expect(count(number)).toBe(1)
    expect(count(ownGeometry)).toBe(1)
    expect(count(sharedMaterial)).toBe(0)
    expect(count(sharedGeometry)).toBe(0)
    expect(count(sharedMap)).toBe(0)
  })
})
