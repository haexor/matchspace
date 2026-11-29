// The template figure (tools/template_build.py): one body built from MakeHuman data per body preset, with face, hair styles and garments as meshes
// of their own. Same interface as the previous figure (avatar.js): a factory whose create(kit, number, seed, look, outfit) returns { root, setPose }.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import * as SkeletonUtils from 'three/addons/utils/SkeletonUtils.js';
import { bootMaterial } from './garments.js';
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
   * gloves, boots } } (what the player wears in addition, tools/kit_player.py). The kit sheet is not used yet: the garments have no texture
   * coordinates for it, they wear the team colours.
   */
  function create(kit, number, seed = number ?? 0, look = null, outfit = null) {
    const root = new THREE.Group();
    const model = SkeletonUtils.clone(template);
    root.add(model);
    const variant = outfit?.variant ?? {};
    const colours = outfit?.flat ?? kit;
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
      } else if (o.name === 'Garment_shirt') {
        o.material = shirtMaterial(colours.shirt, look?.printKept ? null : number);
      } else if (o.name === 'Garment_shorts') {
        o.material = cloth(colours.shorts);
        o.material.vertexColors = Boolean(o.geometry.attributes.color);      // shadow of the shirt hem (tools/template_garments.py)
      } else if (o.name === 'Garment_socks') {
        o.material = cloth(colours.socks);
      } else if (o.name === 'Garment_boots') {
        o.material = bootMaterial(variant.boots ?? '#202020');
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
