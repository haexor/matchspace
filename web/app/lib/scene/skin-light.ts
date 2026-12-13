// Light that enters the skin (022 US2, research R3): skin is not plastic. Light scatters a few millimetres under its surface, mostly in
// the red. Two cheap terms on the existing physical skin material instead of a screen-space blur:
//
// - wrapped diffuse: the sun's light reaches a little past the shadow edge, the red channel furthest. The terminator on the face gets
//   soft and warm. The wrap (n·l + w) / (1 + w)² keeps the energy of plain Lambert over all light directions, so the skin's tone (the
//   measured `skinVideo`, PR #51) stays: only where the light falls changes.
// - transmission: thin parts (fingers, ear rims, nose) glow red when the light is behind them; `skinThickness` per vertex says where.
//
// Ambient and sky light are left alone: they come from all sides, and wrapping them would change nothing but cost.
import * as THREE from 'three'

/** Per channel wrap (red scatters furthest under the skin). */
export const SKIN_WRAP = new THREE.Vector3(0.35, 0.15, 0.1)
/** Back light: bend of the light around the surface, sharpness, strength and colour of the light that comes through. */
export const SKIN_TRANSMIT = { distortion: 0.3, power: 3, scale: 0.9, colour: new THREE.Color(1, 0.32, 0.18) }

/** Wrapped diffuse factor for one channel: max(0, n·l + w) / (1 + w)². w = 0 is plain Lambert (max(0, n·l)). */
export function wrappedDiffuse(nl: number, wrap: number): number {
  return Math.max(0, nl + wrap) / ((1 + wrap) * (1 + wrap))
}

/** Back-light factor: (v · −(l + n·d))^p · scale · thickness (unit vectors; view points from the surface to the eye). */
export function transmission(view: THREE.Vector3, light: THREE.Vector3, normal: THREE.Vector3, thickness: number): number {
  const h = light.clone().addScaledVector(normal, SKIN_TRANSMIT.distortion).normalize()
  return Math.pow(Math.max(0, -view.dot(h)), SKIN_TRANSMIT.power) * SKIN_TRANSMIT.scale * thickness
}

const FINGER = /^(thumb|index|middle|ring|pinky)_0[1-4]/
const EAR_SHARE = 0.82        // share of the head's half width beyond which a head vertex is an ear rim
const EAR_HEIGHT = 0.35       // share of the head's half height around the head bone's height where ears are
const NOSE_SHARE = 0.9        // share of the head's forward extent beyond which a vertex is the nose
const NOSE_WIDTH = 0.25       // share of the head's half width the nose stays within

/** Per vertex 0..1: how thin the body is there. Fingers by their skin weights, ear rims and nose by their place on the head, in the
 *  bind pose: lateral (x) and forward (+z) of the head bone, glTF orientation (y up, the figure looks along +z). */
export function thicknessWeights(position: THREE.BufferAttribute, skinIndex: THREE.BufferAttribute, skinWeight: THREE.BufferAttribute,
  boneNames: string[], headBind: THREE.Vector3): Float32Array {
  const n = position.count
  const out = new Float32Array(n)
  const head = boneNames.findIndex((b) => b === 'Head' || b === 'head')
  const finger = boneNames.map((b) => FINGER.test(b))
  const headWeight = new Float32Array(n)
  for (let i = 0; i < n; i++) {
    let f = 0
    for (let k = 0; k < 4; k++) {
      const b = skinIndex.getComponent(i, k), w = skinWeight.getComponent(i, k)
      if (finger[b]) f += w
      if (b === head) headWeight[i] += w
    }
    out[i] = Math.min(1, f)
  }
  // the head's extent from its own vertices
  let halfWidth = 0, front = 0, halfHeight = 0
  for (let i = 0; i < n; i++) {
    if (headWeight[i] < 0.5) continue
    halfWidth = Math.max(halfWidth, Math.abs(position.getX(i) - headBind.x))
    front = Math.max(front, position.getZ(i) - headBind.z)
    halfHeight = Math.max(halfHeight, Math.abs(position.getY(i) - headBind.y))
  }
  if (halfWidth <= 0) return out
  for (let i = 0; i < n; i++) {
    if (headWeight[i] < 0.5) continue
    const dx = Math.abs(position.getX(i) - headBind.x), dy = Math.abs(position.getY(i) - headBind.y), dz = position.getZ(i) - headBind.z
    const ear = dy <= EAR_HEIGHT * halfHeight ? THREE.MathUtils.smoothstep(dx / halfWidth, EAR_SHARE, 1) : 0
    const nose = dx <= NOSE_WIDTH * halfWidth && front > 0 ? THREE.MathUtils.smoothstep(dz / front, NOSE_SHARE, 1) : 0
    out[i] = Math.max(out[i]!, ear * headWeight[i]!, nose * headWeight[i]!)
  }
  return out
}

/** Adds `skinThickness` to a skinned body geometry once (cached on the geometry, which the figures of one template share). */
export function addThickness(mesh: THREE.SkinnedMesh): void {
  const g = mesh.geometry
  if (g.getAttribute('skinThickness')) return
  const { position, skinIndex, skinWeight } = g.attributes as Record<string, THREE.BufferAttribute>
  if (!position || !skinIndex || !skinWeight) return
  const bones = mesh.skeleton.bones
  const head = bones.findIndex((b) => b.name === 'Head' || b.name === 'head')
  const headBind = head >= 0 ? new THREE.Vector3().setFromMatrixPosition(mesh.skeleton.boneInverses[head]!.clone().invert()) : new THREE.Vector3()
  g.setAttribute('skinThickness', new THREE.BufferAttribute(thicknessWeights(position, skinIndex, skinWeight, bones.map((b) => b.name), headBind), 1))
}

// The line of three.js r187 that adds the direct diffuse light (energy conserving: the specular share F is taken off). A new three.js must be looked at here.
const DIFFUSE_LINE = 'reflectedLight.directDiffuse += irradiance * diffuseBRDF * ( 1.0 - F );'
const v3 = (v: THREE.Vector3) => `vec3(${v.x.toFixed(3)}, ${v.y.toFixed(3)}, ${v.z.toFixed(3)})`

/** The physical lighting chunk with the skin's direct diffuse: wrapped per channel, plus the back light through thin parts. */
export function skinLightChunk(chunk: string = THREE.ShaderChunk.lights_physical_pars_fragment): string {
  if (!chunk.includes(DIFFUSE_LINE)) throw new Error('skin-light: the direct diffuse line of three.js changed')
  const t = SKIN_TRANSMIT
  return chunk.replace(DIFFUSE_LINE, `{
      float skinNl = dot( geometryNormal, directLight.direction );
      vec3 skinWrap = ${v3(SKIN_WRAP)};
      vec3 skinDiffuse = max( vec3( skinNl ) + skinWrap, 0.0 ) / ( ( 1.0 + skinWrap ) * ( 1.0 + skinWrap ) );
      reflectedLight.directDiffuse += skinDiffuse * directLight.color * BRDF_Lambert( material.diffuseContribution ) * ( 1.0 - F );
      vec3 skinH = normalize( directLight.direction + geometryNormal * ${t.distortion.toFixed(3)} );
      float skinBack = pow( saturate( dot( geometryViewDir, -skinH ) ), ${t.power.toFixed(1)} ) * ${t.scale.toFixed(3)} * vSkinThickness;
      reflectedLight.directDiffuse += skinBack * directLight.color * material.diffuseContribution * vec3(${t.colour.r.toFixed(3)}, ${t.colour.g.toFixed(3)}, ${t.colour.b.toFixed(3)});
    }`)
}

/** Adds the skin light to a skin material, after any shader extension it already has (face, standard face). */
export function withSkinLight(material: THREE.Material): void {
  const before = material.onBeforeCompile.bind(material)
  const key = material.customProgramCacheKey.bind(material)
  material.onBeforeCompile = (shader, renderer) => {
    before(shader, renderer)
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nattribute float skinThickness;\nvarying float vSkinThickness;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvSkinThickness = skinThickness;')
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\nvarying float vSkinThickness;')
      .replace('#include <lights_physical_pars_fragment>', skinLightChunk())
  }
  material.customProgramCacheKey = () => `${key()}+skin-light`
}
