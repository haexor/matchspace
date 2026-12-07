// The rule `jointRange` of the figure check (feature 027 US4, contracts/viewer.md): poses of the drawn figure outside the joint range table
// (joint-ranges.json, the same file tools/joint_ranges.py reads). The joints of the scene data are measured with joint-angles.ts as the
// build measures them (`scope` "scene"); forearm, wrist and the elbow's overstretch only exist on the figure and are read from its bones
// (`scope` "viewer", hand-pose.ts angles).
import * as THREE from 'three'
import table from './joint-ranges.json'
import { jointAngles } from './joint-angles'
import type { JointIndex } from './body-model'
import { forearmTurn, wristAngles } from './hand-pose'

export interface RangeEntry {
  joint: string
  direction: string
  max: number | null
  scope: string
  by?: { angle: string, points: number[][] }
}
const ENTRIES = table.joints as RangeEntry[]
export const RANGE_TOLERANCE: number = table.tolerance
const SIDED = new Set(['ankle', 'knee', 'hip', 'shoulder', 'elbow', 'forearm', 'wrist'])

/** Limit (degrees) of an entry for one pose; `by` entries interpolate on another angle of the same side and hold their end values. */
export function limitOf(entry: RangeEntry, angles: Record<string, number>, side: string | null): number {
  if (!entry.by) return entry.max!
  const x = angles[entry.by.angle + (side ? `.${side}` : '')]
  if (x === undefined || Number.isNaN(x)) return NaN
  const pts = entry.by.points
  if (x <= pts[0]![0]!) return pts[0]![1]!
  for (let i = 1; i < pts.length; i++) {
    const [x1, y1] = pts[i]! as [number, number], [x0, y0] = pts[i - 1]! as [number, number]
    if (x <= x1) return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
  }
  return pts[pts.length - 1]![1]!
}

/** Degrees beyond the limit per key of `angles` for the entries of one scope (negative inside, NaN undefined, missing keys left out). */
export function excessOf(angles: Record<string, number>, scope: 'scene' | 'viewer'): Record<string, number> {
  const out: Record<string, number> = {}
  for (const entry of ENTRIES) {
    if (entry.scope !== scope) continue
    for (const side of SIDED.has(entry.joint) ? ['l', 'r'] : [null]) {
      const key = `${entry.joint}.${entry.direction}` + (side ? `.${side}` : '')
      if (key in angles) out[key] = angles[key]! - limitOf(entry, angles, side)
    }
  }
  return out
}

const DEG = Math.PI / 180

/** Arm of the figure in one frame: directions in one right-handed frame. `forePalm` and `foreThumb` are the forearm bone's palm normal
 *  and thumb direction, `palm` and `hand` the hand bone's palm normal and long axis, `front` the upper arm's front. */
export interface FigureArm {
  upper: THREE.Vector3
  fore: THREE.Vector3
  front: THREE.Vector3
  forePalm: THREE.Vector3
  foreThumb: THREE.Vector3
  palm: THREE.Vector3
  hand: THREE.Vector3
}

/** Angles of the figure's arm (keys as the table's `viewer` entries, side `s`). */
export function armAngles(s: 'l' | 'r', arm: FigureArm, left: THREE.Vector3): Record<string, number> {
  const sign = s === 'l' ? 1 : -1
  const turn = forearmTurn(sign, arm.upper, arm.fore, left, arm.palm)
  const wrist = wristAngles(arm.fore, arm.forePalm, arm.foreThumb, arm.hand)
  // overstretch: how far the forearm bends behind the upper arm's line, in the plane of the upper arm and its front
  const front = arm.front.clone().addScaledVector(arm.upper, -arm.front.dot(arm.upper)).normalize()
  const behind = Math.atan2(-arm.fore.dot(front), arm.fore.dot(arm.upper)) / DEG
  return {
    [`elbow.extension.${s}`]: Math.max(behind, 0),
    [`forearm.pronation.${s}`]: Math.max(turn, 0), [`forearm.supination.${s}`]: Math.max(-turn, 0),
    [`wrist.flexion.${s}`]: Math.max(wrist.flexion, 0), [`wrist.extension.${s}`]: Math.max(-wrist.flexion, 0),
    [`wrist.radialDeviation.${s}`]: Math.max(wrist.radial, 0), [`wrist.ulnarDeviation.${s}`]: Math.max(-wrist.radial, 0),
  }
}

export interface JointRangeWorst {
  joint: string
  direction: string
  side: 'l' | 'r' | null
  excess: number
  frame: number
}

interface JointRangeMaximum extends JointRangeWorst {
  rawExcess: number
}

export interface JointRangeReport {
  tolerance: number
  /** Frames measured, and of them with any angle beyond its limit by more than the tolerance. */
  frames: number
  violating: number
  share: number
  /** The largest excesses (one per joint, direction and side, largest first, at most five). */
  worst: JointRangeWorst[]
}

/** Collects the rule over the frames of one figure. */
export function jointRangeCollector() {
  let frames = 0, violating = 0
  const worst = new Map<string, JointRangeMaximum>()
  return {
    /** The excesses of one frame (excessOf of both scopes). */
    add(frame: number, excess: Record<string, number>): void {
      frames++
      let over = false
      for (const [key, e] of Object.entries(excess)) {
        if (!(e > RANGE_TOLERANCE)) continue
        over = true
        const [joint, direction, side] = key.split('.') as [string, string, 'l' | 'r' | undefined]
        const known = worst.get(key)
        if (!known || e > known.rawExcess) worst.set(key, { joint, direction, side: side ?? null, rawExcess: e, excess: Math.round(e * 10) / 10, frame })
      }
      if (over) violating++
    },
    report(): JointRangeReport {
      return { tolerance: RANGE_TOLERANCE, frames, violating, share: frames ? violating / frames : 0,
        worst: [...worst.values()].sort((a, b) => b.rawExcess - a.rawExcess).slice(0, 5).map((entry) => ({
          joint: entry.joint, direction: entry.direction, side: entry.side, excess: entry.excess, frame: entry.frame,
        })) }
    },
  }
}

const AXIS = { Left: new THREE.Vector3(1, 0, 0), Right: new THREE.Vector3(-1, 0, 0) }  // the hands' long axes in the template's T-pose
const PALM = new THREE.Vector3(0, -1, 0), THUMB = new THREE.Vector3(0, 0, 1), FRONT = new THREE.Vector3(0, 0, 1)

/** The rule on one figure: `root` its root (in the rest pose when called), bones named as the template's. */
export function jointRangeMeter(root: THREE.Object3D) {
  const bone = (name: string) => root.getObjectByName(name)!
  const rootQ = new THREE.Quaternion()
  const relative = (b: THREE.Object3D, out: THREE.Quaternion) => out.copy(root.getWorldQuaternion(rootQ).invert()).multiply(b.getWorldQuaternion(new THREE.Quaternion()))
  const sides = (['Left', 'Right'] as const).map((side) => {
    const s = side === 'Left' ? 'l' : 'r'
    const bones = { upper: bone(`upperarm_${s}`), fore: bone(`lowerarm_${s}`), hand: bone(`hand_${s}`) }
    const rest = { upper: relative(bones.upper, new THREE.Quaternion()).invert(), fore: relative(bones.fore, new THREE.Quaternion()).invert(),
      hand: relative(bones.hand, new THREE.Quaternion()).invert() }
    return { side, s, bones, rest }
  })
  const thigh = { l: bone('thigh_l'), r: bone('thigh_r') }
  const collector = jointRangeCollector()
  const at = (b: THREE.Object3D) => root.worldToLocal(b.getWorldPosition(new THREE.Vector3()))
  const q = new THREE.Quaternion()
  const turned = (b: THREE.Object3D, rest: THREE.Quaternion, v: THREE.Vector3) => v.clone().applyQuaternion(relative(b, q).multiply(rest))
  return {
    /** One frame: `P`, `J` the joints the figure was just posed with; its matrices are up to date. */
    measure(frame: number, P: readonly THREE.Vector3[], J: JointIndex): void {
      const flat = new Float32Array(Object.keys(J).length * 3)
      for (const i of Object.values(J)) { const p = P[i]!; flat[3 * i] = p.x; flat[3 * i + 1] = p.y; flat[3 * i + 2] = p.z }
      const excess = excessOf(jointAngles(flat, J), 'scene')
      const left = at(thigh.l).sub(at(thigh.r))
      for (const { side, s, bones, rest } of sides) {
        const shoulder = at(bones.upper), elbow = at(bones.fore), wrist = at(bones.hand)
        const arm: FigureArm = {
          upper: elbow.clone().sub(shoulder).normalize(), fore: wrist.clone().sub(elbow).normalize(),
          front: turned(bones.upper, rest.upper, FRONT), forePalm: turned(bones.fore, rest.fore, PALM), foreThumb: turned(bones.fore, rest.fore, THUMB),
          palm: turned(bones.hand, rest.hand, PALM), hand: turned(bones.hand, rest.hand, AXIS[side]),
        }
        Object.assign(excess, excessOf(armAngles(s as 'l' | 'r', arm, left), 'viewer'))
      }
      collector.add(frame, excess)
    },
    report: collector.report,
  }
}
