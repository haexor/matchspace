// The template figure (tools/template_build.py): one body built from MakeHuman data per body preset, with face, hair styles and garments as meshes
// of their own. Same interface as the previous figure (avatar.js): a factory whose create(kit, number, seed, look, outfit, who) returns { root, setPose, dispose }.
import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import * as SkeletonUtils from 'three/addons/utils/SkeletonUtils.js'
import type { Layer } from '~/lib/query'
import { fabricMaterial, skinMaterial, withKnitUv } from './fabric'
import { addThickness, withSkinLight } from './skin-light'
import { collarBand, withCollarBand } from './collar.js'
import { garmentUv } from './garment-uv.js'
import { bootMaterial } from './garments.js'
import { tuckUnder } from './garment-tuck'
import { attachCloth, isClothNode } from './cloth/cloth-figure'
import { CREASE_BONES, CREASE_JOINTS, creaseAttribute, jointBends, withCreases } from './creases'
import { setStandardFace, stageFaceTextures } from './face'
import type { FaceTextures } from './face'
import { disposeFigure } from './figure-dispose'
import { curlFingers, measureSkull, poseDriver } from './pose-driver'
import { trunkShape } from './trunk-clearance'
import type { SetPose } from './pose-driver'
import { presetFor, scenePresets } from './presets'
import type { BodyModel } from './body-model'
import { hiddenGarments, sleevesOf } from './sleeves'
import type { PresetListing, SceneTeams } from './presets'
import { eyebrowMaterial, hairLayers, isSkinned, meanColour, numberOnShirt, prepareMaterials, tint, withFace } from './template-materials'
import type { StandardMesh } from './template-materials'

/** Colours of a figure (looks.js avatarFor): the team kit, optional hair colour and hair style (looks.hair, tools/hair_style.py). */
export interface AvatarKit {
  shirt: THREE.Color
  shorts: THREE.Color
  socks: THREE.Color
  hair?: THREE.Color
  hairStyle?: string
}

/** The player's face of the image-AI front view (looks.js faceOf): image url, its rectangle in texture coordinates (u0, v0, u1, v1), skin
 *  colour; target: the skin tone measured in the video (looks.skinVideo), to which the face's skin is brought. */
export interface AvatarFace {
  url: string
  rect: THREE.Vector4
  skin: THREE.Color | null
  target?: THREE.Color | null
}

/** The part of a player's look (looks.js lookOf) the template reads; the previous figure (avatar.js) reads more of it. */
export interface AvatarLook {
  skin?: THREE.Color | null
  face?: AvatarFace | null
  /** The video texture keeps the real print: no second number on top. */
  printKept?: boolean
}

/** What the player wears in addition (tools/kit_player.py): colours of base layer, gloves and boots, absent when not worn. */
export interface AvatarVariant {
  baseLayer?: THREE.ColorRepresentation
  gloves?: THREE.ColorRepresentation
  boots?: THREE.ColorRepresentation
}

/**
 * Clothing of a figure (looks.js outfitOf): `flat` plain team colours, or a kit sheet (looks.js kitFor: `texture` with the player's number
 * printed on the back, its `boxes`, `shape` and `size`); `variant` in both cases.
 */
export interface AvatarOutfit {
  flat?: Pick<AvatarKit, 'shirt' | 'shorts' | 'socks'>
  variant?: AvatarVariant
  texture?: THREE.Texture
  boxes?: object
  shape?: unknown
  size?: [number, number]
  /** 'long' dresses the long-sleeved shirt (looks.kit.teams.<team>.sleeves). */
  sleeves?: string
}

/** Who the figure is: its own figure (girth class) or else its team chooses the body preset. */
export interface AvatarWho {
  team?: string
  /** `entities[].figure`: the preset of the player's girth class (tools/body_girth.py). */
  figure?: string | null
  /** Standard face to show (looks.js standardFaceOf): the body's morph target `face_<name>` at full weight. */
  face?: string | null
}

/** One figure: its root in the scene, the pose of a frame, and dispose (takes it out of the scene and releases what it made for itself). */
export interface Avatar {
  root: THREE.Group
  setPose: SetPose
  dispose: () => void
}

/** Creates figures (template and previous figure alike; the previous one ignores `who`). A factory belongs to one stage. */
export interface AvatarFactory {
  create: (kit: AvatarKit, number: number | null, seed?: string | number, look?: AvatarLook | null, outfit?: AvatarOutfit | null,
    who?: AvatarWho | null) => Avatar
  /** Releases what the factory keeps for its stage (the template's face textures) when the stage is torn down; figures dispose themselves. */
  dispose?: () => void
  /** Resolves once the textures the figures made so far asked for have arrived (the fidelity report renders only complete figures). */
  settled?: () => Promise<void>
  /** The body model of a preset (feature 026, presets.json), null when the preset has none (built before it). */
  bodyModel?: (preset: string) => BodyModel | null
}

const HAIR_STYLE = 'short' // without a measured style (looks.hair, tools/hair_style.py)
// Shirt number on the back: half width, height of the centre above the hips as a share of hips to shoulders, half height (m, rest pose)
const NUMBER = { halfWidth: 0.11, centre: 0.55, halfHeight: 0.11 }


interface PresetSettings {
  /** Garments wear the team's kit sheet where there is one (false: team colours). */
  useSheet?: boolean
  layer?: Layer
  /** The face textures of the stage (shared by the presets of one factory). */
  faces: FaceTextures
  /** The garments get the cloth (feature 025, QualityEffects.cloth) where the preset has cloth meshes; a ClothScene moves them. */
  cloth?: boolean
  /** The preset's body model (feature 026), null when it was built before it. */
  bodyModel?: BodyModel | null
}

/**
 * The skull the arms are kept out of (head-clearance.ts), or null. A preset with a body model needs none: the scene build corrects every
 * player's motion with that model (tools/body_collision.py), arms against the head included, so the viewer draws the corrected body
 * without a second correction of its own. A preset built before the body model keeps the skull check.
 */
export function skullFor<T>(bodyModel: BodyModel | null | undefined, measure: () => T | null): T | null {
  return bodyModel ? null : measure()
}

/** The garments that fold at the joints (boots and gloves do not), with the crease attribute of creases.ts on their geometry. */
function addCreases(meshes: Record<string, StandardMesh>): void {
  for (const m of Object.values(meshes)) {
    if (!m.name.startsWith('Garment_') || m.name === 'Garment_boots' || m.name === 'Garment_gloves') continue
    const skinned = m as unknown as THREE.SkinnedMesh
    const bones = skinned.skeleton.bones
    const boneIndex = Object.fromEntries(bones.map((b, i) => [b.name, i]))
    const head = (bone: string) => {
      const i = boneIndex[bone]
      if (i === undefined) return new THREE.Vector3(1e6, 1e6, 1e6)
      const rest = skinned.skeleton.boneInverses[i]!.clone().invert() // the bone's rest matrix in the bind space
      return new THREE.Vector3().setFromMatrixPosition(rest).applyMatrix4(skinned.bindMatrixInverse)
    }
    const joints = CREASE_JOINTS.map((j) => head(CREASE_BONES[j][1]))
    m.geometry.setAttribute('crease', new THREE.BufferAttribute(creaseAttribute(m.geometry, boneIndex, joints), 3))
  }
}

/** One preset (`name`, for the figures' `root.userData.preset`): the loaded model prepared for driving, and a create function. */
async function loadPreset(name: string, url: string, physical: boolean, { useSheet = true, layer = 'both', faces, cloth: clothMotion = false, bodyModel = null }: PresetSettings) {
  const gltf = await new GLTFLoader().loadAsync(url)
  const template = gltf.scene
  template.updateMatrixWorld(true)
  const meshes: Record<string, StandardMesh> = {}
  template.traverse((o) => { if (isSkinned(o)) meshes[o.name] = o })
  const body = meshes.Body
  if (!body) throw new Error(`${url}: no Body mesh`)
  const shared = new Set<THREE.Material>(Object.values(meshes).map((m) => m.material)) // every figure of this preset uses them
  prepareMaterials(meshes, body, physical)
  if (physical) addCreases(meshes) // bend-driven creases of the garments (creases.ts), on the shared geometries once per preset
  const driver = poseDriver(template)
  // the trunk as shirt and shorts draw it, to keep forearms and hands out of it (027 US4)
  const trunk = trunkShape(body, [body, ...['Garment_shirt', 'Garment_shirtLong', 'Garment_shorts'].flatMap((n) => (meshes[n] ? [meshes[n]] : []))])
  curlFingers(template)
  const skull = skullFor(bodyModel, () => measureSkull(template, body, Object.values(meshes).filter((m) => m.name.startsWith('Hair_'))))
  const skinMean = meanColour(body.material.map)
  const textureMean: Record<string, THREE.Color | null> = {} // typical colour of the hair textures, for tinting them to the player's hair colour
  for (const m of Object.values(meshes)) if (m.name.startsWith('Hair_')) textureMean[m.name] = meanColour(m.material.map, 0.5)
  const { rest } = driver
  const plate = new THREE.Vector4(NUMBER.halfWidth, rest.Hips!.p.y + NUMBER.centre * (rest.LeftArm!.p.y - rest.Hips!.p.y), NUMBER.halfHeight, 1)

  // physical (fx=1): knitted fabric with stitch relief and sheen (fabric.ts); otherwise plain cloth
  const cloth = (colour: THREE.ColorRepresentation) => (physical ? fabricMaterial({ color: colour }) : new THREE.MeshStandardMaterial({ color: colour, roughness: 0.85, metalness: 0 }))
  // Where the kit sheet lies on the garments (garment-uv.js): the sleeve from the shoulder joint over half the upper arm, as tools/template_garments.py cuts it;
  // the long sleeve (Garment_shirtLong) down to 4 mm before the wrist joint, where the build ends it
  type SleeveBox = { from: THREE.Vector3, dir: THREE.Vector3, length: number }
  const sleeve: Record<string, SleeveBox> = {}, sleeveLong: Record<string, SleeveBox> = {}
  for (const [side, s] of [['Left', 'l'], ['Right', 'r']]) {
    sleeve[s!] = { from: rest[side + 'Arm']!.p, dir: driver.restDir[side + 'Arm']!, length: 0.5 * rest[side + 'ForeArm']!.p.distanceTo(rest[side + 'Arm']!.p) }
    sleeveLong[s!] = { ...sleeve[s!], length: rest[side + 'Hand']!.p.distanceTo(rest[side + 'Arm']!.p) - 0.004 }
  }
  const sheetCtx = { sleeve, wristX: rest.LeftHand!.p.x, shortsSpan: 0.86 } // shortsSpan: the hem of the shorts stays inside the drawn shorts of the sheet
  const sheetCtxOf: Record<string, typeof sheetCtx> = { Garment_shirtLong: { ...sheetCtx, sleeve: sleeveLong } }
  // Football boots (tools/template_garments.py football_boots): studs below the floor, a thin plate up to BOOT.sole, laces along the instep
  const BOOT = { studs: 0.0005, sole: 0.012, laces: 0.045, laceWidth: 0.017 }
  const bootZones = (colour: THREE.ColorRepresentation) => {
    const c = new THREE.Color(colour), light = 0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b > 0.35
    return { studs: BOOT.studs, height: BOOT.sole, laces: BOOT.laces, footX: Math.abs(rest.LeftFoot!.p.x), laceWidth: BOOT.laceWidth, sole: light ? '#262626' : '#8a8a8a' }
  }
  // Garments with texture coordinates for a kit sheet, once per garment and sheet layout (the teams' sheets differ, the players of a team share one)
  const sheetGeometry = new Map<object | undefined, Map<string, THREE.BufferGeometry>>()
  function onSheet(name: string, source: THREE.BufferGeometry, kit: AvatarOutfit): THREE.BufferGeometry { // name: the mesh (Garment_…)
    let byLayout = sheetGeometry.get(kit.boxes)
    if (!byLayout) sheetGeometry.set(kit.boxes, (byLayout = new Map()))
    let g = byLayout.get(name)
    if (!g) {
      g = source.index ? source.toNonIndexed() : source.clone()
      const ctx = sheetCtxOf[name] ?? sheetCtx
      // the shirt's collar: the rib of the sheet as a band along the neck opening (collar.js collarBand), the torso mapping below it
      const band = SHEET[name] === 'shirt' ? collarBand(g, kit, ctx) : null
      g.setAttribute('uv', new THREE.BufferAttribute(garmentUv(SHEET[name]!, g, kit, { ...ctx, collar: band }), 2))
      if (band) {
        g.setAttribute('collarUv', new THREE.BufferAttribute(band.uv, 4))
        g.setAttribute('collarBand', new THREE.BufferAttribute(Float32Array.from({ length: band.depth.length * 2 }, (_, k) => (k % 2 ? band.back[k >> 1]! : band.depth[k >> 1]!)), 2))
      }
      // no shade() of the previous figure: it darkens the bottom rim of the shirt per vertex, which the long triangles at the sides of these
      // garments drew up into dark wedges; the hems are real here and the shadow of the shirt on the shorts comes from the build
      if (!g.attributes.color) g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(g.attributes.position!.count * 3).fill(1), 3))
      if (physical) withKnitUv(g)
      byLayout.set(name, g)
    }
    return g
  }
  const SHEET: Record<string, string> = { Garment_shirt: 'shirt', Garment_shirtLong: 'shirt', Garment_shorts: 'shorts', Garment_socks: 'socks' }
  const shirtMaterial = (colour: THREE.ColorRepresentation, number: number | null, textures: THREE.Texture[]) => numberOnShirt(cloth(colour), number, plate, textures)

  /**
   * kit: { shirt, shorts, socks } as THREE.Color, optional hair (colour) and hairStyle (looks.js avatarFor); look: the player's look, its skin
   * colour tints the skin (looks.js lookOf); number: shirt number or null; outfit: { flat?, variant: { baseLayer,
   * gloves, boots } } (what the player wears in addition, tools/kit_player.py) and, with a kit sheet, { texture, boxes, shape, size, sleeves }
   * (looks.js kitFor: the sheet with the player's number printed on the back; sleeves 'long' dresses the long-sleeved shirt). Without a sheet the
   * garments wear the team colours.
   */
  function create(kit: AvatarKit, number: number | null, _seed?: string | number, look: AvatarLook | null = null, outfit: AvatarOutfit | null = null,
    standardFace: string | null = null): Avatar {
    const root = new THREE.Group()
    root.userData.preset = name // read by the penetration check (figure-check.ts)
    const model = SkeletonUtils.clone(template)
    root.add(model)
    const variant = outfit?.variant ?? {}
    const colours = outfit?.flat ?? kit
    const sheet = useSheet && outfit && !outfit.flat && outfit.texture ? outfit : null // the team's kit sheet with this player's number (looks.js kitFor)
    const drop: THREE.Object3D[] = [], add: Array<[THREE.Object3D, THREE.Object3D]> = []
    const clothNodes = new Map<string, THREE.SkinnedMesh>() // the template's cloth meshes (feature 025): never drawn
    const textures: THREE.Texture[] = [] // made for this figure (the kit sheet belongs to looks.js, the face to faceTexture)
    const face = look?.face ?? null
    // with the face of the front view the rest of the skin takes the face's colour, so they meet without a seam; a tone measured in the
    // video wins for both (the face is brought to it)
    const skin = face?.target ?? face?.skin ?? look?.skin ?? null
    const hairMesh = `Hair_${meshes[`Hair_${kit.hairStyle}`] ? kit.hairStyle : HAIR_STYLE}`
    const hidden = hiddenGarments(sleevesOf(outfit), Object.keys(meshes)) // the shirt of the kit's sleeve length (sleeves.ts)
    model.traverse((o) => {
      if (!isSkinned(o)) return
      if (isClothNode(o)) { clothNodes.set(o.name, o); drop.push(o); return }
      // view layers (helper view): 'skin' without garments, 'cloth' only the garments
      if (layer === 'skin' ? o.name.startsWith('Garment_') : layer === 'cloth' && !o.name.startsWith('Garment_')) { drop.push(o); return }
      if (hidden.has(o.name)) { drop.push(o); return }
      if (physical && o.name.startsWith('Garment_') && o.name !== 'Garment_boots') withKnitUv(o.geometry) // shared by all players; added once
      o.frustumCulled = false
      o.castShadow = true // no receiveShadow: with the stage lights the figure shadowing itself gives a scaly pattern (shadow acne)
      if (o.name.startsWith('Hair_')) {
        if (o.name !== hairMesh) { drop.push(o); return }
        add.push([o.parent!, hairLayers(o, kit.hair, textureMean[o.name])])
      } else if (o.name === 'Eyebrows') {
        // also with a face image: its own brows are a smear over the forehead, the image is lifted there instead (withFace)
        eyebrowMaterial(o, kit.hair, skin ?? skinMean!, Boolean(face))
      } else if (o.name === 'Body') {
        o.material = physical ? skinMaterial(o.material) : o.material.clone()
        tint(o.material, skin, skinMean)
        if (face) withFace(o.material, face, faces)
        else if (standardFace) setStandardFace(o, standardFace)
        if (physical) { addThickness(o); withSkinLight(o.material) } // light entering the skin (022 US2), after the face
      } else if (sheet && SHEET[o.name]) {
        o.geometry = onSheet(o.name, o.geometry, sheet)
        o.material = physical ? fabricMaterial({ map: sheet.texture, vertexColors: true }) : new THREE.MeshStandardMaterial({ map: sheet.texture, vertexColors: true, roughness: 0.85, metalness: 0 })
        if (o.geometry.attributes.collarBand) withCollarBand(o.material)
      } else if (o.name === 'Garment_shirt' || o.name === 'Garment_shirtLong') {
        o.material = shirtMaterial(colours.shirt, look?.printKept ? null : number, textures)
      } else if (o.name === 'Garment_shorts') {
        o.material = cloth(colours.shorts)
        o.material.vertexColors = Boolean(o.geometry.attributes.color) // shadow of the shirt hem (tools/template_garments.py)
      } else if (o.name === 'Garment_socks') {
        o.material = cloth(colours.socks)
      } else if (o.name === 'Garment_boots') {
        o.material = bootMaterial(variant.boots ?? '#202020', bootZones(variant.boots ?? '#202020'))
      } else if (o.name === 'Garment_baseLayer') {
        if (variant.baseLayer) o.material = cloth(new THREE.Color(variant.baseLayer)); else drop.push(o)
      } else if (o.name === 'Garment_gloves') {
        if (variant.gloves) o.material = cloth(new THREE.Color(variant.gloves)); else drop.push(o)
      } else if (o.name === 'Eyes' || o.name === 'Eyelashes') {
        o.castShadow = false
      }
    })
    for (const o of drop) o.removeFromParent()
    for (const [parent, o] of add) parent.add(o)
    // the shorts move with the shirt where it covers them (garment-tuck.ts)
    const worn = new Map<string, THREE.SkinnedMesh>()
    model.traverse((o) => { if (isSkinned(o) && o.name.startsWith('Garment_')) worn.set(o.name, o) })
    const shirtMesh = worn.get('Garment_shirt') ?? worn.get('Garment_shirtLong'), shortsMesh = worn.get('Garment_shorts')
    if (shirtMesh && shortsMesh) tuckUnder(shortsMesh, shirtMesh)
    // the cloth of shirt and shorts (feature 025), off until a ClothScene of the page moves it
    if (clothMotion && layer !== 'skin') {
      const figure = attachCloth(root, worn, clothNodes)
      if (figure) root.userData.cloth = figure
    }
    const { setPose: drive } = driver.attach(model, root, { skull, trunk })
    const bends: Array<{ value: Float32Array }> = []
    if (physical) {
      model.traverse((o) => {
        if (isSkinned(o) && o.name.startsWith('Garment_') && o.geometry.attributes.crease) bends.push(withCreases(o.material as THREE.Material))
      })
    }
    const bend = new Float32Array(CREASE_JOINTS.length)
    const setPose: SetPose = (P, J) => {
      drive(P, J)
      if (!bends.length) return
      jointBends(P, J, bend)
      for (const b of bends) b.value.set(bend)
    }
    // the garment geometries on a kit sheet are shared by the players of a team (onSheet) and stay with the preset
    return { root, setPose, dispose: () => disposeFigure(root, { shared, textures }) }
  }
  return { create }
}

/**
 * Factory of the template figure: presets (web/models/player/presets.json, written by tools/template_build.py) and the folder of the models.
 * teams: `meta.teams` of the scene, which preset each team wears (presets.ts); figures: the presets the players name themselves
 * (`entities[].figure`); only those presets are loaded. physical (fx=1): knitted
 * fabric and physical skin (fabric.ts); false: plain materials.
 */
export async function loadTemplate({ presets, base, physical = true, teams = {}, figures = [], kit = true, layer = 'both', cloth = false }: {
  presets: PresetListing
  base: string
  physical?: boolean
  teams?: SceneTeams
  figures?: readonly (string | null | undefined)[]
  kit?: boolean
  layer?: Layer
  /** The garments carry the cloth (QualityEffects.cloth); the page's ClothScene moves it. */
  cloth?: boolean
}): Promise<AvatarFactory> {
  const name = presets?.default
  if (!presets?.built?.[name]) throw new Error(`template preset ${name} is not built`)
  const built = presets.built
  // the presets this scene's teams wear (presets.ts): the own youth by default, the referee an adult, others as `teams.<team>.figure` says
  const names = scenePresets(teams, presets, figures)
  const faces = stageFaceTextures() // one set for the factory, so one for its stage
  const settings = { useSheet: kit, layer, faces }
  // a preset that cannot be loaded does not take the others with it: its teams wear the default preset (which must load)
  const results = await Promise.all(names.map(async (n) => {
    try { return [n, await loadPreset(n, `${base}${built[n]!.file}`, physical, { ...settings, cloth, bodyModel: built[n]!.bodyModel ?? null })] as const } catch (err) {
      if (n === name) throw err
      console.warn(`template preset ${n} not loaded, the default is used instead`, err)
      return null
    }
  }))
  const loaded = new Map(results.filter((r) => r !== null))
  /** As the factory of one preset, plus who: { team, figure } of the figure, which chooses the preset. */
  function create(kit: AvatarKit, number: number | null, seed?: string | number, look?: AvatarLook | null, outfit?: AvatarOutfit | null, who: AvatarWho | null = null): Avatar {
    return (loaded.get(presetFor(who?.team, teams, presets, who?.figure)) ?? loaded.get(name)!).create(kit, number, seed, look, outfit, who?.face ?? null)
  }
  return { create, dispose: () => faces.dispose(), settled: () => faces.settled(), bodyModel: (preset) => built[preset]?.bodyModel ?? null }
}
