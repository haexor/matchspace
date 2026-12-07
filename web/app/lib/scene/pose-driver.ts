// Drives a body model from the joint positions of the data (part of web/avatar.js and web/template.ts): the rest pose of the model, the
// fitting of bone lengths to the player, the rotation of each bone per frame and keeping the arms out of the drawn head.
import * as THREE from 'three'
import { clearArm, skullFromPoints } from './head-clearance'
import type { Skull } from './head-clearance'
import { FOREARM_SHARE, handRoll } from './hand-pose'
import { trunkClearer } from './trunk-clearance'
import type { TrunkShape } from './trunk-clearance'

// name in the program -> bone of the model
export const BONE = { Hips: 'pelvis', Spine: 'spine_01', Spine1: 'spine_02', Spine2: 'spine_03', Neck: 'neck_01', Head: 'Head',
  LeftShoulder: 'clavicle_l', LeftArm: 'upperarm_l', LeftForeArm: 'lowerarm_l', LeftHand: 'hand_l',
  RightShoulder: 'clavicle_r', RightArm: 'upperarm_r', RightForeArm: 'lowerarm_r', RightHand: 'hand_r',
  LeftUpLeg: 'thigh_l', LeftLeg: 'calf_l', LeftFoot: 'foot_l', LeftToeBase: 'ball_l',
  RightUpLeg: 'thigh_r', RightLeg: 'calf_r', RightFoot: 'foot_r', RightToeBase: 'ball_r' } as const
export type DrivenBone = keyof typeof BONE
const DRIVEN = Object.keys(BONE) as DrivenBone[]
const PARENT: Record<DrivenBone, DrivenBone | null> = { Hips: null, Spine: 'Hips', Spine1: 'Spine', Spine2: 'Spine1', Neck: 'Spine2', Head: 'Neck',
  LeftShoulder: 'Spine2', LeftArm: 'LeftShoulder', LeftForeArm: 'LeftArm', LeftHand: 'LeftForeArm',
  RightShoulder: 'Spine2', RightArm: 'RightShoulder', RightForeArm: 'RightArm', RightHand: 'RightForeArm',
  LeftUpLeg: 'Hips', LeftLeg: 'LeftUpLeg', LeftFoot: 'LeftLeg', LeftToeBase: 'LeftFoot',
  RightUpLeg: 'Hips', RightLeg: 'RightUpLeg', RightFoot: 'RightLeg', RightToeBase: 'RightFoot' }
const FINGERS = ['index', 'middle', 'ring', 'pinky']
const CURL = [0.35, 0.8, 1.2] // curl of the three finger segments relative to the flat hand (radians, cumulative)
const ARM_RADIUS = { upper: 0.05, fore: 0.04 } // m: thickness of upper arm with sleeve and of forearm and hand, for keeping them out of the head

/** Joint positions of one frame (THREE.Vector3, world coordinates) and joint name -> index into them. */
export type JointIndex = Record<string, number>
export type SetPose = (P: readonly THREE.Vector3[], J: JointIndex) => void

/** A bone of the rest pose: world rotation and position, local position and inverse world rotation. */
export interface RestBone {
  q: THREE.Quaternion
  p: THREE.Vector3
  local: THREE.Vector3
  inverse: THREE.Quaternion
}

export interface AttachOptions {
  /** From measureSkull, or null: the arms are not kept out of the head. */
  skull?: Skull | null
  /** Scale of the head bone for a player k times the size of the model. */
  headScale?: (k: number) => number
  /** From trunkShape of the template, or null: forearms and hands are not kept out of the drawn trunk. */
  trunk?: TrunkShape | null
}

export interface PoseDriver {
  /** Rest pose per driven bone (keys as BONE; looked up with composed names such as `side + 'Arm'`). */
  rest: Record<string, RestBone>
  /** Rest direction of the limbs (`LeftUpLeg`, `LeftLeg`, `LeftArm`, `LeftForeArm`, `LeftFoot` and the right ones). */
  restDir: Record<string, THREE.Vector3>
  shoulderY: number
  shoulderHalf: number
  attach: (model: THREE.Object3D, root: THREE.Object3D, options?: AttachOptions) => { setPose: SetPose }
}

const v1 = new THREE.Vector3(), v2 = new THREE.Vector3(), v3 = new THREE.Vector3(), v4 = new THREE.Vector3()
const REST_DROOP = 18 * Math.PI / 180   // how far the data's shoulder joints hang below the base of the neck at rest (tools/pose_limits.py)
const LIFT = [-12 * Math.PI / 180, 25 * Math.PI / 180] as const   // clavicle lowered / raised at most (as the data's range)
const Y = new THREE.Vector3(0, 1, 0), lifted = new THREE.Quaternion()
const PALM = new THREE.Vector3(0, -1, 0)   // the template's palms face down in its T-pose
const u1 = new THREE.Vector3(), u2 = new THREE.Vector3(), u3 = new THREE.Vector3(), u4 = new THREE.Vector3(), rolled = new THREE.Quaternion()

/** Lift of the clavicle (radians, positive = shoulder raised) from the data's shoulder joint below the neck, against the chest's up. */
export function clavicleLift(neck: THREE.Vector3, shoulder: THREE.Vector3, chestUp: THREE.Vector3): number {
  const d = shoulder.clone().sub(neck).normalize()
  const droop = Math.asin(Math.max(-1, Math.min(1, -d.dot(chestUp))))
  return Math.max(LIFT[0], Math.min(LIFT[1], REST_DROOP - droop))
}
const basis = new THREE.Matrix4(), q1 = new THREE.Quaternion()
const FORWARD = new THREE.Vector3(0, 0, 1), BACK = new THREE.Vector3(0, 0, -1)

/** Rotation that puts the model axes (x left, y up, z forward) onto a body part. keep: 'left' or 'up' stays exact. */
export function frame(left: THREE.Vector3, up: THREE.Vector3, keep: 'left' | 'up', out: THREE.Quaternion): THREE.Quaternion {
  if (keep === 'left') {
    v1.copy(left).normalize()
    v2.copy(up).addScaledVector(v1, -up.dot(v1)).normalize()
  } else {
    v2.copy(up).normalize()
    v1.copy(left).addScaledVector(v2, -left.dot(v2)).normalize()
  }
  v3.crossVectors(v1, v2)
  return out.setFromRotationMatrix(basis.makeBasis(v1, v2, v3))
}

/** out = shortest rotation that takes the co-rotated rest direction to target, after the rotation of the predecessor. */
function swing(parentDelta: THREE.Quaternion, restDir: THREE.Vector3, target: THREE.Vector3, out: THREE.Quaternion): THREE.Quaternion {
  v1.copy(restDir).applyQuaternion(parentDelta)
  return out.setFromUnitVectors(v1, target).multiply(parentDelta)
}

/** No overstretched elbow (joint-ranges.json elbow.extension): of the forearm's direction `fore`, the part bending it behind the line of
 *  the upper arm `upper` (against the upper arm's front, the model's forward axis turned by `arm`) is dropped. A nearly straight arm's
 *  bend is too small for twist() to turn the upper arm to it, so the data's slight bend the other way would show. */
export function straightElbow(arm: THREE.Quaternion, upper: THREE.Vector3, fore: THREE.Vector3): void {
  e1.copy(FORWARD).applyQuaternion(arm)
  e1.addScaledVector(upper, -e1.dot(upper))
  if (e1.lengthSq() < 1e-12) return
  e1.normalize()
  const back = fore.dot(e1)
  if (back < 0) fore.addScaledVector(e1, -back).normalize()
}
const e1 = new THREE.Vector3()

/** Rotates delta about axis until the model axis ref points in the direction bend (bend plane of knee or elbow). */
function twist(delta: THREE.Quaternion, axis: THREE.Vector3, ref: THREE.Vector3, joint: THREE.Vector3, a: THREE.Vector3, b: THREE.Vector3): void {
  v2.addVectors(a, b).multiplyScalar(0.5).subVectors(joint, v2) // where the joint sticks out of the straight line
  v2.addScaledVector(axis, -v2.dot(axis))
  const bend = v2.length()
  if (bend < 0.02) return
  v2.divideScalar(bend)
  v1.copy(ref).applyQuaternion(delta)
  v1.addScaledVector(axis, -v1.dot(axis)).normalize()
  const angle = Math.atan2(v3.crossVectors(v1, v2).dot(axis), v1.dot(v2))
  const w = Math.min(1, (bend - 0.02) / 0.06)
  delta.premultiply(q1.setFromAxisAngle(axis, angle * w * w * (3 - 2 * w)))
}

/** Skull and hair of the model as an ellipsoid in the space of the head bone (head-clearance.ts), from the points that belong to the head. */
export function measureSkull(template: THREE.Object3D, body: THREE.SkinnedMesh, hairs: readonly THREE.Mesh[]): Skull | null {
  template.updateMatrixWorld(true)
  const head = template.getObjectByName(BONE.Head)!, points: THREE.Vector3[] = [], p = new THREE.Vector3()
  const add = (mesh: THREE.Mesh, keep: (i: number) => boolean) => {
    const position = mesh.geometry.attributes.position
    for (let i = 0; i < position.count; i++) if (keep(i)) points.push(head.worldToLocal(p.fromBufferAttribute(position, i).applyMatrix4(mesh.matrixWorld).clone()))
  }
  const index = body.geometry.attributes.skinIndex, weight = body.geometry.attributes.skinWeight
  const headBone = body.skeleton.bones.indexOf(body.skeleton.getBoneByName(BONE.Head)!)
  add(body, (i) => { let best = 0; for (let k = 1; k < 4; k++) if (weight.getComponent(i, k) > weight.getComponent(i, best)) best = k; return index.getComponent(i, best) === headBone })
  for (const h of hairs) add(h, () => true)
  return skullFromPoints(points)
}

/** Relaxed hands: fingers slightly bent instead of stretched as in the rest pose (changes the rest pose of `template`). */
export function curlFingers(template: THREE.Object3D): void {
  for (const s of ['l', 'r']) {
    const at = (name: string) => template.getObjectByName(`${name}_${s}`)!.getWorldPosition(new THREE.Vector3())
    const hand = at('hand'), palm = new THREE.Vector3().crossVectors(at('index_01').sub(hand), at('pinky_01').sub(hand)).normalize()
    if (palm.dot(new THREE.Vector3(-Math.sign(hand.x), -1, 0)) < 0) palm.negate() // palm faces the body
    for (const finger of FINGERS) {
      const joints = [1, 2, 3].map((i) => template.getObjectByName(`${finger}_0${i}_${s}`)).filter((b): b is THREE.Object3D => Boolean(b))
      if (joints.length < 3) continue
      const along = joints[1]!.getWorldPosition(new THREE.Vector3()).sub(joints[0]!.getWorldPosition(new THREE.Vector3())).normalize()
      const bend = new THREE.Vector3().crossVectors(along, palm).normalize()
      let parentWorld = joints[0]!.parent!.getWorldQuaternion(new THREE.Quaternion())
      const restWorld = joints.map((b) => b.getWorldQuaternion(new THREE.Quaternion()))
      joints.forEach((bone, i) => {
        const world = new THREE.Quaternion().setFromAxisAngle(bend, CURL[i]!).multiply(restWorld[i]!)
        bone.quaternion.copy(parentWorld).invert().multiply(world)
        parentWorld = world
      })
    }
  }
  template.updateMatrixWorld(true)
}

/**
 * Rest pose of `template` (its bones named as BONE) and the driver of a copy of it. attach(model, root, { skull, headScale }): `model` is a
 * SkeletonUtils.clone of the template inside `root`; `skull` from measureSkull or null; `headScale(k)` the scale of the head bone for a player
 * k times the size of the model. Returns { setPose(P, J) }: P joint positions (THREE.Vector3, world coordinates), J name -> index.
 */
export function poseDriver(template: THREE.Object3D): PoseDriver {
  const rest: Record<string, RestBone> = {}
  for (const name of DRIVEN) {
    const bone = template.getObjectByName(BONE[name])!
    const q = bone.getWorldQuaternion(new THREE.Quaternion())
    rest[name] = { q, p: bone.getWorldPosition(new THREE.Vector3()), local: bone.position.clone(), inverse: q.clone().invert() }
  }
  const hipsParent = template.getObjectByName(BONE.Hips)!.parent!
  const hipsParentQ = hipsParent.getWorldQuaternion(new THREE.Quaternion())
  const hipsParentInverse = hipsParent.matrixWorld.clone().invert()
  const dir = (a: string, b: string) => rest[b]!.p.clone().sub(rest[a]!.p).normalize()
  const restDir: Record<string, THREE.Vector3> = {}
  for (const side of ['Left', 'Right']) {
    restDir[side + 'UpLeg'] = dir(side + 'UpLeg', side + 'Leg')
    restDir[side + 'Leg'] = dir(side + 'Leg', side + 'Foot')
    restDir[side + 'Arm'] = dir(side + 'Arm', side + 'ForeArm')
    restDir[side + 'ForeArm'] = dir(side + 'ForeArm', side + 'Hand')
    restDir[side + 'Foot'] = dir(side + 'Foot', side + 'ToeBase').setY(0).normalize()
  }
  const R = (name: DrivenBone) => rest[name]!
  const restLeg = R('LeftLeg').p.distanceTo(R('LeftUpLeg').p) + R('LeftFoot').p.distanceTo(R('LeftLeg').p)
  const hipMid = R('LeftUpLeg').p.clone().add(R('RightUpLeg').p).multiplyScalar(0.5)
  const hipDrop = hipMid.clone().sub(R('Hips').p) // from the pelvis bone to the middle of the hip joints
  const shoulderY = (R('LeftArm').p.y + R('RightArm').p.y) / 2, shoulderHalf = Math.abs(R('LeftArm').p.x - R('RightArm').p.x) / 2
  // The "neck" point of the data lies above the shoulder line (shoulders slope by about 18°); the neck bone of the model is a bit higher still.
  const neckLift = R('Neck').p.y - (shoulderY + 0.31 * shoulderHalf)
  const restSpine = R('Neck').p.y - R('Hips').p.y

  return {
    rest, restDir, shoulderY, shoulderHalf,
    attach(model, root, { skull = null, headScale = () => 1, trunk = null } = {}) {
      const bones: Record<string, THREE.Object3D> = {}
      for (const name of DRIVEN) bones[name] = model.getObjectByName(BONE[name])!
      const delta: Record<string, THREE.Quaternion> = Object.fromEntries(DRIVEN.map((n) => [n, new THREE.Quaternion()]))
      const world: Record<string, THREE.Quaternion> = Object.fromEntries(DRIVEN.map((n) => [n, new THREE.Quaternion()]))
      const hipsQ = new THREE.Quaternion(), chestQ = new THREE.Quaternion(), headQ = new THREE.Quaternion()
      const left = new THREE.Vector3(), up = new THREE.Vector3(), target = new THREE.Vector3(), origin = new THREE.Vector3()
      let k = 1, fitted = false

      // Once per player: set size and bone lengths of the model to those of the player.
      function fit(P: readonly THREE.Vector3[], J: JointIndex) {
        const len = (a: string, b: string) => P[J[a]!]!.distanceTo(P[J[b]!]!)
        const thighLength = len('lHip', 'lKnee'), shank = len('lKnee', 'lAnkle')
        k = (thighLength + shank) / restLeg
        root.scale.setScalar(k)
        bones.Head!.scale.setScalar(headScale(k))
        const half = len('lHip', 'rHip') / 2, shoulder = Math.min(shoulderHalf + 0.03, Math.max(shoulderHalf - 0.03, len('lShoulder', 'rShoulder') / 2 / k))
        for (const [side, sign] of [['Left', 1], ['Right', -1]] as const) {
          v1.subVectors(rest[side + 'UpLeg']!.p, R('Hips').p).setX(sign * half / k)
          bones[side + 'UpLeg']!.position.copy(v1).applyQuaternion(R('Hips').inverse)
          v1.subVectors(rest[side + 'Arm']!.p, rest[side + 'Shoulder']!.p)
          v1.x += sign * shoulder - rest[side + 'Arm']!.p.x
          bones[side + 'Arm']!.position.copy(v1).applyQuaternion(rest[side + 'Shoulder']!.inverse)
          bones[side + 'Leg']!.position.copy(rest[side + 'Leg']!.local).setLength(thighLength / k)
          bones[side + 'Foot']!.position.copy(rest[side + 'Foot']!.local).setLength(shank / k)
          bones[side + 'ForeArm']!.position.copy(rest[side + 'ForeArm']!.local).setLength(len('lShoulder', 'lElbow') / k)
          bones[side + 'Hand']!.position.copy(rest[side + 'Hand']!.local).setLength(len('lElbow', 'lWrist') / k)
        }
        // Spine: from the pelvis bone to the neck bone
        const spine = (len('pelvis', 'neck') / k + hipDrop.y + neckLift) / restSpine
        for (const n of ['Spine', 'Spine1', 'Spine2', 'Neck'] as const) bones[n]!.position.copy(R(n).local).multiplyScalar(spine)
        fitted = true
      }

      const at = (P: readonly THREE.Vector3[], J: JointIndex, name: string) => P[J[name]!]!
      const hipLine = new THREE.Vector3()

      /** Hand and forearm turned about the forearm to the relaxed hand of hand-pose.ts (after the forearm's swing; the hand copies it). */
      function turnHand(side: string, shoulder: THREE.Vector3, elbow: THREE.Vector3, wrist: THREE.Vector3) {
        u1.subVectors(elbow, shoulder).normalize()
        u2.subVectors(wrist, elbow).normalize()
        u3.copy(PALM).applyQuaternion(delta[side + 'ForeArm']!)
        const roll = handRoll(side === 'Left' ? 1 : -1, u1, u2, hipLine, u3)
        delta[side + 'Hand']!.copy(delta[side + 'ForeArm']!).premultiply(rolled.setFromAxisAngle(u2, roll))
        delta[side + 'ForeArm']!.premultiply(rolled.setFromAxisAngle(u4.copy(u2), roll * FOREARM_SHARE))
      }

      /** P: joint positions (THREE.Vector3, world coordinates), J: name -> index. */
      function setPose(P: readonly THREE.Vector3[], J: JointIndex) {
        if (!fitted) fit(P, J)
        hipLine.subVectors(at(P, J, 'lHip'), at(P, J, 'rHip'))
        up.subVectors(at(P, J, 'neck'), at(P, J, 'pelvis'))
        frame(left.subVectors(at(P, J, 'lHip'), at(P, J, 'rHip')), up, 'left', hipsQ)
        // chest along the shoulder line: a dropped or raised shoulder tilts the chest against the pelvis, the spine bends between them
        frame(left.subVectors(at(P, J, 'lShoulder'), at(P, J, 'rShoulder')), up, 'left', chestQ)
        up.subVectors(at(P, J, 'head'), at(P, J, 'neck'))
        target.subVectors(at(P, J, 'nose'), at(P, J, 'head'))
        frame(left.crossVectors(up, target), up, 'up', headQ)

        delta.Hips!.copy(hipsQ)
        delta.Spine!.copy(hipsQ).slerp(chestQ, 1 / 3)
        delta.Spine1!.copy(hipsQ).slerp(chestQ, 2 / 3)
        delta.Spine2!.copy(chestQ)
        delta.Neck!.copy(chestQ).slerp(headQ, 0.5)
        delta.Head!.copy(headQ)
        for (const [side, s] of [['Left', 'l'], ['Right', 'r']]) {
          const hip = at(P, J, s + 'Hip'), knee = at(P, J, s + 'Knee'), ankle = at(P, J, s + 'Ankle')
          target.subVectors(knee, hip).normalize()
          swing(hipsQ, restDir[side + 'UpLeg']!, target, delta[side + 'UpLeg']!)
          twist(delta[side + 'UpLeg']!, v4.copy(target), FORWARD, knee, hip, ankle)
          target.subVectors(ankle, knee).normalize()
          swing(delta[side + 'UpLeg']!, restDir[side + 'Leg']!, target, delta[side + 'Leg']!)
          target.subVectors(at(P, J, s + 'Toe'), at(P, J, s + 'Heel')).normalize()
          swing(delta[side + 'Leg']!, restDir[side + 'Foot']!, target, delta[side + 'Foot']!)
          delta[side + 'ToeBase']!.copy(delta[side + 'Foot']!)

          const shoulder = at(P, J, s + 'Shoulder'), elbow = at(P, J, s + 'Elbow'), wrist = at(P, J, s + 'Wrist')
          // clavicle raised or lowered about the chest's forward axis as the data's shoulder joint (a shrug lifts the arm's root)
          const lift = clavicleLift(at(P, J, 'neck'), shoulder, v4.copy(Y).applyQuaternion(chestQ))
          delta[side + 'Shoulder']!.copy(chestQ).multiply(lifted.setFromAxisAngle(FORWARD, side === 'Left' ? lift : -lift))
          target.subVectors(elbow, shoulder).normalize()
          swing(delta[side + 'Shoulder']!, restDir[side + 'Arm']!, target, delta[side + 'Arm']!)
          twist(delta[side + 'Arm']!, v4.copy(target), BACK, elbow, shoulder, wrist)
          target.subVectors(wrist, elbow).normalize()
          straightElbow(delta[side + 'Arm']!, v4.subVectors(elbow, shoulder).normalize(), target)
          swing(delta[side + 'Arm']!, restDir[side + 'ForeArm']!, target, delta[side + 'ForeArm']!)
          turnHand(side, shoulder, elbow, v3.copy(elbow).addScaledVector(target, wrist.distanceTo(elbow)))
        }
        for (const name of DRIVEN) {
          world[name]!.multiplyQuaternions(delta[name]!, R(name).q)
          const parent = PARENT[name]
          bones[name]!.quaternion.copy(parent ? world[parent]! : hipsParentQ).invert().multiply(world[name]!)
        }
        // Set the pelvis so that the hip joints of the model lie on those of the player
        origin.addVectors(at(P, J, 'lHip'), at(P, J, 'rHip')).multiplyScalar(0.5)
        origin.sub(v1.copy(hipDrop).multiplyScalar(k).applyQuaternion(delta.Hips!))
        bones.Hips!.position.copy(origin).divideScalar(k).applyMatrix4(hipsParentInverse)
        if (clearer) {
          root.updateWorldMatrix(true, true)
          clearer.clear(turnArm)
        }
        if (skull) clearHead(skull)
      }

      // Forearms and hands out of the trunk as shirt and shorts draw it (trunk-clearance.ts): the arm turns about the shoulder.
      const body = model.getObjectByName('Body') as THREE.SkinnedMesh | undefined
      const clearer = trunk && body?.isSkinnedMesh ? trunkClearer(trunk, body, root) : null
      function turnArm(side: 'Left' | 'Right', axis: THREE.Vector3, angle: number) {
        lifted.setFromAxisAngle(axis, angle)
        for (const name of [side + 'Arm', side + 'ForeArm', side + 'Hand'] as DrivenBone[]) {
          delta[name]!.premultiply(lifted)
          world[name]!.multiplyQuaternions(delta[name]!, R(name).q)
          bones[name]!.quaternion.copy(world[PARENT[name]!]!).invert().multiply(world[name]!)
        }
        root.updateWorldMatrix(true, true)
      }

      // Arms out of the head as drawn (the pose data only knows the middle of the ears): positions in the space of the data (root without its own
      // placement, times k), the skull in the space of the head bone.
      const head = bones.Head!
      const toHead = (q: THREE.Vector3) => head.worldToLocal(root.localToWorld(q.clone().divideScalar(k)))
      const fromHead = (q: THREE.Vector3) => root.worldToLocal(head.localToWorld(q.clone())).multiplyScalar(k)
      const atBone = (bone: THREE.Object3D) => root.worldToLocal(bone.getWorldPosition(new THREE.Vector3())).multiplyScalar(k)
      function clearHead(skull: Skull) {
        root.updateWorldMatrix(true, true)
        const perMetre = toHead(v1.set(1, 0, 0)).distanceTo(toHead(v2.set(0, 0, 0)))
        for (const side of ['Left', 'Right']) {
          const arm = { shoulder: atBone(bones[side + 'Arm']!), elbow: atBone(bones[side + 'ForeArm']!), wrist: atBone(bones[side + 'Hand']!) }
          const fixed = clearArm(arm, skull, { upper: ARM_RADIUS.upper * perMetre, fore: ARM_RADIUS.fore * perMetre }, toHead, fromHead)
          if (!fixed) continue
          target.subVectors(fixed.elbow, arm.shoulder).normalize()
          swing(delta[side + 'Shoulder']!, restDir[side + 'Arm']!, target, delta[side + 'Arm']!)
          twist(delta[side + 'Arm']!, v4.copy(target), BACK, fixed.elbow, arm.shoulder, fixed.wrist)
          target.subVectors(fixed.wrist, fixed.elbow).normalize()
          straightElbow(delta[side + 'Arm']!, v4.subVectors(fixed.elbow, arm.shoulder).normalize(), target)
          swing(delta[side + 'Arm']!, restDir[side + 'ForeArm']!, target, delta[side + 'ForeArm']!)
          turnHand(side, arm.shoulder, fixed.elbow, v3.copy(fixed.elbow).addScaledVector(target, fixed.wrist.distanceTo(fixed.elbow)))
          for (const name of [side + 'Arm', side + 'ForeArm', side + 'Hand'] as DrivenBone[]) {
            world[name]!.multiplyQuaternions(delta[name]!, R(name).q)
            bones[name]!.quaternion.copy(world[PARENT[name]!]!).invert().multiply(world[name]!)
          }
          root.updateWorldMatrix(true, true)
        }
      }
      return { setPose }
    },
  }
}
