// Joint angles of the 20-joint skeleton (feature 027, specs/027-natural-body/research.md R3, contracts/joint-ranges.md). The same formulas
// as tools/joint_angles.py; tests/fixtures/joint-angles.json keeps both within 0.1°.
//
// Keys are "joint.direction.side" ("ankle.dorsiflexion.l") or "joint.direction" for spine and neck, in degrees, each the positive part
// of its signed angle. NaN where undefined: the hip's turn needs the knee bent at least BENT degrees, the foot's turn the foot across the
// shank, not folded along it (it is read at every knee bend: against the hips' forward plane up to PLANE_FROM, the knee's own plane from
// PLANE_FULL, blended between; feature 028 R1), the shoulder's turn the elbow; the shoulder's sagittal, frontal and horizontal angles need the arm near their plane; missing joints give NaN.
// Frames: trunk (up = pelvis → neck, left = the hip line square to up, forward = left × up) and chest (left = the shoulder line square to
// the trunk's up, forward = left × up). Axes of the data: x forward, y left, z up; the formulas only use the body's own frames.

import type { JointIndex } from './body-model'

export const BENT = 20
const ARM_PLANE = 0.7
const FOOT_ACROSS = 0.5
const PLANE_FROM = 10
const PLANE_FULL = 30
const DEG = 180 / Math.PI

type V = [number, number, number]

const sub = (a: V, b: V): V => [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
const add = (a: V, b: V): V => [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
const mul = (a: V, s: number): V => [a[0] * s, a[1] * s, a[2] * s]
const dot = (a: V, b: V): number => a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
const cross = (a: V, b: V): V => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
const unit = (a: V): V => mul(a, 1 / Math.hypot(a[0], a[1], a[2]))
const flat = (v: V, axis: V): V => sub(v, mul(axis, dot(v, axis)))
const clamp = (x: number): number => Math.min(1, Math.max(-1, x))
const angle = (a: V, b: V): number => Math.acos(clamp(dot(unit(a), unit(b)))) * DEG
const signed = (a: V, b: V, axis: V): number => Math.atan2(dot(cross(a, b), axis), dot(a, b)) * DEG
const pos = (x: number): number => (Number.isNaN(x) ? NaN : Math.max(x, 0))

/** Turn v by the shortest rotation taking the unit vector rest onto the unit vector to. */
function rotateRest(rest: V, to: V, v: V): V {
  const axis = cross(rest, to)
  const s = Math.hypot(axis[0], axis[1], axis[2])
  const c = dot(rest, to)
  const k: V = s > 1e-9 ? mul(axis, 1 / s) : [0, 0, 0]
  return add(add(mul(v, c), mul(cross(k, v), s)), mul(k, dot(k, v) * (1 - c)))
}

/** Angles (degrees) of one pose: joint positions as x, y, z per joint at `offset + 3 * index[name]`. */
export function jointAngles(points: ArrayLike<number>, index: JointIndex, offset = 0): Record<string, number> {
  const p = (name: string): V => {
    const i = offset + 3 * index[name]!
    return [points[i]!, points[i + 1]!, points[i + 2]!]
  }
  const out: Record<string, number> = {}
  const up = unit(sub(p('neck'), p('pelvis')))
  const left = unit(flat(sub(p('lHip'), p('rHip')), up))
  const fwd = cross(left, up)
  const cLeft = unit(flat(sub(p('lShoulder'), p('rShoulder')), up))
  const cFwd = cross(cLeft, up)
  for (const side of ['l', 'r'] as const) {
    const sign = side === 'l' ? 1 : -1
    // leg
    const away = mul(left, sign)
    const hip = p(side + 'Hip'), knee = p(side + 'Knee'), ankle = p(side + 'Ankle')
    const heel = p(side + 'Heel'), toe = p(side + 'Toe')
    const t = unit(sub(knee, hip))
    const sk = unit(sub(ankle, knee))
    const swing = Math.atan2(dot(t, fwd), -dot(t, up)) * DEG
    const spread = Math.asin(clamp(dot(t, away))) * DEG
    out[`hip.flexion.${side}`] = pos(swing)
    out[`hip.extension.${side}`] = pos(-swing)
    out[`hip.abduction.${side}`] = pos(spread)
    out[`hip.adduction.${side}`] = pos(-spread)
    const a = unit(flat(left, t))
    const n = cross(a, t)
    const perp = flat(sk, t)
    const twist = Math.atan2(dot(perp, a), dot(perp, n)) * DEG
    const bend = angle(t, sk)
    const forward = Math.abs(twist) > 90
    // overstretch: the shank in front of the thigh in the hips' forward plane (028 R2)
    const kneeSag = signed(t, sk, a)  // a: the hips' left square to the thigh
    const over = kneeSag < 0
    out[`knee.flexion.${side}`] = Number.isNaN(bend) ? NaN : over ? 0 : bend
    out[`knee.extension.${side}`] = Number.isNaN(bend) ? NaN : over ? -kneeSag : 0
    const bent = bend >= BENT && !forward
    const rot = bent ? sign * twist : NaN
    out[`hip.internalRotation.${side}`] = pos(rot)
    out[`hip.externalRotation.${side}`] = pos(-rot)
    const s = unit(sub(knee, ankle))
    const f = unit(sub(toe, heel))
    const dorsi = 90 - angle(f, s)
    out[`ankle.dorsiflexion.${side}`] = pos(dorsi)
    out[`ankle.plantarflexion.${side}`] = pos(-dorsi)
    const m = unit(cross(f, sub(ankle, heel)))
    const inv = sign * Math.asin(clamp(dot(s, m))) * DEG
    out[`ankle.inversion.${side}`] = pos(inv)
    out[`ankle.eversion.${side}`] = pos(-inv)
    const plane = over || Number.isNaN(bend) ? 0 : Math.min(1, Math.max(0, (bend - PLANE_FROM) / (PLANE_FULL - PLANE_FROM)))
    const kneeFront = plane > 0 ? unit(sub(t, mul(sk, dot(t, sk)))) : ([0, 0, 0] as V)
    const hipsFront = unit(cross(flat(left, s), s))  // the hips' forward turned with the leg's swing
    const blendedFront = unit(add(mul(hipsFront, 1 - plane), mul(kneeFront, plane)))
    const front = plane >= 1 ? kneeFront : blendedFront
    const lateral = cross(s, front)
    const fp = flat(f, s)
    const across = Math.hypot(fp[0], fp[1], fp[2]) >= FOOT_ACROSS
    const turn = across ? sign * Math.atan2(dot(fp, lateral), dot(fp, front)) * DEG : NaN
    out[`ankle.footTurnOut.${side}`] = pos(turn)
    out[`ankle.footTurnIn.${side}`] = pos(-turn)
    // arm
    const armAway = mul(cLeft, sign)
    const shoulder = p(side + 'Shoulder'), elbow = p(side + 'Elbow'), wrist = p(side + 'Wrist')
    const u = unit(sub(elbow, shoulder))
    const w = unit(sub(wrist, elbow))
    const sidePart = dot(u, armAway), fwdPart = dot(u, cFwd), upPart = dot(u, up)
    let sag = Math.atan2(fwdPart, -upPart) * DEG
    if (sag < -120) sag += 360
    const inPlane = Math.abs(sidePart) < ARM_PLANE
    out[`shoulder.flexion.${side}`] = inPlane ? pos(sag) : NaN
    out[`shoulder.extension.${side}`] = inPlane ? pos(-sag) : NaN
    let frontal = Math.atan2(sidePart, -upPart) * DEG
    if (frontal < -120) frontal += 360
    out[`shoulder.abduction.${side}`] = Math.abs(fwdPart) < ARM_PLANE ? pos(frontal) : NaN
    const raised = Math.acos(clamp(-upPart)) * DEG >= 45
    out[`shoulder.horizontalAdduction.${side}`] = raised && Math.abs(upPart) < ARM_PLANE ? pos(Math.atan2(fwdPart, sidePart) * DEG) : NaN
    const elbowBend = angle(u, w)
    out[`elbow.flexion.${side}`] = elbowBend
    const ref = flat(rotateRest(mul(up, -1), u, cFwd), u)
    const armRot = elbowBend >= BENT ? -sign * signed(ref, flat(w, u), u) : NaN
    out[`shoulder.externalRotation.${side}`] = pos(armRot)
    out[`shoulder.internalRotation.${side}`] = pos(-armRot)
  }
  const shoulders = sub(p('lShoulder'), p('rShoulder'))
  const hips = sub(p('lHip'), p('rHip'))
  out['spine.rotation'] = Math.abs(signed(flat(hips, up), flat(shoulders, up), up))
  out['spine.lateralBend'] = Math.abs(Math.asin(clamp(dot(unit(shoulders), up))) - Math.asin(clamp(dot(unit(hips), up)))) * DEG
  const h = unit(sub(p('head'), p('neck')))
  const nod = Math.atan2(dot(h, cFwd), dot(h, up)) * DEG
  out['neck.flexion'] = pos(nod)
  out['neck.extension'] = pos(-nod)
  out['neck.lateralBend'] = Math.abs(Math.asin(clamp(dot(h, cLeft)))) * DEG
  out['neck.rotation'] = Math.abs(signed(flat(cFwd, h), flat(sub(p('nose'), p('head')), h), h))
  return out
}
