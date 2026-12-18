// Materials of the template figure (feature 031, moved out of template.ts without a change in behaviour): the typical colour of a texture and the tint
// that gives a material the player's colour, the face over the skin, eyes, eyebrows, the hair cut-out, and the number on the back of the shirt.
import * as THREE from 'three'
import { FACE_SHIFT_GLSL, faceShift } from './face'
import type { FaceTextures } from './face'
import { numberTexture } from './props.js'
import type { AvatarFace } from './template'

const SKIN_SAMPLE = 64 // the mean colour of a texture is measured on an image this many pixels wide
export const BROW_TO_SKIN = 0.12 // eyebrows: the hair colour this far towards the skin (fine blended strands, a little lighter than the hair)
// Brows of a player with an AI face image (031 S04, weakness W12): the image carries its own brows as one wide dark smear over the whole
// forehead side (a monobrow); the template brows are drawn instead, and the image above the eyes (its coordinate FACE_BROW_FROM..TO, the image
// is stored on its side: its x runs from the forehead down) is lifted to at least this share of its skin colour, 0 = unchanged
const FACE_BROW_LIFT = 0.9, FACE_BROW_FROM = 0.2, FACE_BROW_TO = 0.29
// and its alpha, which steps from 0 to 1 within a few pixels at the forehead edge (a dark seam), rises from FACE_FADE_FROM instead
const FACE_FADE_FROM = 0.16, FACE_FADE_TO = 0.235
// and its brows softer than the others (S04 round: too smooth, marked, artificial): lighter, and the strands of the texture stay translucent
const BROW_SOFT_TO_SKIN = 0.15, BROW_SOFT_ALPHA = 1.8
const BROW_ALPHA = 2.2 // the strands of the eyebrow texture are thin and faint once blended: their alpha times this
// Hair in two passes: the dense core (alpha above HAIR_CORE) opaque with depth, then the thin strand ends and the hairline blended over it
// (alpha from HAIR_EDGE up), so the hair does not end in a hard cut-out edge
const HAIR_CORE = 0.85, HAIR_EDGE = 0.02
// Eyes: the brown eye texture of MakeHuman has a red-brown iris and a pinkish white with veins; the iris gets this colour (sRGB), keeping its
// pattern, the white is desaturated by EYE_WHITE
const IRIS = new THREE.Color(0x4a2f1c), EYE_WHITE = 0.85
// Wet eyes (031 S02, weakness W03; only with the physical shading): the white of the eye is a warm off-white (it was grey-blue in the shade of the
// brow), the border of the iris is darkened (limbal ring), and a clear coat on top gives the wet highlight
const SCLERA = new THREE.Color(0xe6dcd0), LIMBAL = 0.55
const IRIS_LIFT = 5.5 // the iris of the texture is dark red-brown, the pupil black: both times this, the pupil darker still, so they differ
const IRIS_GLOW = 0.5 // and the iris lit by this share of its colour like the white
const SCLERA_GLOW = 0.5 // the white lies deep in the socket in the shade of the brow: light it from itself by this share of its colour
const CATCH = 0.9 // a catchlight of this strength, small, upper left in view space
const COAT = { clearcoat: 1, clearcoatRoughness: 0.05, roughness: 0.3 }

/** The glTF materials of the template are standard materials (the exporter writes nothing else). */
export type StandardMesh = THREE.SkinnedMesh<THREE.BufferGeometry, THREE.MeshStandardMaterial>
export const isSkinned = (o: THREE.Object3D): o is StandardMesh => (o as THREE.SkinnedMesh).isSkinnedMesh === true

/**
 * Typical colour of a texture (linear): median of each channel over the pixels with alpha above `minAlpha` (hair cards: only the strands).
 * Tinting by target / typical colour gives a material the player's colour without losing the detail of its texture.
 */
export function meanColour(texture: THREE.Texture | null | undefined, minAlpha = 0): THREE.Color | null {
  const image = texture?.image as CanvasImageSource | undefined
  if (!image) return null
  const cv = document.createElement('canvas')
  cv.width = cv.height = SKIN_SAMPLE
  const g = cv.getContext('2d', { willReadFrequently: true })!
  g.drawImage(image, 0, 0, SKIN_SAMPLE, SKIN_SAMPLE)
  const data = g.getImageData(0, 0, SKIN_SAMPLE, SKIN_SAMPLE).data
  // the skin texture has background and lips/nails; the median of each channel is the skin
  const channel = (c: number) => {
    const v: number[] = []
    for (let i = 0; i < data.length; i += 4) if (data[i + 3]! > minAlpha * 255) v.push(data[i + c]!)
    v.sort((a, b) => a - b)
    return v.length ? v[v.length >> 1]! / 255 : 0.5
  }
  return new THREE.Color().setRGB(channel(0), channel(1), channel(2), THREE.SRGBColorSpace)
}

/**
 * The player's face (tools/face_atlas.py) over the skin texture: inside its rectangle the face image replaces the tinted skin by its alpha;
 * its skin is brought to the tone measured in the video (face.ts faceShift; the features and the other colours of the front view stay),
 * without a measured tone it stays as it is. Until it has loaded the skin shows alone. The texture comes from the stage's `faces`
 * (face.ts), which dispose it with the stage; after that a late image is not attached.
 */
export function withFace(material: THREE.Material, face: AvatarFace, faces: FaceTextures): void {
  const uniforms = { faceMap: { value: null as THREE.Texture | null }, faceRect: { value: face.rect }, faceOn: { value: 0 },
    faceSkin: { value: new THREE.Vector3(...(face.skin ?? new THREE.Color(1, 1, 1)).toArray()) }, faceShift: { value: faceShift(face.target, face.skin) }, faceBrowLift: { value: FACE_BROW_LIFT } }
  faces.get(face.url).then((texture) => {
    if (!texture) return // the stage closed while the image loaded
    uniforms.faceMap.value = texture
    uniforms.faceOn.value = 1
  }, (err) => console.warn(`face texture ${face.url} not loaded, the skin shows alone`, err))
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms)
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\nuniform sampler2D faceMap;\nuniform vec4 faceRect;\nuniform float faceOn;\nuniform float faceBrowLift;${FACE_SHIFT_GLSL}`)
      .replace('#include <map_fragment>', `#include <map_fragment>
        #ifdef USE_MAP
        vec2 faceUv = (vMapUv - faceRect.xy) / (faceRect.zw - faceRect.xy);
        if (faceOn > 0.5 && faceUv.x > 0.0 && faceUv.x < 1.0 && faceUv.y > 0.0 && faceUv.y < 1.0) {
          vec4 faceColour = texture2D(faceMap, faceUv);
          float browZone = (1.0 - smoothstep(${FACE_BROW_FROM.toFixed(3)}, ${FACE_BROW_TO.toFixed(3)}, faceUv.x)) * step(0.0001, faceBrowLift);
          faceColour.a *= mix(1.0, smoothstep(${FACE_FADE_FROM.toFixed(3)}, ${FACE_FADE_TO.toFixed(3)}, faceUv.x), step(0.0001, faceBrowLift));
          faceColour.rgb = mix(faceColour.rgb, max(faceColour.rgb, faceSkin * faceBrowLift), browZone);
          diffuseColor.rgb = mix(diffuseColor.rgb, faceSkinShift(faceColour.rgb), faceColour.a);
        }
        #endif`)
  }
  material.customProgramCacheKey = () => 'matchspace-template-face'
}

/**
 * Eyes: opaque (exported as blended, the inside of the eye socket showed through), iris recoloured, white desaturated. `wet` (physical shading
 * only): warm white, limbal ring and a clear coat, which needs a physical material; the material to use is returned.
 */
export function eyeMaterial(material: THREE.MeshStandardMaterial, iris = IRIS, wet = false): THREE.MeshStandardMaterial {
  Object.assign(material, { transparent: false, depthWrite: true, alphaTest: 0 })
  const eye = wet ? Object.assign(new THREE.MeshPhysicalMaterial({ map: material.map, color: material.color.clone() }), COAT, { metalness: 0 }) : material
  const lum = 0.2126 * iris.r + 0.7152 * iris.g + 0.0722 * iris.b
  eye.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, { uIris: { value: iris.clone().multiplyScalar(1 / Math.max(lum, 1e-3)) }, uWhite: { value: EYE_WHITE },
      uSclera: { value: SCLERA }, uGlow: { value: SCLERA_GLOW }, uIrisGlow: { value: IRIS_GLOW }, uLift: { value: wet ? IRIS_LIFT : 1 }, uCatch: { value: CATCH }, uLimbal: { value: wet ? LIMBAL : 0 } })
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform vec3 uIris;\nuniform float uWhite;\nuniform vec3 uSclera;\nuniform float uGlow;\nuniform float uIrisGlow;\nuniform float uLift;\nuniform float uCatch;\nuniform float uLimbal;')
      .replace('#include <map_fragment>', `#include <map_fragment>
        float eyeLum = dot(diffuseColor.rgb, vec3(0.2126, 0.7152, 0.0722));
        float eyeSat = max(max(diffuseColor.r, diffuseColor.g), diffuseColor.b) - min(min(diffuseColor.r, diffuseColor.g), diffuseColor.b);
        float irisMask = smoothstep(0.04, 0.12, eyeSat) * (1.0 - smoothstep(0.25, 0.45, eyeLum));
        vec3 white = mix(diffuseColor.rgb, vec3(eyeLum), uWhite);
        if (uLimbal > 0.0) white = mix(white, uSclera * clamp(eyeLum / 0.5, 0.75, 1.0), smoothstep(0.2, 0.45, eyeLum));
        float pupil = uLimbal > 0.0 ? mix(0.25, 1.0, smoothstep(0.012, 0.03, eyeLum)) : 1.0;
        vec3 irisColour = uIris * eyeLum * uLift * pupil * (1.0 - uLimbal * 4.0 * irisMask * (1.0 - irisMask));
        diffuseColor.rgb = mix(white, irisColour, irisMask);`)
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
        if (uLimbal > 0.0) {
          totalEmissiveRadiance += diffuseColor.rgb * ((1.0 - irisMask) * smoothstep(0.2, 0.45, eyeLum) * uGlow + irisMask * uIrisGlow);
          totalEmissiveRadiance += vec3(uCatch * smoothstep(0.988, 0.996, dot(normalize(normal), normalize(vec3(-0.17, 0.06, 0.98)))));
        }`)
  }
  eye.customProgramCacheKey = () => (wet ? 'matchspace-template-eyes-wet' : 'matchspace-template-eyes')
  return eye
}

/**
 * Eyebrows in one colour: their texture is almost black strands on white transparent pixels, so a tint by ratio would blow the edges up to
 * white; only its alpha (the shape of the brows) is used.
 */
function browColour(material: THREE.MeshStandardMaterial, colour: THREE.Color, alpha = BROW_ALPHA): void {
  material.color.copy(colour)
  material.onBeforeCompile = (shader) => {
    shader.fragmentShader = shader.fragmentShader.replace('#include <map_fragment>', `#ifdef USE_MAP\n  diffuseColor.a *= min(1.0, texture2D(map, vMapUv).a * ${alpha.toFixed(2)});\n#endif`)
  }
  material.customProgramCacheKey = () => `matchspace-template-brows-${alpha.toFixed(2)}`
}

/** material.color so that the material's texture of typical colour `mean` shows `target` (both linear). */
export function tint(material: THREE.MeshStandardMaterial, target: THREE.Color | null | undefined, mean: THREE.Color | null | undefined): void {
  if (!target || !mean) return
  material.color.setRGB(target.r / Math.max(mean.r, 1e-3), target.g / Math.max(mean.g, 1e-3), target.b / Math.max(mean.b, 1e-3))
}

/**
 * The materials a preset's meshes get once, shared by every figure of the preset: skin and garments opaque, eyebrows blended, hair cards and
 * eyelashes cut out with alpha to coverage, eyes as eyeMaterial.
 */
export function prepareMaterials(meshes: Record<string, StandardMesh>, body: StandardMesh, physical = false): void {
  for (const m of Object.values(meshes)) {
    const material = m.material
    if (m === body || m.name.startsWith('Garment_')) {
      material.transparent = false // the exporter marks the skin as blended; it is opaque
      material.depthWrite = true
    } else if (m.name === 'Eyebrows') {
      // fine strands on the skin: blended, so they thin out at the ends instead of ending in the hard outline of a cut-out
      Object.assign(material, { transparent: true, depthWrite: false, alphaTest: 0.01, alphaToCoverage: false, side: THREE.DoubleSide })
      m.renderOrder = 1
    } else if (/^(Hair_|Eyebrows|Eyelashes)/.test(m.name)) {
      material.transparent = false // hair cards: cut-out with alpha to coverage instead of sorting
      material.alphaTest = m.name === 'Eyebrows' || m.name === 'Eyelashes' ? 0.15 : HAIR_CORE
      material.alphaToCoverage = true
      material.side = THREE.DoubleSide
    }
  }
  if (meshes.Eyes) meshes.Eyes.material = eyeMaterial(meshes.Eyes.material, IRIS, physical)
}

/** The eyebrows of a figure in the hair colour a little towards the skin (without a hair colour they keep their texture). */
export function eyebrowMaterial(mesh: StandardMesh, hair: THREE.Color | undefined, skin: THREE.Color, soft = false): void {
  mesh.material = mesh.material.clone()
  if (hair) browColour(mesh.material, hair.clone().lerp(skin, soft ? BROW_SOFT_TO_SKIN : BROW_TO_SKIN), soft ? BROW_SOFT_ALPHA : BROW_ALPHA)
  mesh.castShadow = false
}

/**
 * The hair of a figure: the dense core keeps the mesh (tinted to the hair colour), and a copy shares its skeleton and draws the thin strand ends
 * and the hairline blended over it. Returns the copy, which the caller adds next to the mesh.
 */
export function hairLayers(mesh: StandardMesh, hair: THREE.Color | undefined, textureMean: THREE.Color | null | undefined): StandardMesh {
  mesh.material = mesh.material.clone()
  tint(mesh.material, hair, textureMean)
  const edge = mesh.clone() as StandardMesh // shares the skeleton of the model
  edge.material = mesh.material.clone()
  Object.assign(edge.material, { alphaTest: HAIR_EDGE, alphaToCoverage: false, transparent: true, depthWrite: false })
  edge.renderOrder = 1
  edge.castShadow = false
  return edge
}

/** The shirt's material with the number printed on the back (shader on the rest position: the shirt has no texture coordinates yet). */
export function numberOnShirt(material: THREE.MeshStandardMaterial, number: number | null, plate: THREE.Vector4, textures: THREE.Texture[]): THREE.MeshStandardMaterial {
  if (number == null) return material
  const map = numberTexture(String(number))
  textures.push(map)
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, { numberMap: { value: map }, numberPlate: { value: plate } })
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vRest;\nvarying float vBack;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvRest = position;\nvBack = normal.z;')
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vRest;\nvarying float vBack;\nuniform sampler2D numberMap;\nuniform vec4 numberPlate;')
      .replace('#include <color_fragment>', `#include <color_fragment>
        vec2 numberUv = vec2(0.5 - vRest.x / (2.0 * numberPlate.x), 0.5 + (vRest.y - numberPlate.y) / (2.0 * numberPlate.z));
        if (vBack < -0.25 && numberUv.x > 0.0 && numberUv.x < 1.0 && numberUv.y > 0.0 && numberUv.y < 1.0) {
          vec4 digit = texture2D(numberMap, numberUv);
          diffuseColor.rgb = mix(diffuseColor.rgb, digit.rgb, digit.a);
        }`)
  }
  material.customProgramCacheKey = () => 'matchspace-template-shirt-number'
  return material
}
