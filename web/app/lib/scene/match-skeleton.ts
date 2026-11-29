// Stick skeletons: one cylinder per bone and one sphere per joint, all players in two instanced meshes.
import * as THREE from 'three'
import type { Track } from './track'

export interface Skeletons {
  /** Writes the bones and joints of player `slot` from `joints` (positions in Three coordinates), or hides them. */
  draw: (slot: number, joints: THREE.Vector3[], visible: boolean) => void
  /** Uploads what `draw` wrote; call once per frame after all players. */
  commit: () => void
  dispose: () => void
}

const SKIN = 0xd9a37e
const BOOT = 0x151515
const SHORTS_SHADE = 0.4

function partColor(shirtColor: string, part: string): THREE.Color {
  const shirt = new THREE.Color(shirtColor)
  if (part === 'shirt' || part === 'sock') return shirt
  if (part === 'shorts') return shirt.multiplyScalar(SHORTS_SHADE)
  if (part === 'boot') return new THREE.Color(BOOT)
  return new THREE.Color(SKIN)
}

/** The skeleton meshes of a scene, or null when it has no poses. */
export function createSkeletons(scene: THREE.Scene, track: Track): Skeletons | null {
  if (!track.poses) return null
  const { bones, joints } = track
  const players = track.playerSlots.size
  const material = () => new THREE.MeshStandardMaterial({ roughness: 0.8 })
  const boneMesh = new THREE.InstancedMesh(new THREE.CylinderGeometry(1, 1, 1, 10, 1), material(), players * bones.length)
  const jointMesh = new THREE.InstancedMesh(new THREE.SphereGeometry(1, 12, 8), material(), players * joints.length)
  for (const [entityIndex, slot] of track.playerSlots) {
    const entity = track.entities[entityIndex]
    if (entity.kind !== 'player') continue
    const shirt = track.meta.teams[entity.team].color
    bones.forEach((b, i) => boneMesh.setColorAt(slot * bones.length + i, partColor(shirt, b.part)))
    joints.forEach((j, i) => jointMesh.setColorAt(slot * joints.length + i, partColor(shirt, j.part)))
  }
  for (const mesh of [boneMesh, jointMesh]) {
    mesh.frustumCulled = false
    mesh.castShadow = true
    mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage)
    scene.add(mesh)
  }

  const zero = new THREE.Matrix4().makeScale(0, 0, 0)
  const up = new THREE.Vector3(0, 1, 0)
  const matrix = new THREE.Matrix4()
  const quat = new THREE.Quaternion()
  const scale = new THREE.Vector3()
  const mid = new THREE.Vector3()
  const dir = new THREE.Vector3()

  return {
    draw(slot, positions, visible) {
      for (let i = 0; i < bones.length; i++) {
        const index = slot * bones.length + i
        if (!visible) {
          boneMesh.setMatrixAt(index, zero)
          continue
        }
        const bone = bones[i]
        const a = positions[bone.from]
        const b = positions[bone.to]
        const len = dir.subVectors(b, a).length()
        if (len < 1e-4) {
          boneMesh.setMatrixAt(index, zero)
          continue
        }
        quat.setFromUnitVectors(up, dir.divideScalar(len))
        mid.addVectors(a, b).multiplyScalar(0.5)
        boneMesh.setMatrixAt(index, matrix.compose(mid, quat, scale.set(bone.radius, len, bone.radius)))
      }
      for (let j = 0; j < joints.length; j++) {
        if (!visible) {
          jointMesh.setMatrixAt(slot * joints.length + j, zero)
          continue
        }
        const r = joints[j].radius
        jointMesh.setMatrixAt(slot * joints.length + j, matrix.compose(positions[j], quat.identity(), scale.set(r, r, r)))
      }
    },
    commit() {
      boneMesh.instanceMatrix.needsUpdate = true
      jointMesh.instanceMatrix.needsUpdate = true
    },
    dispose() {
      for (const mesh of [boneMesh, jointMesh]) {
        mesh.removeFromParent()
        mesh.geometry.dispose()
        if (!Array.isArray(mesh.material)) mesh.material.dispose()
        mesh.dispose()
      }
    },
  }
}
