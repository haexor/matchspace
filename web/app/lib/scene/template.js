// The template figure (tools/template_build.py): one body built from MakeHuman data per body preset, with face, hair styles and garments as meshes
// of their own. Same interface as the previous figure (avatar.js): a factory whose create(kit, number, seed, look, outfit) returns { root, setPose }.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import * as SkeletonUtils from 'three/addons/utils/SkeletonUtils.js';
import { bootMaterial, garmentUv, shade } from './garments.js';
import { curlFingers, measureSkull, poseDriver } from './pose-driver.js';
import { numberTexture } from './props.js';

const HAIR_STYLE = 'short';      // until the style is measured per player (looks.hair)
const DEFAULT_HAIR = new THREE.Color(0x3b2a1b), SKIN_TONE = new THREE.Color(0xd8a583);
const SKIN_SAMPLE = 64;          // the mean skin colour of the texture is measured on an image this many pixels wide
// Shirt number on the back: half width, height of the centre above the hips as a share of hips to shoulders, half height (m, rest pose)
const NUMBER = { halfWidth: 0.11, centre: 0.55, halfHeight: 0.11 };

/** Mean colour of a texture (linear), for tinting the skin to a player's colour without losing its detail. */
function meanColour(texture) {
  const image = texture?.image;
  if (!image) return null;
  const cv = document.createElement('canvas');
  cv.width = cv.height = SKIN_SAMPLE;
  const g = cv.getContext('2d', { willReadFrequently: true });
  g.drawImage(image, 0, 0, SKIN_SAMPLE, SKIN_SAMPLE);
  const data = g.getImageData(0, 0, SKIN_SAMPLE, SKIN_SAMPLE).data;
  // the texture has background and lips/nails; the median of each channel is the skin
  const channel = (c) => { const v = []; for (let i = c; i < data.length; i += 4) v.push(data[i]); v.sort((a, b) => a - b); return v[v.length >> 1] / 255; };
  return new THREE.Color().setRGB(channel(0), channel(1), channel(2), THREE.SRGBColorSpace);
}

/** One preset: the loaded model prepared for driving, and a create function. */
async function loadPreset(url) {
  const gltf = await new GLTFLoader().loadAsync(url);
  const template = gltf.scene;
  template.updateMatrixWorld(true);
  const meshes = {};
  template.traverse((o) => { if (o.isSkinnedMesh) meshes[o.name] = o; });
  const body = meshes.Body;
  if (!body) throw new Error(`${url}: no Body mesh`);
  for (const m of Object.values(meshes)) {
    const material = m.material;
    if (m === body || m.name.startsWith('Garment_')) {
      material.transparent = false;      // the exporter marks the skin as blended; it is opaque
      material.depthWrite = true;
    } else if (/^(Hair_|Eyebrows|Eyelashes)/.test(m.name)) {
      material.transparent = false;      // hair cards: cut-out with alpha to coverage instead of sorting
      material.alphaTest = m.name === 'Eyebrows' || m.name === 'Eyelashes' ? 0.15 : 0.3;
      material.alphaToCoverage = true;
      material.side = THREE.DoubleSide;
    }
  }
  const driver = poseDriver(template);
  curlFingers(template);
  const skull = measureSkull(template, body, Object.values(meshes).filter((m) => m.name.startsWith('Hair_')));
  const skinMean = meanColour(body.material.map);
  const { rest } = driver;
  const plate = new THREE.Vector4(NUMBER.halfWidth, rest.Hips.p.y + NUMBER.centre * (rest.LeftArm.p.y - rest.Hips.p.y), NUMBER.halfHeight, 1);

  const cloth = (colour) => new THREE.MeshStandardMaterial({ color: colour, roughness: 0.85, metalness: 0 });
  // Where the kit sheet lies on the garments (garments.js): the sleeve from the shoulder joint over half the upper arm, as tools/template_garments.py cuts it
  const sleeve = {};
  for (const [side, s] of [['Left', 'l'], ['Right', 'r']]) {
    sleeve[s] = { from: rest[side + 'Arm'].p, dir: driver.restDir[side + 'Arm'], length: 0.5 * rest[side + 'ForeArm'].p.distanceTo(rest[side + 'Arm'].p) };
  }
  const sheetCtx = { sleeve, wristX: rest.LeftHand.p.x, shortsSpan: 0.86 };      // shortsSpan: the hem of the shorts stays inside the drawn shorts of the sheet
  // Football boots (tools/template_garments.py football_boots): studs below the floor, a thin plate up to BOOT.sole, laces along the instep
  const BOOT = { studs: 0.0005, sole: 0.012, laces: 0.045, laceWidth: 0.017 };
  const bootZones = (colour) => {
    const c = new THREE.Color(colour), light = 0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b > 0.35;
    return { studs: BOOT.studs, height: BOOT.sole, laces: BOOT.laces, footX: Math.abs(rest.LeftFoot.p.x), laceWidth: BOOT.laceWidth, sole: light ? '#262626' : '#8a8a8a' };
  };
  // Garments with texture coordinates for a kit sheet, once per garment and sheet layout (the teams' sheets differ, the players of a team share one)
  const sheetGeometry = new Map();
  function onSheet(name, source, kit) {
    let byLayout = sheetGeometry.get(kit.boxes);
    if (!byLayout) sheetGeometry.set(kit.boxes, (byLayout = new Map()));
    if (!byLayout.has(name)) {
      const g = source.index ? source.toNonIndexed() : source.clone();
      g.setAttribute('uv', new THREE.BufferAttribute(garmentUv(name, g, kit, sheetCtx), 2));
      if (!g.attributes.color) g.setAttribute('color', new THREE.BufferAttribute(shade(name, g), 3));
      byLayout.set(name, g);
    }
    return byLayout.get(name);
  }
  const SHEET = { Garment_shirt: 'shirt', Garment_shorts: 'shorts', Garment_socks: 'socks' };

  /** The shirt with the number printed on the back (shader on the rest position: the shirt has no texture coordinates yet). */
  function shirtMaterial(colour, number) {
    const material = cloth(colour);
    if (number == null) return material;
    const map = numberTexture(String(number));
    material.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, { numberMap: { value: map }, numberPlate: { value: plate } });
      shader.vertexShader = shader.vertexShader
        .replace('#include <common>', '#include <common>\nvarying vec3 vRest;\nvarying float vBack;')
        .replace('#include <begin_vertex>', '#include <begin_vertex>\nvRest = position;\nvBack = normal.z;');
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <common>', '#include <common>\nvarying vec3 vRest;\nvarying float vBack;\nuniform sampler2D numberMap;\nuniform vec4 numberPlate;')
        .replace('#include <color_fragment>', `#include <color_fragment>
          vec2 numberUv = vec2(0.5 - vRest.x / (2.0 * numberPlate.x), 0.5 + (vRest.y - numberPlate.y) / (2.0 * numberPlate.z));
          if (vBack < -0.25 && numberUv.x > 0.0 && numberUv.x < 1.0 && numberUv.y > 0.0 && numberUv.y < 1.0) {
            vec4 digit = texture2D(numberMap, numberUv);
            diffuseColor.rgb = mix(diffuseColor.rgb, digit.rgb, digit.a);
          }`);
    };
    material.customProgramCacheKey = () => 'matchspace-template-shirt-number';
    return material;
  }

  /**
   * kit: { shirt, shorts, socks } as THREE.Color, optional skin and hair; number: shirt number or null; outfit: { flat?, variant: { baseLayer,
   * gloves, boots } } (what the player wears in addition, tools/kit_player.py) and, with a kit sheet, { texture, boxes, shape, size } (looks.js
   * kitFor: the sheet with the player's number printed on the back). Without a sheet the garments wear the team colours.
   */
  function create(kit, number, seed = number ?? 0, look = null, outfit = null) {
    const root = new THREE.Group();
    const model = SkeletonUtils.clone(template);
    root.add(model);
    const variant = outfit?.variant ?? {};
    const colours = outfit?.flat ?? kit;
    const sheet = outfit && !outfit.flat && outfit.texture ? outfit : null;      // the team's kit sheet with this player's number (looks.js kitFor)
    const drop = [];
    model.traverse((o) => {
      if (!o.isSkinnedMesh) return;
      o.frustumCulled = false;
      o.castShadow = true;      // no receiveShadow: with the stage lights the figure shadowing itself gives a scaly pattern (shadow acne)
      if (o.name.startsWith('Hair_')) {
        if (o.name !== `Hair_${HAIR_STYLE}`) { drop.push(o); return; }
        o.material = o.material.clone();
        if (kit.hair) o.material.color.copy(kit.hair).multiplyScalar(2.2);      // the hair texture is mid brown: tint it towards the player's hair
      } else if (o.name === 'Eyebrows') {
        o.material = o.material.clone();
        o.material.color.copy(kit.hair ?? DEFAULT_HAIR).lerp(kit.skin ?? SKIN_TONE, 0.45).multiplyScalar(1.6);   // lighter than the hair, otherwise the gaze looks grim
        o.castShadow = false;
      } else if (o.name === 'Body') {
        o.material = o.material.clone();
        if (kit.skin && skinMean) o.material.color.setRGB(kit.skin.r / skinMean.r, kit.skin.g / skinMean.g, kit.skin.b / skinMean.b);
      } else if (sheet && SHEET[o.name]) {
        o.geometry = onSheet(SHEET[o.name], o.geometry, sheet);
        o.material = new THREE.MeshStandardMaterial({ map: sheet.texture, vertexColors: true, roughness: 0.85, metalness: 0 });
      } else if (o.name === 'Garment_shirt') {
        o.material = shirtMaterial(colours.shirt, look?.printKept ? null : number);
      } else if (o.name === 'Garment_shorts') {
        o.material = cloth(colours.shorts);
        o.material.vertexColors = Boolean(o.geometry.attributes.color);      // shadow of the shirt hem (tools/template_garments.py)
      } else if (o.name === 'Garment_socks') {
        o.material = cloth(colours.socks);
      } else if (o.name === 'Garment_boots') {
        o.material = bootMaterial(variant.boots ?? '#202020', bootZones(variant.boots ?? '#202020'));
      } else if (o.name === 'Garment_baseLayer') {
        if (variant.baseLayer) o.material = cloth(new THREE.Color(variant.baseLayer)); else drop.push(o);
      } else if (o.name === 'Garment_gloves') {
        if (variant.gloves) o.material = cloth(new THREE.Color(variant.gloves)); else drop.push(o);
      } else if (o.name === 'Eyes' || o.name === 'Eyelashes') {
        o.castShadow = false;
      }
    });
    for (const o of drop) o.removeFromParent();
    const { setPose } = driver.attach(model, root, { skull });
    return { root, setPose };
  }
  return { create };
}

/**
 * Factory of the template figure: presets (web/models/player/presets.json, written by tools/template_build.py) and the folder of the models.
 * Only the default preset is used so far; the per-team preset follows with the adaptation per player.
 */
export async function loadTemplate({ presets, base }) {
  const name = presets?.default;
  const built = presets?.built?.[name];
  if (!built) throw new Error(`template preset ${name} is not built`);
  return loadPreset(`${base}${built.file}`);
}
