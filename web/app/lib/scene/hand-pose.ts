// The forearm's turn and the wrist of the template figure (feature 027 US4, contracts/viewer.md, research R9). The scene data has no hand
// points: the hand follows the arm. By default the palm faces the body's middle with the wrist straight, turned PRONE towards the ground (a
// relaxed or running hand: thumb up and a little in). Which way "the body's middle" is comes from the elbow's hinge when the elbow is
// bent and from the trunk when it is straight, blended smoothly between the two.
//
// Angles of the arm (used here and by joint-range-check.ts), for the side's sign s (+1 left, -1 right):
// - forearm turn: the palm's normal about the forearm against the neutral one (palm to the middle), pronation positive (palm down for a
//   forearm held forwards);
// - wrist: the hand's long axis against the forearm, flexion towards the palm, radial deviation towards the thumb.
// Directions are in any right-handed frame shared by all arguments.
import * as THREE from 'three'

const DEG = Math.PI / 180
/** Pronation of the relaxed hand (degrees): a hand hanging at the thigh turns slightly backwards. */
export const PRONE = 10
/** Elbow bend (degrees) from which the hinge alone gives the middle, and up to which the trunk alone gives it. */
const HINGE_FROM = 10, HINGE_FULL = 30
/** Share of the turn the forearm bone takes; the hand takes all of it (the template has no twist bones: the forearm's skin turns with it). */
export const FOREARM_SHARE = 0.5

const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3()
const up = new THREE.Vector3(0, 1, 0)
const reference = new THREE.Vector3()

/** Palm normal of the neutral forearm (palm to the body's middle), square to the forearm: from the elbow's hinge, or the trunk's left. */
export function neutralPalm(sign: number, upper: THREE.Vector3, fore: THREE.Vector3, left: THREE.Vector3, out: THREE.Vector3): THREE.Vector3 {
  const bend = upper.angleTo(fore) / DEG
  const w = Math.min(1, Math.max(0, (bend - HINGE_FROM) / (HINGE_FULL - HINGE_FROM)))
  a.crossVectors(upper, fore)
  if (a.lengthSq() > 1e-12) a.normalize().multiplyScalar(sign)
  else a.set(0, 0, 0)
  b.copy(left).multiplyScalar(-sign).addScaledVector(fore, sign * left.dot(fore))
  const trunkLength = b.length()
  if (trunkLength > 1e-12) b.multiplyScalar(1 / trunkLength)
  reference.copy(up).addScaledVector(fore, -up.dot(fore))
  if (reference.lengthSq() < 1e-12) reference.set(1, 0, 0).addScaledVector(fore, -fore.x)
  reference.normalize()
  const trunkWeight = Math.min(1, trunkLength / 0.25)
  b.multiplyScalar(trunkWeight).addScaledVector(reference, 1 - trunkWeight).normalize()
  const hingeWeight = w * w * (3 - 2 * w)
  if (a.lengthSq() > 1e-12) {
    const dot = THREE.MathUtils.clamp(a.dot(b), -1, 1)
    let turn = Math.atan2(fore.dot(c.crossVectors(a, b)), dot)
    if (dot < -0.999 && Math.abs(turn) < 1e-6) turn = sign * Math.PI
    out.copy(a).applyAxisAngle(fore, turn * (1 - hingeWeight))
  } else {
    out.copy(b)
  }
  out.addScaledVector(fore, -out.dot(fore))
  return out.lengthSq() > 1e-12 ? out.normalize() : out.copy(b)
}

/** Forearm turn (degrees, pronation positive) of a palm normal about the forearm. */
export function forearmTurn(sign: number, upper: THREE.Vector3, fore: THREE.Vector3, left: THREE.Vector3, palm: THREE.Vector3): number {
  neutralPalm(sign, upper, fore, left, c)
  a.copy(palm).addScaledVector(fore, -palm.dot(fore))
  return sign * Math.atan2(b.crossVectors(c, a).dot(fore), c.dot(a)) / DEG
}

/** Wrist angles (degrees): the hand's long axis against the forearm's axis, in the forearm's palm normal and thumb directions. */
export function wristAngles(fore: THREE.Vector3, palm: THREE.Vector3, thumb: THREE.Vector3, hand: THREE.Vector3) {
  const flexion = Math.atan2(hand.dot(palm), hand.dot(fore)) / DEG
  const radial = Math.atan2(hand.dot(thumb), hand.dot(fore)) / DEG
  return { flexion, radial }
}

/** Turn (radians, about the forearm, right-handed) that brings the palm from its current turn to the relaxed PRONE one. */
export function handRoll(sign: number, upper: THREE.Vector3, fore: THREE.Vector3, left: THREE.Vector3, palm: THREE.Vector3): number {
  const now = forearmTurn(sign, upper, fore, left, palm)
  let d = (PRONE - now) * DEG * sign
  if (d > Math.PI) d -= 2 * Math.PI
  if (d < -Math.PI) d += 2 * Math.PI
  return d
}
