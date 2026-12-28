// Where a figure's eyes are and where its face points, from its own splats and the bones of the head.
import * as THREE from 'three'
import { BONE_VALUES } from './files'
import type { Level } from './files'

/** Bone of the head in the body model; the jaw and the eyes (22 to 24) move with it. */
const HEAD = 15
const HEAD_BONES = new Set([HEAD, 22, 23, 24])
/** The eyes lie this far (metres) in front of the middle of the head. */
const FORWARD = 0.09

/** Middle of the head in the space of the splats, null when no splat belongs to it. */
export function headCentre(level: Level): THREE.Vector3 | null {
  const sum = new THREE.Vector3()
  let count = 0
  for (let i = 0; i < level.n; i++) {
    if (!HEAD_BONES.has(level.bone[i * 4]!)) continue // the strongest bone comes first
    sum.x += level.position[i * 3]!
    sum.y += level.position[i * 3 + 1]!
    sum.z += level.position[i * 3 + 2]!
    count++
  }
  return count ? sum.divideScalar(count) : null
}

/** Puts `eye` and `facing` for a pose (BONE_VALUES per bone, rows of a 3 x 4 matrix). The body faces +z before it is posed. */
export function eyes(pose: Float32Array, centre: THREE.Vector3, eye: THREE.Vector3, facing: THREE.Vector3): void {
  const m = pose.subarray(HEAD * BONE_VALUES, (HEAD + 1) * BONE_VALUES)
  const { x, y, z } = centre
  facing.set(m[2]!, m[6]!, m[10]!).normalize()
  eye.set(m[0]! * x + m[1]! * y + m[2]! * z + m[3]!, m[4]! * x + m[5]! * y + m[6]! * z + m[7]!, m[8]! * x + m[9]! * y + m[10]! * z + m[11]!)
    .addScaledVector(facing, FORWARD)
}
