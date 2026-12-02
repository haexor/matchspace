// Bend-driven creases of the garments (019 US3, FR-013, research R12): where a garment crosses a bending joint (elbows, shoulders,
// hips, knees, trunk) its fabric folds. Per vertex, once per preset, a weight (how much the vertex lies between the two bones of a
// joint, from the skin weights) and the distance to the joint's rest position (the crease bands are rings around the joint, so they run
// across the limb); per figure and frame the bend of each joint from the pose. The fragment shader turns weight × bend × a wave of
// the distance into a small height and perturbs the normal by its screen-space slope, as a bump map does. The knit normal map and
// the sheen of fabric.ts stay.
import * as THREE from 'three'

export const CREASE_JOINTS = ['lElbow', 'rElbow', 'lShoulder', 'rShoulder', 'lHip', 'rHip', 'lKnee', 'rKnee', 'trunk'] as const
export type CreaseJoint = typeof CREASE_JOINTS[number]

/** The two bones meeting at each joint (game-engine rig of the template). */
export const CREASE_BONES: Record<CreaseJoint, [string, string]> = {
  lElbow: ['upperarm_l', 'lowerarm_l'], rElbow: ['upperarm_r', 'lowerarm_r'],
  lShoulder: ['clavicle_l', 'upperarm_l'], rShoulder: ['clavicle_r', 'upperarm_r'],
  lHip: ['pelvis', 'thigh_l'], rHip: ['pelvis', 'thigh_r'],
  lKnee: ['thigh_l', 'calf_l'], rKnee: ['thigh_r', 'calf_r'],
  trunk: ['spine_01', 'spine_02'],
}

export const CREASE = {
  /** Distance between two crease bands (m). */
  spacing: 0.035,
  /** Height of a crease at full weight and full bend (m). */
  depth: 0.004,
  /** Bands reach this far from the joint (m); beyond, the weight fades out. */
  reach: 0.12,
}

/**
 * Per vertex (weight, distance to the joint in m, joint index) of a skinned garment: the weight is 4 · w_a · w_b of the joint's two
 * bones (1 where both pull equally, 0 where one alone does), the largest over the joints; zero far from every joint.
 * `restJoint`: rest position of each joint in the geometry's space (the child bone's head), indexed as CREASE_JOINTS.
 */
export function creaseAttribute(geometry: THREE.BufferGeometry, boneIndex: Record<string, number>, restJoint: readonly THREE.Vector3[]): Float32Array {
  const pos = geometry.attributes.position!, si = geometry.attributes.skinIndex!, sw = geometry.attributes.skinWeight!
  const out = new Float32Array(pos.count * 3)
  const p = new THREE.Vector3()
  for (let v = 0; v < pos.count; v++) {
    const weights = new Map<number, number>()
    for (let k = 0; k < 4; k++) weights.set(si.getComponent(v, k), (weights.get(si.getComponent(v, k)) ?? 0) + sw.getComponent(v, k))
    let best = 0, joint = 0
    CREASE_JOINTS.forEach((name, j) => {
      const [a, b] = CREASE_BONES[name]
      const w = 4 * (weights.get(boneIndex[a] ?? -1) ?? 0) * (weights.get(boneIndex[b] ?? -1) ?? 0)
      if (w > best) { best = w; joint = j }
    })
    if (best <= 0) continue
    const d = p.fromBufferAttribute(pos, v).distanceTo(restJoint[joint]!)
    out[3 * v] = Math.min(1, best) * Math.max(0, 1 - d / CREASE.reach)
    out[3 * v + 1] = d
    out[3 * v + 2] = joint
  }
  return out
}

const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3()

function angle(from: THREE.Vector3, mid: THREE.Vector3, to: THREE.Vector3): number {
  a.subVectors(mid, from)
  b.subVectors(to, mid)
  return a.lengthSq() > 0 && b.lengthSq() > 0 ? a.angleTo(b) : 0
}

/**
 * Bend of each joint in 0..1 (CREASE_JOINTS order) from the pose's joint positions: elbows and knees by how far the limb folds (a right
 * angle is full), hips by how far the thigh swings forward or back from the trunk's line, shoulders by how close the upper arm hangs
 * to the trunk (folds under the arm), the trunk by its lean from upright (45° is full). Missing joints give 0.
 */
export function jointBends(P: readonly THREE.Vector3[], J: Record<string, number>, out: Float32Array = new Float32Array(CREASE_JOINTS.length)): Float32Array {
  const at = (name: string) => (J[name] !== undefined ? P[J[name]!] : undefined)
  const quarter = Math.PI / 2
  const pelvis = at('pelvis'), neck = at('neck')
  out.fill(0)
  for (const [i, side] of [[0, 'l'], [1, 'r']] as const) {
    const sh = at(`${side}Shoulder`), el = at(`${side}Elbow`), wr = at(`${side}Wrist`)
    const hip = at(`${side}Hip`), kn = at(`${side}Knee`), an = at(`${side}Ankle`)
    if (sh && el && wr) out[i] = Math.min(1, angle(sh, el, wr) / quarter)
    if (hip && kn && an) out[6 + i] = Math.min(1, angle(hip, kn, an) / quarter)
    if (pelvis && neck && hip && kn) {
      c.subVectors(pelvis, neck)                  // down the trunk
      out[4 + i] = Math.min(1, c.angleTo(b.subVectors(kn, hip)) / quarter)
    }
    if (pelvis && neck && sh && el) {
      c.subVectors(pelvis, neck)
      out[2 + i] = Math.max(0, 1 - c.angleTo(b.subVectors(el, sh)) / quarter)
    }
  }
  if (pelvis && neck) out[8] = Math.min(1, c.subVectors(neck, pelvis).angleTo(THREE.Object3D.DEFAULT_UP) / (Math.PI / 4))
  return out
}

/** Adds the creases to a garment material (keeps an earlier onBeforeCompile); returns the bend uniform to update per frame. */
export function withCreases(material: THREE.Material): { value: Float32Array } {
  const bend = { value: new Float32Array(CREASE_JOINTS.length) }
  const before = material.onBeforeCompile.bind(material)
  material.onBeforeCompile = (shader, renderer) => {
    before(shader, renderer)
    shader.uniforms.creaseBend = bend
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', `#include <common>
        attribute vec3 crease; uniform float creaseBend[${CREASE_JOINTS.length}]; varying float vCrease;`)
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        vCrease = ${CREASE.depth.toFixed(4)} * crease.x * creaseBend[int(crease.z + 0.5)] * sin(crease.y * ${(2 * Math.PI / CREASE.spacing).toFixed(3)});`)
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>
        varying float vCrease;
        vec3 creaseNormal(vec3 surf, vec3 n, float h, float face) {
          vec3 sx = normalize(dFdx(surf)), sy = normalize(dFdy(surf));
          vec3 r1 = cross(sy, n), r2 = cross(n, sx);
          float det = dot(sx, r1) * face;
          vec3 grad = sign(det) * (dFdx(h) * r1 + dFdy(h) * r2);
          return normalize(abs(det) * n - grad);
        }`)
      .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
        normal = creaseNormal(-vViewPosition, normal, vCrease, faceDirection);`)
  }
  const key = material.customProgramCacheKey.bind(material)
  material.customProgramCacheKey = () => `${key()}-creases`
  return bend
}
