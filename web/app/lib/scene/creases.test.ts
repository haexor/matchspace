import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { CREASE, CREASE_JOINTS, creaseAttribute, jointBends, withCreases } from './creases'

// 019 T053: bend-driven creases of the garments.
const bones = { upperarm_l: 0, lowerarm_l: 1, clavicle_l: 2, pelvis: 3 }
const restJoint = CREASE_JOINTS.map((_, i) => (i === 0 ? new THREE.Vector3(0.5, 1.4, 0) : new THREE.Vector3(9, 9, 9)))

function geometry(vertices: Array<[number, number, number, [number, number], [number, number]]>) {
  const g = new THREE.BufferGeometry()
  g.setAttribute('position', new THREE.Float32BufferAttribute(vertices.flatMap((v) => [v[0], v[1], v[2]]), 3))
  g.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(vertices.flatMap((v) => [v[3][0], v[3][1], 0, 0]), 4))
  g.setAttribute('skinWeight', new THREE.Float32BufferAttribute(vertices.flatMap((v) => [v[4][0], v[4][1], 0, 0]), 4))
  return g
}

describe('creaseAttribute', () => {
  it('weighs vertices between the two bones of a joint, fades with the distance and leaves the rest at zero', () => {
    const g = geometry([
      [0.5, 1.4, 0, [0, 1], [0.5, 0.5]],       // at the elbow, both bones equally: full weight
      [0.55, 1.4, 0, [0, 1], [0.8, 0.2]],      // nearer the upper arm
      [0.3, 1.4, 0, [0, 1], [1, 0]],           // upper arm alone: no crease
    ])
    const c = creaseAttribute(g, bones, restJoint)
    expect(c[0]).toBeCloseTo(1)
    expect(c[2]).toBe(0)                        // joint index of lElbow
    expect(c[3]).toBeCloseTo(4 * 0.8 * 0.2 * (1 - 0.05 / CREASE.reach))
    expect(c[4]).toBeCloseTo(0.05)              // distance to the joint: the bands run around it, across the limb
    expect(c[6]).toBe(0)
  })
})

function pose(joints: Record<string, [number, number, number]>) {
  const names = Object.keys(joints)
  return { P: names.map((n) => new THREE.Vector3(...joints[n]!)), J: Object.fromEntries(names.map((n, i) => [n, i])) }
}

describe('jointBends', () => {
  const standing = {
    neck: [0, 1.4, 0], pelvis: [0, 0.9, 0],
    lShoulder: [0.2, 1.35, 0], lElbow: [0.45, 1.35, 0], lWrist: [0.7, 1.35, 0],     // arm stretched out sideways
    lHip: [0.1, 0.9, 0], lKnee: [0.1, 0.5, 0], lAnkle: [0.1, 0.1, 0],                // leg straight down
  } as Record<string, [number, number, number]>

  it('is zero for a straight limb and an upright trunk', () => {
    const { P, J } = pose(standing)
    const b = jointBends(P, J)
    expect(b[0]).toBeCloseTo(0)      // lElbow
    expect(b[6]).toBeCloseTo(0)      // lKnee
    expect(b[4]).toBeCloseTo(0)      // lHip
    expect(b[2]).toBeCloseTo(0)      // lShoulder: arm at a right angle to the trunk
    expect(b[8]).toBeCloseTo(0)      // trunk
  })

  it('grows with the bend and stays within 0..1', () => {
    const { P, J } = pose({ ...standing, lWrist: [0.45, 1.6, 0], lAnkle: [0.1, 0.5, 0.4], neck: [0, 1.25, 0.35] })
    const b = jointBends(P, J)
    expect(b[0]).toBeCloseTo(1)      // forearm at a right angle
    expect(b[6]).toBeCloseTo(1)
    expect(b[8]).toBeGreaterThan(0.5)
    expect(Math.max(...b)).toBeLessThanOrEqual(1)
    expect(b[1]).toBe(0)             // the right arm is missing
  })
})

describe('withCreases', () => {
  it('adds the attribute, the bend uniform and the normal perturbation, keeping an earlier hook', () => {
    const m = new THREE.MeshStandardMaterial()
    let earlier = false
    m.onBeforeCompile = () => { earlier = true }
    const bend = withCreases(m)
    const shader = { uniforms: {} as Record<string, unknown>, vertexShader: '#include <common>\n#include <begin_vertex>', fragmentShader: '#include <common>\n#include <normal_fragment_maps>' }
    m.onBeforeCompile(shader as never, {} as never)
    expect(earlier).toBe(true)
    expect(shader.uniforms.creaseBend).toBe(bend)
    expect(shader.vertexShader).toContain('attribute vec3 crease')
    expect(shader.fragmentShader).toContain('creaseNormal(')
    expect(m.customProgramCacheKey()).toContain('creases')
  })
})
