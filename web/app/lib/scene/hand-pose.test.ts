import { describe, expect, it } from 'vitest'
import * as THREE from 'three'
import { PRONE, forearmTurn, handRoll, neutralPalm, wristAngles } from './hand-pose'
import table from './joint-ranges.json'

// three's frame of the figure: x left, y up, z forward
const LEFT = new THREE.Vector3(1, 0, 0), DOWN = new THREE.Vector3(0, -1, 0), FORWARD = new THREE.Vector3(0, 0, 1)
const deg = (d: number) => d * Math.PI / 180
const max = (joint: string, direction: string) => table.joints.find((e) => e.joint === joint && e.direction === direction)!.max!

/** A forearm bent `bend`° forwards from a hanging upper arm swung `swing`° forwards. */
function arm(bend: number, swing = 0) {
  const upper = DOWN.clone().applyAxisAngle(LEFT, -deg(swing))
  const fore = upper.clone().applyAxisAngle(LEFT, -deg(bend))
  return { upper, fore }
}

/** The palm after the roll handRoll asks for, from a palm turned `turn`° about the forearm away from the neutral one. */
function rolled(sign: number, upper: THREE.Vector3, fore: THREE.Vector3, turn: number) {
  const palm = neutralPalm(sign, upper, fore, LEFT, new THREE.Vector3()).applyAxisAngle(fore, deg(turn))
  return palm.applyAxisAngle(fore, handRoll(sign, upper, fore, LEFT, palm))
}

describe('hand pose', () => {
  it('turns the palm of a hanging arm towards the thigh, a little backwards', () => {
    const { upper, fore } = arm(0)
    const palm = rolled(1, upper, fore, 70)
    expect(palm.x).toBeLessThan(-0.95)                  // the left hand's palm faces right, to the thigh
    expect(palm.z).toBeCloseTo(-Math.sin(deg(PRONE)), 3) // turned PRONE backwards
  })

  it('turns the palm of a bent running arm to the middle with the thumb up', () => {
    const { upper, fore } = arm(90, -20)
    const palm = rolled(-1, upper, fore, -60)
    expect(palm.x).toBeGreaterThan(0.95)                // the right hand's palm faces left
    expect(forearmTurn(-1, upper, fore, LEFT, palm)).toBeCloseTo(PRONE, 6)
  })

  it('keeps the turn within the table at any bend and swing', () => {
    for (let bend = 0; bend <= 150; bend += 5) {
      for (let swing = -60; swing <= 90; swing += 15) {
        const { upper, fore } = arm(bend, swing)
        for (const sign of [1, -1]) {
          const turn = forearmTurn(sign, upper, fore, LEFT, rolled(sign, upper, fore, 120))
          expect(turn).toBeLessThanOrEqual(max('forearm', 'pronation'))
          expect(-turn).toBeLessThanOrEqual(max('forearm', 'supination'))
        }
      }
    }
  })

  it('changes the neutral palm smoothly with the elbow bend', () => {
    let last: THREE.Vector3 | null = null
    for (let bend = 0; bend <= 150; bend += 1) {
      const { upper, fore } = arm(bend, 10)
      const palm = rolled(1, upper, fore, 0)
      // the palm stays square to the forearm; compare it with the last one turned along with the forearm
      if (last) expect(palm.angleTo(last.applyAxisAngle(LEFT, -deg(1)))).toBeLessThan(deg(4))
      last = palm.clone()
    }
  })

  it('reads a straight wrist as zero and a bent one towards the palm as flexion', () => {
    const palm = new THREE.Vector3(-1, 0, 0), thumb = new THREE.Vector3(0, 0, 1)
    expect(wristAngles(DOWN, palm, thumb, DOWN)).toEqual({ flexion: 0, radial: 0 })
    const bent = DOWN.clone().applyAxisAngle(FORWARD, deg(-30))   // tipped towards -x, the palm side
    expect(wristAngles(DOWN, palm, thumb, bent).flexion).toBeCloseTo(30, 6)
  })
})
