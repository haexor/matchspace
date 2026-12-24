// Body model: a movable human model that follows the 20 joints of a player.
//
// Model: models/player/player.glb, built from "Universal Base Characters" by Quaternius (CC0, see
// models/player/LICENSE.txt). It is an adult, very muscular body; here it is reshaped once on loading
// into a slimmer teenager and dressed (shirt, shorts, socks, boots as a layer applied to
// the surface). The model only supplies the shape. The colours come, where available, per player from the
// video (looks.png of the scene, tools/veo_looks.py); otherwise from the team colours.
//
// The match data supply joint positions, the model needs rotations per bone. Each bone
// is therefore rotated so that it points from its own joint to the next; the twist about its
// own axis comes from the torso and, for a bent knee or elbow, from the bend plane. The
// bone lengths of the model are set to those of the player so that feet and hands land where
// the data have them.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import * as SkeletonUtils from 'three/addons/utils/SkeletonUtils.js';
import { PAD, partOf, reshape, dress } from './avatar-body.js';
import { garmentBases, dressUp, smoothField, EDGE_SMOOTHING } from './garments.js';
import { lookCoordinates, LOOK_GLSL, LOOK_VERTEX, LOOK_PASS, lookUniforms } from './avatar-look.js';
import { disposeFigure } from './figure-dispose';
import { BONE, curlFingers, measureSkull, poseDriver } from './pose-driver';
import { numberTexture } from './props.js';

const v1 = new THREE.Vector3();
const SKIN = new THREE.Color(0xd8a583), BOOT = new THREE.Color(0x141414);
const HAIR_COLOURS = [0x2a1c13, 0x3b2a1b, 0x4c3521, 0x6a4b2c, 0x8a6a3f, 0x1b1613].map((c) => new THREE.Color(c));
const HAIR_STYLES = ['Hair_SimpleParted', 'Hair_SimpleParted', 'Hair_Buzzed'];

function hash(text) {
  let h = 2166136261;
  for (const c of String(text)) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
  return h >>> 0;
}

// The model's hairstyles stand off the skull by up to 4 cm at the crown and look like a beehive. Every hair point that is further than HAIR_THICKNESS
// from the head of the body mesh is pulled to this thickness towards the head: the hairstyle sits close to the skull, its shape (hairline, sides) stays.
const HAIR_THICKNESS = 0.012;   // m
const HAIR_BOTTOM = 1.675;   // m: lowest hair edge at the nape; the points of the hairstyle below it are cut off straight (otherwise a dark jagged line on the nape)
const HEAD_FROM = 1.6;   // m: from this height (rest pose) body points count as head
// The hairstyle extends over the ear at the sides (strands at the ear, a second ear-shaped shape in the mesh): triangles with a point in the ear area are dropped,
// the ear of the head stays free. Dimensions in m, rest pose: distance from the mid-plane, height from-to, z from-to.
const EAR_CLEAR = { x: 0.062, y: [1.64, 1.735], z: [-0.055, 0.045] };
function clearEars(geometry) {
  const position = geometry.attributes.position, index = geometry.index;
  if (!index) return;
  const keep = [];
  for (let t = 0; t < index.count; t += 3) {
    let inEar = false;
    for (let k = 0; k < 3; k++) {
      const v = index.getX(t + k), x = Math.abs(position.getX(v)), y = position.getY(v), z = position.getZ(v);
      if (x > EAR_CLEAR.x && y > EAR_CLEAR.y[0] && y < EAR_CLEAR.y[1] && z > EAR_CLEAR.z[0] && z < EAR_CLEAR.z[1]) inEar = true;
    }
    if (!inEar) keep.push(index.getX(t), index.getX(t + 1), index.getX(t + 2));
  }
  geometry.setIndex(keep);
}

function hugHead(hair, body) {
  clearEars(hair.geometry);
  const bp = body.geometry.attributes.position, head = [];
  for (let i = 0; i < bp.count; i++) if (bp.getY(i) > HEAD_FROM && Math.abs(bp.getX(i)) < 0.13) head.push(new THREE.Vector3().fromBufferAttribute(bp, i));
  const position = hair.geometry.attributes.position, p = new THREE.Vector3(), d = new THREE.Vector3();
  for (let i = 0; i < position.count; i++) {
    p.fromBufferAttribute(position, i);
    let best = Infinity, near = null;
    for (const q of head) { const l = p.distanceToSquared(q); if (l < best) { best = l; near = q; } }
    const dist = Math.sqrt(best);
    if (dist > HAIR_THICKNESS) { d.subVectors(p, near).multiplyScalar(HAIR_THICKNESS / dist); position.setXYZ(i, near.x + d.x, near.y + d.y, near.z + d.z); }
    if (position.getY(i) < HAIR_BOTTOM) position.setY(i, HAIR_BOTTOM);
  }
  position.needsUpdate = true;
  hair.geometry.computeVertexNormals();
  hair.geometry.computeBoundingBox();
  hair.geometry.computeBoundingSphere();
}

/**
 * options.layer: view layers (helper view): 'skin' shows the body without clothing (skin colour, without fabric padding), 'cloth' only the garments (shirt, shorts, socks, boots).
 * options.kit: clothing as separate shells is the default; false shows the old body texture instead of the kit sheet (garments.js).
 * @param {string} url
 * @param {{ kit?: boolean, layer?: 'both' | 'skin' | 'cloth' | null}} [options]
 * @returns {Promise<import('./template').AvatarFactory>}
 */
export async function loadAvatars(url, options = {}) {
  const KIT = options.kit ?? true;
  const LAYER = options.layer ?? null;
  const gltf = await new GLTFLoader().loadAsync(url);
  const template = gltf.scene;
  template.updateMatrixWorld(true);
  const all = [];
  template.traverse((o) => { if (o.isSkinnedMesh) all.push(o); });
  const hairs = all.filter((m) => m.name.startsWith('Hair_'));
  const body = all.find((m) => m.geometry.attributes.position.count > 4000 && !m.name.startsWith('Hair_'));
  const brows = all.find((m) => m.name.startsWith('Eyebrows')), eyes = all.find((m) => m.name.startsWith('Eyes'));
  reshape(template, all);
  const templateMaterials = all.map((m) => m.material);      // shared by every figure, as are the template's geometries and textures

  const driver = poseDriver(template);
  const { rest, restDir, shoulderY, shoulderHalf } = driver;

  // Equipment as four fields per surface point (metres, positive = covered): shirt, shorts, socks, boot.
  // They are tied to the position in the rest pose and run continuously across joints; the hems lie where
  // a field crosses zero, and are computed per pixel. Order: shirt over shorts over boot over socks.
  const kneeY = rest.LeftLeg.p.y, thigh = rest.LeftUpLeg.p.y - kneeY;
  const shortsHem = kneeY + 0.33 * thigh, sockTop = kneeY - 0.075, bootTop = rest.LeftFoot.p.y + 0.03, waist = rest.Hips.p.y + 0.005, collar = rest.Neck.p.y + 0.018;
  const sleeve = {};
  for (const [side, s] of [['Left', 'l'], ['Right', 'r']]) sleeve[s] = { from: rest[side + 'Arm'].p, dir: restDir[side + 'Arm'], length: 0.52 * rest[side + 'ForeArm'].p.distanceTo(rest[side + 'Arm'].p) };
  function fields(bone, x, y, z, out, o) {
    const part = partOf(bone), side = part.slice(-1);
    let shirt = -1, shorts = -1, more = 0;
    if (part === 'neck' || part === 'torso') {
      const neckline = collar + 0.55 * Math.abs(x) + 0.3 * Math.min(0.06, Math.max(0, rest.Neck.p.z - z)) - y;   // closed higher at the back
      shirt = Math.min(neckline, y - waist);
      shorts = waist + 0.1 - y;
    } else if (part.startsWith('upperarm')) {
      shirt = sleeve[side].length - v1.set(x, y, z).sub(sleeve[side].from).dot(sleeve[side].dir);
      more = PAD.sleeve - PAD.shirt;
    } else if (part.startsWith('thigh')) {
      shorts = y - shortsHem;
      shirt = y - waist;
      more = (PAD.shortsHem - PAD.shorts) * Math.min(1, Math.max(0, (waist - y) / (waist - shortsHem)));
    }
    const leg = part.startsWith('thigh') || part.startsWith('calf') || part.startsWith('foot');
    out[o] = shirt; out[o + 1] = shorts; out[o + 2] = leg ? sockTop - y : -1; out[o + 3] = leg ? bootTop - y : -1;
    return more;
  }
  const position = body.geometry.attributes.position, skinIndex = body.geometry.attributes.skinIndex, skinWeight = body.geometry.attributes.skinWeight;
  const wear = new Float32Array(position.count * 4), extra = new Float32Array(position.count);
  for (let i = 0; i < position.count; i++) {
    let best = 0;
    for (let k = 1; k < 4; k++) if (skinWeight.getComponent(i, k) > skinWeight.getComponent(i, best)) best = k;
    extra[i] = fields(body.skeleton.bones[skinIndex.getComponent(i, best)].name, position.getX(i), position.getY(i), position.getZ(i), wear, i * 4);
  }
  // Where the shirt number sits (rest pose): half width, centre in height, half height
  const plate = new THREE.Vector4(0.13, (shoulderY + rest.Hips.p.y) / 2 + 0.05, 0.13, 1);
  if (KIT) {      // Smooth the fields: shells and body colour share the same smooth edge (the mesh is coarse, otherwise the zero line follows the triangle edges)
    for (let c = 0; c < 4; c++) {
      const channel = smoothField(body.geometry, Float32Array.from({ length: position.count }, (_, i) => wear[i * 4 + c]), EDGE_SMOOTHING);
      for (let i = 0; i < position.count; i++) wear[i * 4 + c] = channel[i];
    }
  }
  if (LAYER !== 'skin') dress(body, wear, extra, !KIT);      // Kit shells add thickness themselves: under them the muscle relief is only smoothed; bare: without padding and smoothing under the fabric
  body.geometry.setAttribute('wear', new THREE.BufferAttribute(wear, 4));
  for (const h of hairs) hugHead(h, body);
  const skull = measureSkull(template, body, hairs);
  lookCoordinates(template, [body, ...hairs], body, 0.035);
  const kitBases = KIT ? garmentBases(body, { sleeve, wristX: rest.LeftHand.p.x }) : null;

  curlFingers(template);
  template.updateMatrixWorld(true);

  const blank = new THREE.DataTexture(new Uint8Array([0, 0, 0, 0]), 1, 1);
  blank.needsUpdate = true;
  // Body: skin and equipment coloured according to the fields; the shirt number is printed onto the shirt.
  function bodyMaterial(kit, number, look, textures) {
    const material = new THREE.MeshStandardMaterial({ roughness: 0.78, metalness: 0 });
    const numberMap = number === null ? blank : numberTexture(String(number));
    if (number !== null) textures.push(numberMap);
    const uniforms = { numberMap: { value: numberMap }, plate: { value: number === null ? new THREE.Vector4(1, 0, 1, 0) : plate },
      kitSkin: { value: kit.skin ?? SKIN }, kitShirt: { value: kit.shirt }, kitShorts: { value: kit.shorts }, kitSock: { value: kit.socks }, kitBoot: { value: BOOT },
      backMap: { value: look?.back?.map ?? blank }, backCell: { value: look?.back?.cell ?? new THREE.Vector4(0, 0, 1, 1) }, backY: { value: look?.back?.y ?? 0 }, backSize: { value: look?.back?.size ?? new THREE.Vector2(1, 1) },
      lookSkin: { value: look?.skin ?? kit.skin ?? SKIN },
      ...(look ? lookUniforms(look) : {}) };
    const SKIN_BAND = KIT && look?.skin && LAYER !== 'skin';      // Strip under hem and sleeve edge: the video has the colour of the clothing in the skin there, the shells end a little higher; it gets the player's skin colour
    // With video texture: colour from there (the light of match day is already in it, hence slightly brightened); otherwise team colours per garment
    const colour = LAYER === 'skin' ? 'vec3 kitColour = kitSkin;' : look ? `vec3 kitColour = lookColour() * 1.15;${SKIN_BAND ? `
          float cloth = max(max(vWear.x, vWear.y), max(vWear.z, vWear.w));
          kitColour = mix(kitColour, lookSkin * 1.15, smoothstep(-0.07, -0.015, cloth) * (1.0 - smoothstep(-0.015, 0.0, cloth)));` : ''}` : `vec3 kitColour = mix(kitSkin, kitSock, covered(vWear.z));
          kitColour = mix(kitColour, kitBoot, covered(vWear.w));
          kitColour = mix(kitColour, kitShorts, covered(vWear.y));
          kitColour = mix(kitColour, kitShirt, covered(vWear.x));`;
    material.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, uniforms);
      shader.vertexShader = shader.vertexShader
        .replace('#include <common>', `#include <common>\nattribute vec4 wear; varying vec4 vWear; varying vec3 vRest; varying float vBack;\n${look ? LOOK_VERTEX : ''}`)
        .replace('#include <begin_vertex>', `#include <begin_vertex>\nvWear = wear; vRest = position; vBack = normal.z;\n${look ? LOOK_PASS : ''}`);
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <common>', `#include <common>
          varying vec4 vWear; varying vec3 vRest; varying float vBack;
          uniform sampler2D numberMap, backMap; uniform vec4 plate, backCell; uniform float backY; uniform vec2 backSize; uniform vec3 kitSkin, kitShirt, kitShorts, kitSock, kitBoot, lookSkin;
          float covered(float d) { return smoothstep(-0.5, 0.5, d / max(fwidth(d), 1e-5)); }
          ${look ? LOOK_GLSL : ''}`)
        .replace('#include <color_fragment>', `${colour}
          vec2 plateUv = vec2(0.5 - vRest.x / (2.0 * plate.x), 0.5 + (vRest.y - plate.y) / (2.0 * plate.z));
          if (plate.w > 0.5 && vBack < -0.25 && vWear.x > 0.0 && plateUv.x > 0.0 && plateUv.x < 1.0 && plateUv.y > 0.0 && plateUv.y < 1.0) {
            vec4 digit = texture2D(numberMap, plateUv);
            kitColour = mix(kitColour, digit.rgb, digit.a);
          }
          ${LAYER === 'cloth' ? 'if (max(max(vWear.x, vWear.y), max(vWear.z, vWear.w)) <= 0.0) discard;' : ''}
          ${look?.back && LAYER !== 'skin' ? `
          // Back part from the photo (number sharp): same back crop as the photo, soft edge, only on the back of the shirt
          vec2 bu = vec2(0.5 - vRest.x / (2.0 * backCell.w), 0.5 + (vRest.y - backY) / (2.0 * backCell.w));
          if (bu.x > 0.0 && bu.x < 1.0 && bu.y > 0.0 && bu.y < 1.0) {
            float edge = min(min(bu.x, 1.0 - bu.x), min(bu.y, 1.0 - bu.y));
            float on = smoothstep(0.0, 0.1, edge) * smoothstep(0.25, 0.6, -vBack) * covered(vWear.x);
            kitColour = mix(kitColour, texture2D(backMap, (backCell.xy + vec2(bu.x, 1.0 - bu.y) * backCell.z) / backSize).rgb * 1.15, on);
          }` : ''}
          diffuseColor.rgb *= kitColour;`);
    };
    material.customProgramCacheKey = () => (look ? (look.back ? 'matchspace-player-body-look-back' : 'matchspace-player-body-look') : 'matchspace-player-body') + (SKIN_BAND ? '-skinband' : '');
    return material;
  }
  // Hair with video texture: strands from the hair texture of the model, colour from the top of the head in the video
  function hairLookMaterial(look) {
    const material = new THREE.MeshStandardMaterial({ map: hairMap, roughness: 0.9, metalness: 0, side: THREE.DoubleSide });
    const uniforms = lookUniforms(look);
    material.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, uniforms);
      shader.vertexShader = shader.vertexShader
        .replace('#include <common>', `#include <common>\n${LOOK_VERTEX}`)
        .replace('#include <begin_vertex>', `#include <begin_vertex>\n${LOOK_PASS}`);
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <common>', `#include <common>\n${LOOK_GLSL}`)
        .replace('#include <color_fragment>', '#include <color_fragment>\ndiffuseColor.rgb *= lookColour() * 1.6;');
    };
    material.customProgramCacheKey = () => 'matchspace-player-hair-look';
    return material;
  }
  const hairMap = brows?.material.map ?? hairs[0]?.material.map ?? null;
  const hairMaterials = new Map();
  function hairMaterial(colour) {
    const key = colour.getHexString();
    if (!hairMaterials.has(key)) {
      hairMaterials.set(key, new THREE.MeshStandardMaterial({ map: hairMap, color: colour.clone().multiplyScalar(1.5), roughness: 0.9, metalness: 0, side: THREE.DoubleSide }));
    }
    return hairMaterials.get(key);
  }
  if (eyes) { eyes.material.roughness = 0.35; eyes.material.metalness = 0; }

  /**
   * kit: { shirt, shorts, socks } as THREE.Color, optional skin and hair; number: shirt number or null; seed: selects the hairstyle
   * (and, without video texture, the hair colour). look: video texture of the player { map, tile: [x, y], size: [width, height], rects, ranges, photo } or null (photo: face from the photo instead of from the model, carries eyes and brows itself; scenes with faceFromModel show the parts of the model).
   */
  function create(kit, number, seed = number ?? 0, look = null, outfit = null) {
    if (look && !look.map) look = null;      // only a face, no video texture (looks.js faceLookOf): this figure cannot show it
    const root = new THREE.Group();
    const model = SkeletonUtils.clone(template);
    root.add(model);
    const pick = hash(seed);
    const style = HAIR_STYLES[pick % HAIR_STYLES.length], hairColour = kit.hair ?? HAIR_COLOURS[(pick >>> 8) % HAIR_COLOURS.length];
    const drop = [];
    const textures = [], geometries = [];      // made for this figure (hair materials are cached per colour and shared)
    model.traverse((o) => {
      if (!o.isSkinnedMesh) return;
      o.frustumCulled = false;
      o.castShadow = true;
      if (o.name.startsWith('Hair_')) {
        if (o.name === style) o.material = look ? hairLookMaterial(look) : hairMaterial(hairColour); else drop.push(o);
      } else if (o.name.startsWith('Eyebrows')) {
        o.material = hairMaterial(hairColour.clone().lerp(kit.skin ?? SKIN, 0.45));   // lighter than the hair, otherwise the gaze looks grim
        o.castShadow = false;
        o.visible = !look?.photo;      // face from photos: brows and eyes are already in the texture, the model's would give four eyes
      } else if (o.name.startsWith('Eyes')) {
        o.castShadow = false;
        o.visible = !look?.photo;
      } else {
        o.material = bodyMaterial(kit, look?.printKept ? null : (number ?? null), look, textures);   // the video texture carries the real print: no second number on top
      }
    });
    for (const o of drop) o.removeFromParent();
    if (kitBases && outfit) {
      let bodyMesh = null;
      model.traverse((o) => { if (o.isSkinnedMesh && o.name === body.name) bodyMesh = o; });
      if (LAYER !== 'skin') for (const m of dressUp(kitBases, bodyMesh, outfit)) {
        geometries.push(m.geometry);
        if (m.name === 'Kit_shirt' && outfit.flat && number != null) {
          const numberMap = numberTexture(String(number));
          textures.push(numberMap);
          m.material.onBeforeCompile = (shader) => {
            Object.assign(shader.uniforms, { flatNumberMap: { value: numberMap }, flatNumberPlate: { value: plate } });
            shader.vertexShader = shader.vertexShader
              .replace('#include <common>', '#include <common>\nvarying vec3 vFlatRest;\nvarying float vFlatBack;')
              .replace('#include <begin_vertex>', '#include <begin_vertex>\nvFlatRest = position;\nvFlatBack = normal.z;');
            shader.fragmentShader = shader.fragmentShader
              .replace('#include <common>', '#include <common>\nvarying vec3 vFlatRest;\nvarying float vFlatBack;\nuniform sampler2D flatNumberMap;\nuniform vec4 flatNumberPlate;')
              .replace('#include <color_fragment>', `#include <color_fragment>
                vec2 flatPlateUv = vec2(0.5 - vFlatRest.x / (2.0 * flatNumberPlate.x), 0.5 + (vFlatRest.y - flatNumberPlate.y) / (2.0 * flatNumberPlate.z));
                if (vFlatBack < -0.25 && flatPlateUv.x > 0.0 && flatPlateUv.x < 1.0 && flatPlateUv.y > 0.0 && flatPlateUv.y < 1.0) {
                  vec4 digit = texture2D(flatNumberMap, flatPlateUv);
                  diffuseColor.rgb = mix(diffuseColor.rgb, digit.rgb, digit.a);
                }`);
          };
          m.material.customProgramCacheKey = () => 'matchspace-flat-shirt-number';
        }
        bodyMesh.parent.add(m);
      }
      if (LAYER === 'cloth') bodyMesh.visible = false;
    }
    if (LAYER === 'cloth') model.traverse((o) => { if (o.isSkinnedMesh && /^(Hair_|Eyebrows|Eyes)/.test(o.name)) o.visible = false; });
    const { setPose } = driver.attach(model, root, { skull, headScale: (k) => Math.min(1.2, Math.max(1.04, Math.pow(1 / k, 0.75))) });   // the model has the head of an adult: smaller players get a proportionally larger head
    const dispose = () => disposeFigure(root, { shared: new Set([...templateMaterials, ...hairMaterials.values()]), textures, geometries });
    return { root, setPose, dispose };
  }
  return { create };
}
