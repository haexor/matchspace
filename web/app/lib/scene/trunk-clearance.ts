// Forearm and hand kept out of the drawn trunk (feature 027 US4; owner 2026-12-07: "die Arme verschwinden noch etwas im Oberkörper").
// The scene's body model (026) keeps the arm off the trunk's skin; the shirt is cut wider, so a hanging or swinging forearm passed through
// it. After the arm is posed, its stations (along forearm and hand, each with the arm's thickness there) are measured against the trunk's
// rest profile (arm-trunk.ts); while one lies inside, the whole arm turns about the shoulder just far enough to carry it out along the
// profile's outward direction. The elbow's and the wrist's angles stay; the scene data is not changed.
import * as THREE from 'three'
import { SLICE, TRUNK_BONES, depthIn, profileOf, restMaps } from './arm-trunk'
import type { Profile } from './arm-trunk'

/** m: clearance kept between the arm's surface and the trunk's. */
const GAP = 0.002
/** At most this many turns per arm and frame, and at most MAX_TURN radians in all. */
const TURNS = 5, MAX_TURN = 0.8

/** A station along the arm: between the rest positions of two bones at `share`, `radius` the arm's thickness there (bind space, m). */
export interface Station {
  from: string
  to: string
  share: number
  radius: number
}

export interface TrunkShape {
  profile: Profile
  /** Per side ('l', 'r') the stations from the elbow to the fingers. */
  stations: Record<'l' | 'r', Station[]>
}

type Skinned = THREE.SkinnedMesh

/** Rest position (bind space) of a bone of `body`'s skeleton. */
const restOf = (body: Skinned, name: string): THREE.Vector3 | null => {
  const bone = body.skeleton.getBoneByName(name)
  const i = bone ? body.skeleton.bones.indexOf(bone) : -1
  return i < 0 ? null : new THREE.Vector3().setFromMatrixPosition(body.skeleton.boneInverses[i]!.clone().invert())
}

/** The trunk's profile and the arm's stations of a template: `body` its body mesh, `trunk` the meshes of the trunk's surface. */
export function trunkShape(body: Skinned, trunk: readonly Skinned[]): TrunkShape | null {
  const profile = profileOf(body, trunk)
  if (!profile.bone.length) return null
  const position = body.geometry.getAttribute('position'), index = body.geometry.getAttribute('skinIndex'), weight = body.geometry.getAttribute('skinWeight')
  const owner = (v: number) => {
    let best = 0
    for (let k = 1; k < 4; k++) if (weight.getComponent(v, k) > weight.getComponent(v, best)) best = k
    return body.skeleton.bones[index.getComponent(v, best)]?.name ?? ''
  }
  const stations = { l: [] as Station[], r: [] as Station[] }
  const v = new THREE.Vector3(), d = new THREE.Vector3()
  for (const s of ['l', 'r'] as const) {
    const plan: Array<[string, string, number, RegExp]> = [
      [`upperarm_${s}`, `lowerarm_${s}`, 0.75, /^upperarm_/], [`lowerarm_${s}`, `hand_${s}`, 0, /^(upperarm|lowerarm)_/],
      [`lowerarm_${s}`, `hand_${s}`, 0.2, /^lowerarm_/], [`lowerarm_${s}`, `hand_${s}`, 0.55, /^lowerarm_/], [`lowerarm_${s}`, `hand_${s}`, 0.9, /^(lowerarm|hand)_/],
      [`hand_${s}`, `middle_01_${s}`, 0.5, /^(hand|thumb|index|middle|ring|pinky)/], [`hand_${s}`, `middle_01_${s}`, 1.4, /^(index|middle|ring|pinky)/],
    ]
    for (const [from, to, share, bones] of plan) {
      const a = restOf(body, from), b = restOf(body, to)
      if (!a || !b) continue
      const axis = d.subVectors(b, a), length = axis.length()
      axis.divideScalar(length)
      const at = a.clone().addScaledVector(axis, share * length), distances: number[] = []
      for (let i = 0; i < position.count; i++) {
        if (!bones.test(owner(i)) || !owner(i).endsWith(`_${s}`)) continue
        v.fromBufferAttribute(position, i).applyMatrix4(body.bindMatrix).sub(at)
        const along = v.dot(axis)
        if (Math.abs(along) > 0.015) continue
        distances.push(v.addScaledVector(axis, -along).length())
      }
      if (!distances.length) continue
      distances.sort((x, y) => x - y)
      stations[s].push({ from, to, share, radius: distances[Math.floor(0.6 * (distances.length - 1))]! })
    }
  }
  return { profile, stations }
}

/** Deepest station of one side in the trunk (> GAP), in the space of `root`: the point, the depth and the outward direction. */
interface Deepest { point: THREE.Vector3, depth: number, outward: THREE.Vector3 }

/** Keeps the arms of a posed figure out of its trunk: `body` the figure's body mesh, `root` the space the pose's rotations are given in. */
export function trunkClearer(shape: TrunkShape, body: Skinned, root: THREE.Object3D) {
  const maps: THREE.Matrix4[] = [], back = TRUNK_BONES.map(() => new THREE.Matrix3())
  const bone = (name: string) => body.skeleton.getBoneByName(name)!
  const p = new THREE.Vector3(), q = new THREE.Vector3(), r = new THREE.Vector3()
  const deepest: Deepest = { point: new THREE.Vector3(), depth: 0, outward: new THREE.Vector3() }
  const { profile } = shape

  /** Bone positions in root's space. */
  const at = (name: string, out: THREE.Vector3) => root.worldToLocal(bone(name).getWorldPosition(out))

  function find(s: 'l' | 'r'): Deepest | null {
    deepest.depth = GAP
    let found = false
    for (const st of shape.stations[s]) {
      at(st.from, p).lerp(at(st.to, q), st.share)
      for (let b = 0; b < TRUNK_BONES.length; b++) {
        r.copy(p).applyMatrix4(maps[b]!)
        const inside = depthIn(profile, r.x, r.y, r.z, b)
        if (inside === null || inside + st.radius <= deepest.depth) continue
        const slice = Math.floor((r.y - profile.floor) / SLICE)
        const dx = r.x - profile.middle[2 * slice]!, dz = r.z - profile.middle[2 * slice + 1]!
        const length = Math.hypot(dx, dz)
        if (length < 1e-6) continue
        // outward in the rest pose, back into root's space by the inverse of the rest map's linear part
        deepest.outward.set(dx / length, 0, dz / length).applyMatrix3(back[b]!).normalize()
        deepest.point.copy(p)
        deepest.depth = inside + st.radius
        found = true
      }
    }
    return found ? deepest : null
  }

  return {
    /**
     * Turns each arm out of the trunk. `turn(side, axis, angle)` turns the arm ('Left' or 'Right') about the shoulder by `angle` radians
     * about `axis` (root's space) and brings the figure's matrices up to date. The matrices are up to date when called.
     */
    clear(turn: (side: 'Left' | 'Right', axis: THREE.Vector3, angle: number) => void): void {
      restMaps(body, maps, root)
      maps.forEach((m, b) => back[b]!.setFromMatrix4(m).invert())
      for (const [side, s] of [['Left', 'l'], ['Right', 'r']] as const) {
        let total = 0
        for (let k = 0; k < TURNS && total < MAX_TURN; k++) {
          const d = find(s)
          if (!d) break
          const shoulder = at(`upperarm_${s}`, q)
          r.subVectors(d.point, shoulder)
          const axis = r.cross(d.outward), lever = axis.length()
          if (lever < 1e-4) break
          const angle = Math.min((d.depth + GAP) / lever, MAX_TURN - total)
          turn(side, axis.divideScalar(lever), angle)   // the trunk's bones stay: the maps hold
          total += angle
        }
      }
    },
  }
}
