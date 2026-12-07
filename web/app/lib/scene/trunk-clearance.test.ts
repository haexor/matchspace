import { describe, expect, it } from 'vitest'
import * as THREE from 'three'
import { trunkClearer, trunkShape } from './trunk-clearance'

const TRUNK = 0.15   // m: radius of the figure's round trunk, its axis at x = z = 0

/** A skinned figure: a round trunk from 0.85 to 1.3 m on the spine, the left arm in the T-pose from the shoulder at (0.18, 1.35, 0). */
function figure() {
  const chain: Array<[string, string | null, [number, number, number]]> = [
    ['pelvis', null, [0, 0.9, 0]], ['spine_01', 'pelvis', [0, 0.1, 0]], ['spine_02', 'spine_01', [0, 0.1, 0]], ['spine_03', 'spine_02', [0, 0.15, 0]],
    ['upperarm_l', 'spine_03', [0.18, 0.1, 0]], ['lowerarm_l', 'upperarm_l', [0.25, 0, 0]], ['hand_l', 'lowerarm_l', [0.22, 0, 0]],
    ['middle_01_l', 'hand_l', [0.09, 0, 0]],
  ]
  const bones: Record<string, THREE.Bone> = {}
  for (const [name, parent, at] of chain) {
    const bone = (bones[name] = new THREE.Bone())
    bone.name = name
    bone.position.set(...at)
    if (parent) bones[parent]!.add(bone)
  }
  const list = chain.map(([name]) => bones[name]!)
  const position: number[] = [], index: number[] = [], weight: number[] = []
  const add = (x: number, y: number, z: number, bone: string) => { position.push(x, y, z); index.push(list.indexOf(bones[bone]!), 0, 0, 0); weight.push(1, 0, 0, 0) }
  for (let y = 0.86; y < 1.3; y += 0.02) for (let a = 0; a < 360; a += 10) add(TRUNK * Math.cos(a * Math.PI / 180), y, TRUNK * Math.sin(a * Math.PI / 180), y < 1.05 ? 'pelvis' : 'spine_02')
  for (let x = 0.44; x < 0.65; x += 0.01) for (let a = 0; a < 360; a += 30) add(x, 1.35 + 0.03 * Math.cos(a * Math.PI / 180), 0.03 * Math.sin(a * Math.PI / 180), 'lowerarm_l')
  for (let x = 0.66; x < 0.8; x += 0.01) for (let a = 0; a < 360; a += 30) add(x, 1.35 + 0.015 * Math.cos(a * Math.PI / 180), 0.04 * Math.sin(a * Math.PI / 180), 'hand_l')
  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(position, 3))
  geometry.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(index, 4))
  geometry.setAttribute('skinWeight', new THREE.Float32BufferAttribute(weight, 4))
  const body = new THREE.SkinnedMesh(geometry, new THREE.MeshBasicMaterial())
  body.name = 'Body'
  const root = new THREE.Group()
  root.add(bones.pelvis!, body)
  root.updateMatrixWorld(true)
  body.bind(new THREE.Skeleton(list))
  return { root, body, bones }
}

/** Distance of the hand bone from the trunk's axis, in the figure's root space. */
const handOut = (f: ReturnType<typeof figure>) => {
  const p = f.root.worldToLocal(f.bones.hand_l!.getWorldPosition(new THREE.Vector3()))
  return Math.hypot(p.x, p.z)
}

/** Turns the left arm about the shoulder as the pose driver does (rotation in root space). */
const turner = (f: ReturnType<typeof figure>) => (_side: 'Left' | 'Right', axis: THREE.Vector3, angle: number) => {
  const arm = f.bones.upperarm_l!, parent = arm.parent!.getWorldQuaternion(new THREE.Quaternion())
  const world = arm.getWorldQuaternion(new THREE.Quaternion()).premultiply(new THREE.Quaternion().setFromAxisAngle(axis, angle))
  arm.quaternion.copy(parent.invert().multiply(world))
  f.root.updateMatrixWorld(true)
}

describe('trunk clearance', () => {
  it('turns an arm hanging into the trunk out of it, with its thickness', () => {
    const f = figure()
    const shape = trunkShape(f.body, [f.body])!
    // the arm hangs down and 12° inwards: the hand ends inside the trunk
    f.bones.upperarm_l!.quaternion.setFromAxisAngle(new THREE.Vector3(0, 0, 1), -(90 + 12) * Math.PI / 180)
    f.root.updateMatrixWorld(true)
    expect(handOut(f)).toBeLessThan(TRUNK)
    trunkClearer(shape, f.body, f.root).clear(turner(f))
    expect(handOut(f)).toBeGreaterThan(TRUNK + 0.012)
    expect(handOut(f)).toBeLessThan(TRUNK + 0.06)
  })

  it('clears a figure moved after binding with only its world matrices updated, as the pose driver does', () => {
    const f = figure()
    const shape = trunkShape(f.body, [f.body])!
    // placed on the pitch: updateWorldMatrix leaves the body's bindMatrixInverse at the bind place (three updates it in updateMatrixWorld)
    f.root.position.set(4, 0, -2)
    f.bones.upperarm_l!.quaternion.setFromAxisAngle(new THREE.Vector3(0, 0, 1), -(90 + 12) * Math.PI / 180)
    f.root.updateWorldMatrix(true, true)
    const updateMatrixWorld = f.root.updateMatrixWorld.bind(f.root)
    f.root.updateMatrixWorld = () => f.root.updateWorldMatrix(true, true)   // the turn, too, leaves bindMatrixInverse alone
    trunkClearer(shape, f.body, f.root).clear(turner(f))
    f.root.updateMatrixWorld = updateMatrixWorld
    expect(handOut(f)).toBeGreaterThan(TRUNK + 0.012)
  })

  it('leaves an arm clear of the trunk where it is', () => {
    const f = figure()
    const shape = trunkShape(f.body, [f.body])!
    f.bones.upperarm_l!.quaternion.setFromAxisAngle(new THREE.Vector3(0, 0, 1), -60 * Math.PI / 180)
    f.root.updateMatrixWorld(true)
    const before = f.bones.upperarm_l!.quaternion.clone()
    trunkClearer(shape, f.body, f.root).clear(() => { throw new Error('turned') })
    expect(f.bones.upperarm_l!.quaternion.equals(before)).toBe(true)
  })
})
