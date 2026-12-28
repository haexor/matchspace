import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { eyes, headCentre } from './eyes'
import { FRAME_VALUES } from './files'
import type { Level } from './files'

describe('headCentre', () => {
  const level = (bones: number[]) => ({
    n: bones.length, position: new Float32Array(bones.flatMap((_, i) => [i, 2 * i, 0])), bone: new Uint8Array(bones.flatMap((b) => [b, 0, 0, 0])),
  }) as Level
  it('is the middle of the splats that move with the head', () => {
    expect(headCentre(level([0, 15, 23]))!.toArray()).toEqual([1.5, 3, 0])
    expect(headCentre(level([0, 1]))).toBeNull()
  })
})

describe('eyes', () => {
  it('follows the head bone and looks where the face points', () => {
    const pose = new Float32Array(FRAME_VALUES)
    pose.set([0, 0, 1, 5, 0, 1, 0, 0, -1, 0, 0, 0], 15 * 12) // turned a quarter to +x, moved 5 m
    const [eye, facing] = [new THREE.Vector3(), new THREE.Vector3()]
    eyes(pose, new THREE.Vector3(0, 1.6, 0), eye, facing)
    expect(facing.toArray()).toEqual([1, 0, 0])
    expect(eye.x).toBeCloseTo(5.09)
    expect(eye.y).toBeCloseTo(1.6)
  })
})
