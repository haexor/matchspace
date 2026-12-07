// Forearm and hand in the trunk, measured on the drawn figure (feature 027 US4; owner 2026-12-07: "die Arme verschwinden noch etwas im
// Oberkörper"). The body model of 026 keeps the parts' capsules apart on the joints; this looks at the mesh the viewer draws.
//
// The trunk is the outer surface of shirt and shorts (and of bare trunk skin) in the rest pose, as a radial profile: per height slice of
// SLICE the middle of its points, and per angle bin around it the furthest point. Only points whose most weighted bone is a trunk bone count
// (sleeves and the shorts' legs move with the limbs), and only below the armpit (above it the shoulder caps of the shirt would count as
// trunk beside the arm). A posed point of forearm or hand is taken back into the rest pose by each trunk bone in turn and measured against
// the profile where that bone is the one that moves the slice: it is inside by the profile's radius minus its own distance from the middle.
import * as THREE from 'three'

/** m: a forearm or hand point this deep in the trunk counts (the shirt's own thickness and the skinning's blur). */
export const ARM_TOLERANCE = 0.005
/** m: height of a slice of the profile. */
export const SLICE = 0.02
/** Angle bins around a slice. */
export const BINS = 24
/** m: the profile ends this far below the shoulder joints (the armpit). */
const BELOW_SHOULDER = 0.08
export const TRUNK_BONES = ['pelvis', 'spine_01', 'spine_02', 'spine_03'] as const
const ARM_BONE = /^(lowerarm|hand|thumb|index|middle|ring|pinky)(?:_\d+)?_([lr])$/

export interface Profile {
  /** Lowest slice's bottom (m, rest y). */
  floor: number
  /** Exact upper boundary (m, rest y); the final slice can extend beyond it. */
  top: number
  /** Per slice: middle (x, z), the trunk bone (index into TRUNK_BONES) that moves most of its points, and per bin the outer radius (NaN: empty). */
  middle: Float64Array
  bone: Int8Array
  radius: Float64Array
}

/** Profile of the trunk from rest points (xyz, y up) and the trunk bone of each (index into TRUNK_BONES). */
export function trunkProfile(points: ArrayLike<number>, bones: ArrayLike<number>, top: number): Profile {
  let floor = Infinity
  for (let i = 0; i < bones.length; i++) if (points[3 * i + 1]! < top) floor = Math.min(floor, points[3 * i + 1]!)
  const slices = Number.isFinite(floor) ? Math.ceil((top - floor) / SLICE) : 0
  const sums = new Float64Array(slices * 3), votes = new Int32Array(slices * TRUNK_BONES.length)
  const slice = (y: number) => Math.min(slices - 1, Math.floor((y - floor) / SLICE))
  for (let i = 0; i < bones.length; i++) {
    const y = points[3 * i + 1]!
    if (y >= top) continue
    const s = slice(y)
    sums[3 * s] += points[3 * i]!; sums[3 * s + 1] += points[3 * i + 2]!; sums[3 * s + 2]++
    votes[s * TRUNK_BONES.length + bones[i]!]!++
  }
  const middle = new Float64Array(slices * 2), bone = new Int8Array(slices).fill(-1), radius = new Float64Array(slices * BINS).fill(NaN)
  for (let s = 0; s < slices; s++) {
    if (!sums[3 * s + 2]) continue
    middle[2 * s] = sums[3 * s]! / sums[3 * s + 2]!; middle[2 * s + 1] = sums[3 * s + 1]! / sums[3 * s + 2]!
    let best = 0
    for (let b = 1; b < TRUNK_BONES.length; b++) if (votes[s * TRUNK_BONES.length + b]! > votes[s * TRUNK_BONES.length + best]!) best = b
    bone[s] = best
  }
  for (let i = 0; i < bones.length; i++) {
    const y = points[3 * i + 1]!
    if (y >= top) continue
    const s = slice(y), dx = points[3 * i]! - middle[2 * s]!, dz = points[3 * i + 2]! - middle[2 * s + 1]!
    const k = s * BINS + binOf(dx, dz), r = Math.hypot(dx, dz)
    if (!(radius[k]! >= r)) radius[k] = r
  }
  return { floor, top, middle, bone, radius }
}

const binOf = (dx: number, dz: number) => Math.min(BINS - 1, Math.floor(((Math.atan2(dz, dx) / (2 * Math.PI)) + 0.5) * BINS))

/** How deep a rest-pose point lies inside the profile (m, > 0 inside), when the slice it falls into is moved by `bone`; null when not. */
export function depthIn(profile: Profile, x: number, y: number, z: number, bone: number): number | null {
  if (y < profile.floor || y >= profile.top) return null
  const s = Math.floor((y - profile.floor) / SLICE)
  if (s < 0 || s >= profile.bone.length || profile.bone[s] !== bone) return null
  const dx = x - profile.middle[2 * s]!, dz = z - profile.middle[2 * s + 1]!
  const r = profile.radius[s * BINS + binOf(dx, dz)]!
  return Number.isNaN(r) ? null : r - Math.hypot(dx, dz)
}

export interface ArmTrunkWorst {
  frame: number
  side: 'l' | 'r'
  part: 'foreArm' | 'hand'
  depth: number
}

export interface ArmTrunkReport {
  tolerance: number
  /** Frames measured, and of them with a forearm or hand point deeper than the tolerance in the trunk. */
  frames: number
  inside: number
  share: number
  /** The deepest frames, deepest first (at most five). */
  worst: ArmTrunkWorst[]
}

type Skinned = THREE.SkinnedMesh

const dominant = (mesh: Skinned, v: number): THREE.Bone | undefined => {
  const index = mesh.geometry.getAttribute('skinIndex'), weight = mesh.geometry.getAttribute('skinWeight')
  let best = 0
  for (let k = 1; k < 4; k++) if (weight.getComponent(v, k) > weight.getComponent(v, best)) best = k
  return mesh.skeleton.bones[index.getComponent(v, best)]
}

/** Profile of the trunk of a figure: `body` its body mesh, `trunk` the meshes whose rest surface makes the trunk (body, shirt, shorts). */
export function profileOf(body: Skinned, trunk: readonly Skinned[]): Profile {
  const points: number[] = [], owners: number[] = [], v = new THREE.Vector3()
  let shoulder = -Infinity
  for (const name of ['upperarm_l', 'upperarm_r']) {
    const bone = body.skeleton.getBoneByName(name)
    const i = bone ? body.skeleton.bones.indexOf(bone) : -1
    // the bone's rest position in the bind space: the inverse of its bind inverse
    if (i >= 0) shoulder = Math.max(shoulder, v.setFromMatrixPosition(body.skeleton.boneInverses[i]!.clone().invert()).y)
  }
  for (const mesh of trunk) {
    const position = mesh.geometry.getAttribute('position')
    for (let i = 0; i < position.count; i++) {
      const b = TRUNK_BONES.indexOf(dominant(mesh, i)?.name as typeof TRUNK_BONES[number])
      if (b < 0) continue
      v.fromBufferAttribute(position, i).applyMatrix4(mesh.bindMatrix)
      points.push(v.x, v.y, v.z); owners.push(b)
    }
  }
  return trunkProfile(points, owners, shoulder - BELOW_SHOULDER)
}

/** Per trunk bone of `body`: the matrix taking a point of `space` (world when null) to the rest pose as that bone alone moves it (the shader
 *  skins a point moved by one bone as mesh.matrixWorld · bindMatrixInverse · bone.matrixWorld · boneInverse). The world matrices are up to
 *  date; bindMatrixInverse is taken as the renderer will: three refreshes it in updateMatrixWorld, not in updateWorldMatrix, so after
 *  the figure moved it may still hold the last drawn place. */
export function restMaps(body: Skinned, out: THREE.Matrix4[], space: THREE.Object3D | null = null): THREE.Matrix4[] {
  bindInverse.copy(body.bindMode === THREE.DetachedBindMode ? body.bindMatrix : body.matrixWorld).invert()
  TRUNK_BONES.forEach((name, b) => {
    const bone = body.skeleton.getBoneByName(name)!, i = body.skeleton.bones.indexOf(bone)
    const m = (out[b] ??= new THREE.Matrix4())
    m.multiplyMatrices(body.matrixWorld, bindInverse).multiply(m4.multiplyMatrices(bone.matrixWorld, body.skeleton.boneInverses[i]!)).invert()
    if (space) m.multiply(space.matrixWorld)
  })
  return out
}
const m4 = new THREE.Matrix4(), bindInverse = new THREE.Matrix4()

/** Measures one figure: `body` its body mesh, `trunk` the meshes whose rest surface makes the trunk (body, shirt, shorts). */
export function armTrunkMeter(body: Skinned, trunk: readonly Skinned[]) {
  const v = new THREE.Vector3()
  const profile = profileOf(body, trunk)
  const arm: number[] = [], sides: Array<'l' | 'r'> = [], parts: Array<'foreArm' | 'hand'> = []
  for (let i = 0; i < body.geometry.getAttribute('position').count; i++) {
    const m = ARM_BONE.exec(dominant(body, i)?.name ?? '')
    if (!m) continue
    arm.push(i); sides.push(m[2] as 'l' | 'r'); parts.push(m[1] === 'lowerarm' ? 'foreArm' : 'hand')
  }
  const toRest: THREE.Matrix4[] = []
  const records: ArmTrunkWorst[] = []
  let frames = 0
  return {
    /** The figure's matrices are up to date for frame `frame`. */
    measure(frame: number): void {
      frames++
      restMaps(body, toRest)
      let worst: ArmTrunkWorst | null = null
      arm.forEach((vertex, k) => {
        body.getVertexPosition(vertex, v).applyMatrix4(body.matrixWorld)
        const x = v.x, y = v.y, z = v.z
        for (let b = 0; b < TRUNK_BONES.length; b++) {
          v.set(x, y, z).applyMatrix4(toRest[b]!)
          const depth = depthIn(profile, v.x, v.y, v.z, b)
          if (depth !== null && depth > ARM_TOLERANCE && (!worst || depth > worst.depth)) worst = { frame, side: sides[k]!, part: parts[k]!, depth }
        }
      })
      if (worst) records.push(worst)
    },
    report(): ArmTrunkReport {
      const worst = [...records].sort((a, b) => b.depth - a.depth).slice(0, 5).map((w) => ({ ...w, depth: Math.round(w.depth * 1e4) / 1e4 }))
      return { tolerance: ARM_TOLERANCE, frames, inside: records.length, share: frames ? records.length / frames : 0, worst }
    },
  }
}
