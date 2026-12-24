// Appearance of the players from the video (looks.png, tools/veo_looks.py): one tile per player; if it is missing, the
// team colours apply. Plus the shirt colours from the team's details.
import * as THREE from 'three';
import { faceUrl } from './face';
import { numberPrint, printColour } from './number-print';
import { sleevesOf } from './sleeves';

/** A colour (RGB 0..255, sRGB) of the scene data as THREE.Color; null without one. */
function srgbColour(rgb) {
  return rgb ? new THREE.Color().setRGB(rgb[0] / 255, rgb[1] / 255, rgb[2] / 255, THREE.SRGBColorSpace) : null;
}

/**
 * State for a match: loads looks.png and provides appearance, hair colour and shirt per figure.
 * onWarning(code, cause): a texture could not be loaded ('looksMissing', 'kitMissing', 'backPatchMissing'); the figures fall back to the team colours.
 * @param {object} meta
 * @param {string} base
 * @param {(code: 'looksMissing' | 'kitMissing' | 'backPatchMissing', cause: unknown) => void} [onWarning]
 * @param {{ face?: 'ai' | 'video' }} [options] face layer: 'video' shows every figure's standard face, no image-AI face
 */
export function createLooks(meta, base, onWarning = () => {}, options = {}) {
  const LOOKS = meta.looks ?? null;
  let lookAtlas = null, lookPixels = null, backAtlas = null;
  const kitSheets = new Map();        // kit sheets per team (images), kitCache: finished clothing per player
  const kitCache = new Map();
  function loadLooks() {
    if (!LOOKS) return Promise.resolve();
    // Back part from the photo (sharp number): its own image file, one field per player (tools/looks_from_photo.py)
    const backs = LOOKS.backPatch ? new THREE.TextureLoader().loadAsync(`${base}${LOOKS.backPatch.file}?v=${LOOKS.backPatch.cell}`).then((tex) => {
      tex.flipY = false;
      tex.colorSpace = THREE.SRGBColorSpace;
      tex.generateMipmaps = false;
      tex.minFilter = THREE.LinearFilter;
      tex.magFilter = THREE.LinearFilter;
      tex.needsUpdate = true;
      backAtlas = tex;
    }).catch((err) => onWarning('backPatchMissing', err)) : Promise.resolve();
    // Team sheets of the image AI (looks.kit.teams, tools/kit_sheet.py): one image per team; the shirt number is printed per player (kitFor)
    const kits = Object.entries(LOOKS.kit?.teams ?? {}).map(([team, k]) => new THREE.TextureLoader().loadAsync(`${base}${k.file}`).then((tex) => {
      kitSheets.set(team, tex.image);
    }).catch((err) => onWarning('kitMissing', err)));
    if (!LOOKS.file) return Promise.all(kits);      // scene without video textures: only kit sheets
    return Promise.all([backs, ...kits]).then(() => new THREE.TextureLoader().loadAsync(`${base}${LOOKS.file}?tile=${LOOKS.tile}`).then((tex) => {
      tex.flipY = false;
      tex.colorSpace = THREE.SRGBColorSpace;
      tex.generateMipmaps = false;
      tex.minFilter = THREE.LinearFilter;
      tex.magFilter = THREE.LinearFilter;
      tex.needsUpdate = true;
      lookAtlas = tex;
      const cv = document.createElement('canvas');
      cv.width = tex.image.width; cv.height = tex.image.height;
      const g = cv.getContext('2d');
      g.drawImage(tex.image, 0, 0);
      lookPixels = g.getImageData(0, 0, cv.width, cv.height);
    })).catch((err) => onWarning('looksMissing', err));
  }
  /** Clothing of a player from the sheet of his team: texture with his shirt number, sleeve length of the team's shirt, plus what he additionally wears according to the texture (base layer, gloves, boots); null without a sheet. */
  function kitFor(entity) {
    if (entity.role === 'goalkeeper' || entity.kit) return null;      // a goalkeeper or a kit of their own (tools/keeper_role.py): plain colours, see outfitOf
    const sheet = kitSheets.get(entity.team), meta = LOOKS?.kit?.teams?.[entity.team];
    if (!sheet || !meta) return null;
    if (!kitCache.has(entity.id)) {
      const cv = document.createElement('canvas');
      cv.width = sheet.width; cv.height = sheet.height;
      const g = cv.getContext('2d');
      g.drawImage(sheet, 0, 0);
      const number = entity.number != null && !entity.label ? String(entity.number) : null;
      if (number) {
        const print = numberPrint(meta.number);          // measured in the video (tools/team_text.py --number) or the defaults
        const [x, y, w, h] = meta.boxes.shirtBack, size = Math.round(print.height * h);
        const sample = g.getImageData(x + Math.round(0.4 * w), y + Math.round(0.4 * h), Math.round(0.2 * w), Math.round(0.1 * h)).data;
        let lum = 0;
        for (let i = 0; i < sample.length; i += 4) lum += 0.2126 * sample[i] + 0.7152 * sample[i + 1] + 0.0722 * sample[i + 2];
        lum /= sample.length / 4;
        g.fillStyle = printColour(print, lum);      // the measured print colour, else light on a dark shirt and dark on a light one
        g.font = `700 ${size}px "Arial Narrow", "Helvetica Neue", Arial, sans-serif`;
        g.textAlign = 'center';
        g.textBaseline = 'middle';
        g.fillText(number, x + w / 2, y + print.centre * h, 0.5 * w);
      }
      const texture = new THREE.CanvasTexture(cv);
      texture.flipY = false;      // texture coordinates count from the top (pixels of the sheet)
      texture.colorSpace = THREE.SRGBColorSpace;
      texture.anisotropy = 4;
      kitCache.set(entity.id, { texture, boxes: meta.boxes, shape: meta.shape, size: meta.size, sleeves: sleevesOf(meta), variant: LOOKS.kit?.players?.[entity.id] ?? {} });
    }
    return kitCache.get(entity.id);
  }
  function lookOf(entity) {
    const k = LOOKS?.players?.[entity.id] ?? (entity.role === 'goalkeeper' ? undefined : LOOKS?.teams?.[entity.team]);
    if (k === undefined || !lookAtlas) return null;
    const tile = [(k % LOOKS.columns) * LOOKS.tile, Math.floor(k / LOOKS.columns) * LOOKS.tile];
    const bp = LOOKS.backPatch, cell = bp?.players?.[entity.id];
    const back = backAtlas && cell !== undefined ? { map: backAtlas, cell: new THREE.Vector4((cell % bp.columns) * bp.cell, Math.floor(cell / bp.columns) * bp.cell, bp.cell, bp.half), y: bp.y, size: new THREE.Vector2(backAtlas.image.width, backAtlas.image.height) } : null;
    const rgb = LOOKS.skinVideo?.[entity.id] ?? LOOKS.skin?.[entity.id];      // the player's skin colour (RGB 0..255): from the video, else from the photo
    return { skin: srgbColour(rgb), back, face: faceOf(entity), printKept: Boolean(LOOKS.cleaned?.printKept), photo: Boolean(LOOKS.fromPhoto?.[entity.id]?.front) && !LOOKS.faceFromModel, map: lookAtlas, tile, size: [lookAtlas.image.width, lookAtlas.image.height],
      rects: LOOKS.segments.map((s) => new THREE.Vector4(...s.rect)), ranges: LOOKS.segments.map((s) => new THREE.Vector2(...s.t)) };
  }
  /** The player's face from the image-AI front view on the template's skin texture (tools/face_atlas.py): image url (with the image's
   *  content version, face.ts faceUrl), its rectangle in texture coordinates (u0, v0, u1, v1), the skin colour of the face and the skin tone
   *  measured in the video it is brought to (tools/looks_calibrate.py looks.skinVideo); null without one. */
  function faceOf(entity) {
    const f = LOOKS?.face?.[entity.id];
    if (!f?.file || standardFaceOf(entity)) return null;      // the standard face instead (face=video, or too little in the video)
    return { url: faceUrl(base, f.file, f.version), rect: new THREE.Vector4(...f.rect), skin: srgbColour(f.skin), target: srgbColour(LOOKS.skinVideo?.[entity.id]) };
  }

  /** The look of a figure in a scene without video textures (broadcast scenes, feature 032): only its face; null without one. */
  function faceLookOf(entity) {
    const face = faceOf(entity);
    return face && { face, skin: face.skin };
  }

  /** The standard face of a figure (tools/face_standard.py, a morph target of the template body) when it is shown: with face=video for
   *  everybody, otherwise where the video holds too little about the face for the image-AI one (`use`); null otherwise. */
  function standardFaceOf(entity) {
    const s = LOOKS?.faceStandard?.[entity.id];
    if (!s?.face) return null;
    return options.face === 'video' || s.use ? s.face : null;
  }

  /** Mean colour of the top of the head (topmost tenth of the head area) in the tile: hair colour for the eyebrows. */
  function hairOf(look) {
    const head = LOOKS.segments.find((s) => s.name === 'head').rect;
    let r = 0, g = 0, b = 0, n = 0;
    for (let y = head[1] + Math.floor(head[3] * 0.9); y < head[1] + head[3]; y++) {
      for (let x = head[0]; x < head[0] + head[2]; x++) {
        const o = ((look.tile[1] + y) * lookPixels.width + look.tile[0] + x) * 4;
        r += lookPixels.data[o]; g += lookPixels.data[o + 1]; b += lookPixels.data[o + 2]; n++;
      }
    }
    return new THREE.Color().setRGB(r / n / 255, g / n / 255, b / n / 255, THREE.SRGBColorSpace);
  }

  /** Clothing of a figure as shells: from the team's sheet, otherwise (goalkeeper, referee, team without a sheet) plain in the team colours. Every figure wears shells, even without a video texture. */
  function outfitOf(entity) {
    return kitFor(entity) ?? { flat: kitOf(entity), variant: LOOKS?.kit?.players?.[entity.id] ?? {} };
  }

  function kitOf(entity) {
    const team = meta.teams[entity.team], own = entity.kit;      // own: measured from the video (tools/keeper_role.py)
    const shirt = new THREE.Color(own?.shirt ?? team.kit?.shirt ?? team.color);
    return { shirt, shorts: new THREE.Color(own?.shorts ?? team.kit?.shorts ?? shirt.clone().multiplyScalar(0.4)), socks: new THREE.Color(own?.socks ?? team.kit?.socks ?? team.color) };
  }

  /** The body model of a figure, dressed and textured as the scene says (factory: result of loadAvatars). */
  function avatarFor(entity, factory) {
    const kit = kitOf(entity), video = lookOf(entity), look = video ?? faceLookOf(entity);
    const hair = LOOKS?.hair?.[entity.id];      // measured on the image-AI views (tools/hair_style.py)
    if (hair?.colour) kit.hair = new THREE.Color().setRGB(hair.colour[0] / 255, hair.colour[1] / 255, hair.colour[2] / 255, THREE.SRGBColorSpace);
    else if (video) kit.hair = hairOf(video);
    if (hair?.style) kit.hairStyle = hair.style;
    return factory.create(kit, entity.label ? null : entity.number, entity.id, look, outfitOf(entity), { team: entity.team, figure: entity.figure, face: standardFaceOf(entity) });      // the template chooses its preset: girth class, else team
  }

  return { loadLooks, lookOf, faceLookOf, hairOf, kitOf, outfitOf, avatarFor, standardFaceOf };
}
