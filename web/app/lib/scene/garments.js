// Garments as separate shells over the body (shirt, shorts, socks with the texture of the team sheet of the image AI, tools/kit_sheet.py; base layer, gloves, boots
// plain-coloured according to what the player wears per tools/kit_player.py).
// Instead of mixing body and clothing in one texture (jags at the hem, socks running into the boots) each piece is a mesh with its own edge: the shell lies where the
// clothing field of the avatar (shirt, shorts, socks, boot; metres, positive = covered, `fields` in avatar.js) is ≥ 0, the edge is cut cleanly at the zero line.
import * as THREE from 'three';

const HEM_FLARE = { height: 0.05, out: 0.012 };   // hem of the shirt: height of the flare and distance at the lower edge (m)
const HEM_SHADOW = { shorts: 0.06, rim: 0.012, strength: 0.4 };   // shadow of the shorts under the shirt hem (height m, strength) and width of the hem edge
const SOLE = { height: 0.02, lip: 0.008, studs: 0.007 };   // boot sole: height, overhang, height of the stud plate (m)
const PAD = { shirt: 0.018, under: 0.009, shorts: 0.016, socks: 0.007, boots: 0.012, gloves: 0.006 };   // distance of the shell from the body (m)
// A piece lies where its field is ≥ 0 and no piece worn over it lies (shirt over shorts over boot over socks)
export const EDGE_SMOOTHING = 8;   // passes with which the clothing fields are smoothed (smooth edges); the body (web/avatar.js) does it before texture and shells, so that both have the same edge
const BOOT_DROP = 0.025;   // The boot ends this much lower than the boot field of the avatar (m): a flat football boot, not a riding boot; the socks run correspondingly lower
const FIELD = {
  shirt: (w) => w[0],
  shorts: (w) => Math.min(w[1], -w[0]),
  socks: (w) => Math.min(w[2], -(w[3] - BOOT_DROP), -w[1], -w[0]),
  boots: (w) => w[3] - BOOT_DROP,
};

/** Smooths a field over the neighbours in the mesh (points at the same place, e.g. at texture seams, count as one): the mesh of the body is coarse, otherwise the zero line of the field follows
 *  the triangle edges and runs as a zigzag around hem, sock top and boot edge. */
export function smoothField(geometry, field, passes) {
  const p = geometry.attributes.position, n = p.count, group = new Int32Array(n), keys = new Map();
  for (let i = 0; i < n; i++) {
    const key = `${Math.round(p.getX(i) * 2e4)},${Math.round(p.getY(i) * 2e4)},${Math.round(p.getZ(i) * 2e4)}`;
    if (!keys.has(key)) keys.set(key, keys.size);
    group[i] = keys.get(key);
  }
  const g = keys.size, value = new Float64Array(g), count = new Uint32Array(g), near = Array.from({ length: g }, () => new Set());
  for (let i = 0; i < n; i++) { value[group[i]] += field[i]; count[group[i]]++; }
  for (let k = 0; k < g; k++) value[k] /= count[k];
  const index = geometry.index.array;
  for (let t = 0; t < index.length; t += 3) {
    const a = group[index[t]], b = group[index[t + 1]], c = group[index[t + 2]];
    near[a].add(b).add(c); near[b].add(a).add(c); near[c].add(a).add(b);
  }
  let next = new Float64Array(g);
  for (let pass = 0; pass < passes; pass++) {
    for (let k = 0; k < g; k++) {
      let sum = 0;
      for (const m of near[k]) sum += value[m];
      next[k] = near[k].size ? 0.5 * value[k] + 0.5 * sum / near[k].size : value[k];
    }
    value.set(next);
  }
  return Float32Array.from({ length: n }, (_, i) => value[group[i]]);
}

/** Cuts the triangles of `geometry` at the line field = 0 and keeps the part with field ≥ 0. Returns: new BufferGeometry with position, normal, skin and skin weights. */
function clip(geometry, field) {
  const pos = geometry.attributes.position, nor = geometry.attributes.normal, si = geometry.attributes.skinIndex, sw = geometry.attributes.skinWeight;
  const index = geometry.index.array, n = pos.count;
  const f = new Float32Array(n);
  for (let i = 0; i < n; i++) f[i] = field(i);
  const P = [], N = [], SI = [], SW = [], out = [], known = new Map();
  const copy = (i, p, q) => { P.push(pos.getX(i), pos.getY(i), pos.getZ(i)); N.push(nor.getX(i), nor.getY(i), nor.getZ(i)); SI.push(si.getX(i), si.getY(i), si.getZ(i), si.getW(i)); SW.push(sw.getX(i), sw.getY(i), sw.getZ(i), sw.getW(i)); };
  const vertex = (i) => {
    const key = `v${i}`;
    if (!known.has(key)) { known.set(key, P.length / 3); copy(i); }
    return known.get(key);
  };
  const edge = (a, b) => {
    const lo = Math.min(a, b), hi = Math.max(a, b), key = `e${lo},${hi}`;
    if (!known.has(key)) {
      const t = f[lo] / (f[lo] - f[hi]);
      known.set(key, P.length / 3);
      const near = t < 0.5 ? lo : hi;
      P.push(pos.getX(lo) + t * (pos.getX(hi) - pos.getX(lo)), pos.getY(lo) + t * (pos.getY(hi) - pos.getY(lo)), pos.getZ(lo) + t * (pos.getZ(hi) - pos.getZ(lo)));
      const nx = nor.getX(lo) + t * (nor.getX(hi) - nor.getX(lo)), ny = nor.getY(lo) + t * (nor.getY(hi) - nor.getY(lo)), nz = nor.getZ(lo) + t * (nor.getZ(hi) - nor.getZ(lo));
      const len = Math.hypot(nx, ny, nz) || 1;
      N.push(nx / len, ny / len, nz / len);
      SI.push(si.getX(near), si.getY(near), si.getZ(near), si.getW(near)); SW.push(sw.getX(near), sw.getY(near), sw.getZ(near), sw.getW(near));
    }
    return known.get(key);
  };
  for (let t = 0; t < index.length; t += 3) {
    const tri = [index[t], index[t + 1], index[t + 2]], poly = [];
    for (let k = 0; k < 3; k++) {
      const a = tri[k], b = tri[(k + 1) % 3];
      if (f[a] >= 0) poly.push(vertex(a));
      if ((f[a] >= 0) !== (f[b] >= 0)) poly.push(edge(a, b));
    }
    for (let k = 1; k + 1 < poly.length; k++) out.push(poly[0], poly[k], poly[k + 1]);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(P), 3));
  g.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(N), 3));
  g.setAttribute('skinIndex', new THREE.BufferAttribute(new si.array.constructor(SI), 4));
  g.setAttribute('skinWeight', new THREE.BufferAttribute(new Float32Array(SW), 4));
  g.setIndex(out);
  return g;
}

/** Shells of the garments once per model (independent of the player): { shirt, under, shorts, socks, boots } as BufferGeometry in the rest pose, with dimensions for the mapping. */
export function garmentBases(body, ctx) {
  const wear = body.geometry.attributes.wear, pos = body.geometry.attributes.position;
  const w4 = (i) => [wear.getX(i), wear.getY(i), wear.getZ(i), wear.getW(i)];
  // Sleeve end: the shirt field of the arm is a plane across the upper arm (avatar.js), but it was computed before dress() smoothed and padded the
  // body; on the moved points that plane is no longer flat and its zero line zigzags along the triangles. Beyond the shoulder the plane is
  // therefore evaluated again on the final points (T-pose: the arms lie along ±x).
  const sx = Math.abs(ctx.sleeve.l.from.x), q = new THREE.Vector3();
  const sleeveEnd = (i) => {
    const s = ctx.sleeve[Math.sign(pos.getX(i)) === Math.sign(ctx.sleeve.l.from.x) ? 'l' : 'r'];
    return s.length - q.fromBufferAttribute(pos, i).sub(s.from).dot(s.dir);
  };
  const shirtField = (i) => (Math.abs(pos.getX(i)) > sx ? sleeveEnd(i) : wear.getX(i));
  const bases = {};
  for (const [name, fn] of Object.entries(FIELD)) bases[name] = clip(body.geometry, name === 'shirt' ? shirtField : (i) => fn(w4(i)));
  // Base layer: long sleeves from the shoulder base to the wrist (purely by position: the avatar stands in T-pose, the arms lie along ±x)
  const wrist = Math.abs(ctx.wristX);
  bases.under = clip(body.geometry, (i) => Math.min(Math.abs(pos.getX(i)) - (sx - 0.015), wrist - Math.abs(pos.getX(i))));
  // Gloves: everything beyond the wrist (T-pose: the hands lie outside on ±x)
  bases.gloves = clip(body.geometry, (i) => Math.abs(pos.getX(i)) - (wrist - 0.012));
  for (const [name, g] of Object.entries(bases)) {
    const p = g.attributes.position, nrm = g.attributes.normal, pad = PAD[name];
    for (let i = 0; i < p.count; i++) p.setXYZ(i, p.getX(i) + nrm.getX(i) * pad, p.getY(i) + nrm.getY(i) * pad, p.getZ(i) + nrm.getZ(i) * pad);
    g.computeBoundingBox();
  }
  // Shirt hem: it falls over the shorts and stands off a little there (the shorts are the same colour, without the overhang both blur together)
  {
    const g = bases.shirt, p = g.attributes.position, nrm = g.attributes.normal, edge = Math.abs(ctx.sleeve.l.from.x) * 0.95;
    let yBot = 1e9;
    for (let i = 0; i < p.count; i++) if (Math.abs(p.getX(i)) < edge) yBot = Math.min(yBot, p.getY(i));
    for (let i = 0; i < p.count; i++) {
      if (Math.abs(p.getX(i)) >= edge) continue;
      const t = Math.min(1, Math.max(0, (yBot + HEM_FLARE.height - p.getY(i)) / HEM_FLARE.height)), push = HEM_FLARE.out * t * t * (3 - 2 * t), len = Math.hypot(nrm.getX(i), nrm.getZ(i)) || 1;
      p.setXYZ(i, p.getX(i) + nrm.getX(i) / len * push, p.getY(i), p.getZ(i) + nrm.getZ(i) / len * push);
    }
    g.computeBoundingBox();
  }
  // Boot sole: at the bottom it protrudes a little over the boot (otherwise the boot is a tube like a sock)
  {
    const g = bases.boots, p = g.attributes.position, nrm = g.attributes.normal;
    for (let i = 0; i < p.count; i++) {
      const t = Math.min(1, Math.max(0, (SOLE.height - p.getY(i)) / (SOLE.height * 0.5))), push = SOLE.lip * t * t * (3 - 2 * t), len = Math.hypot(nrm.getX(i), nrm.getZ(i)) || 1;
      p.setXYZ(i, p.getX(i) + nrm.getX(i) / len * push, p.getY(i), p.getZ(i) + nrm.getZ(i) / len * push);
    }
    g.computeBoundingBox();
  }
  bases.ctx = ctx;
  return bases;
}

const box = (g) => g.boundingBox ?? (g.computeBoundingBox(), g.boundingBox);

/** Texture coordinates of a shell from the position in the rest pose and the rectangles of the kit sheet (pixels, `kit.boxes`, image size `kit.size`). Front/back per triangle by the normal. */
// The sleeve of a shirt reaches at most this far below the shoulder joint (m, T-pose); below that everything is torso
const ARMPIT_DROP = 0.12;

// Share of the sleeve's half width of the sheet that the sleeve mapping uses (garmentUv)
const SLEEVE_INSET = 0.75;

// Columns across the torso in which garmentUv finds the top edge of a shirt (neckline, shoulders)
const TOP_BINS = 64;

// Height bands (m) in which sheetSides finds the middle of a garment
const SIDE_BAND = 0.02;

/**
 * Per vertex of a non-indexed garment: 1 where its triangle takes the front of the kit sheet, 0 the back. A triangle lies in front when its
 * centre is in front of the middle of the garment at its height (centre between the front- and backmost point of that height band). Front
 * and back of the sheet differ a little in light; deciding by the triangle's normal let the seam zigzag where the side of a garment is
 * uneven (a staircase above the hem); the middle plane gives a straight seam along the side.
 */
export function sheetSides(p, nrm, band = SIDE_BAND) {
  const n = p.count, facing = new Uint8Array(n);
  let yMin = Infinity, yMax = -Infinity;
  for (let i = 0; i < n; i++) { yMin = Math.min(yMin, p.getY(i)); yMax = Math.max(yMax, p.getY(i)); }
  const bins = Math.max(1, Math.ceil((yMax - yMin) / band) + 1), lo = new Float32Array(bins).fill(Infinity), hi = new Float32Array(bins).fill(-Infinity);
  const bin = (y) => Math.min(bins - 1, Math.floor((y - yMin) / band));
  for (let i = 0; i < n; i++) { const k = bin(p.getY(i)); lo[k] = Math.min(lo[k], p.getZ(i)); hi[k] = Math.max(hi[k], p.getZ(i)); }
  for (let t = 0; t + 2 < n; t += 3) {
    const y = (p.getY(t) + p.getY(t + 1) + p.getY(t + 2)) / 3, z = (p.getZ(t) + p.getZ(t + 1) + p.getZ(t + 2)) / 3, k = bin(y);
    const mid = Number.isFinite(lo[k]) ? (lo[k] + hi[k]) / 2 : 0;
    const front = Math.abs(z - mid) > 1e-4 ? z > mid : nrm.getZ(t) + nrm.getZ(t + 1) + nrm.getZ(t + 2) >= 0;
    facing[t] = facing[t + 1] = facing[t + 2] = front ? 1 : 0;
  }
  return facing;
}

// How much narrower the torso is read at the hem than at the chest (share of its width), see garmentUv
const SHIRT_TAPER = 0.08;

export function garmentUv(name, geometry, kit, ctx) {
  const p = geometry.attributes.position, nrm = geometry.attributes.normal, n = p.count, uv = new Float32Array(n * 2);
  const [W, H] = kit.size, B = kit.boxes, b = box(geometry);
  const put = (i, x, y) => { uv[i * 2] = x / W; uv[i * 2 + 1] = y / H; };
  const at = (r, fx, fy) => [r[0] + fx * r[2], r[1] + fy * r[3]];
  // Front or back of the sheet is chosen per triangle (geometry is not indexed): otherwise a triangle at the side seam
  // with one front and one back corner would stretch the whole sheet and a stripe would be pulled across the shirt.
  const facing = sheetSides(p, nrm);
  if (name === 'shirt') {
    const sx = Math.abs(ctx.sleeve.l.from.x), length = ctx.sleeve.l.length, sy = ctx.sleeve.l.from.y;
    let hemHalf = 0.1, yTop = -1e9, yBot = 1e9;
    for (let i = 0; i < n; i++) {
      const ax = Math.abs(p.getX(i)), y = p.getY(i);
      if (ax < sx * 0.95) { yTop = Math.max(yTop, y); yBot = Math.min(yBot, y); }
    }
    for (let i = 0; i < n; i++) if (Math.abs(p.getX(i)) < sx * 0.95 && p.getY(i) < yBot + 0.05) hemHalf = Math.max(hemHalf, Math.abs(p.getX(i)));
    const SLEEVE = { s: kit.shape.sleeveS, c: kit.shape.sleeveC, w: kit.shape.sleeveW };      // sleeve in the kit sheet (share of the shirt rectangle, measured in tools/kit_sheet.py): base and cuff of the left sleeve (image side left)
    const BODY = kit.shape.body;                                         // torso in the kit sheet: left and right edge, top edge (share)
    const inBody = new Uint8Array(n);      // torso or sleeve mapping per triangle (by the centre): a triangle at the sleeve seam with both mappings would stretch parts of the sheet and pull light slivers across the shoulder
    // sleeves only start below the shoulder down to the armpit: lower down, the hips of a shirt with its distance from the body can reach as far
    // out as the shoulder joint, and triangles there took the sleeve mapping (dark wedges above the hem at the sides)
    const armpit = sy - ARMPIT_DROP;
    for (let t = 0; t + 2 < n; t += 3) {
      const ax = (Math.abs(p.getX(t)) + Math.abs(p.getX(t + 1)) + Math.abs(p.getX(t + 2))) / 3, y = (p.getY(t) + p.getY(t + 1) + p.getY(t + 2)) / 3;
      inBody[t] = inBody[t + 1] = inBody[t + 2] = ax <= sx || y < armpit ? 1 : 0;
    }
    // The top edge of the torso column by column (neckline and shoulders), front and back apart: it meets the top edge of the shirt in the
    // sheet at that column. A single height for the whole torso put the collar drawn in the sheet a few centimetres below the real neckline
    // (a double neckline): in the sheet the inside of the back collar shows through the neck opening and is the top of its middle.
    const topOf = [new Float32Array(TOP_BINS).fill(-Infinity), new Float32Array(TOP_BINS).fill(-Infinity)];
    const span = 1.6 * hemHalf, binOf = (x) => Math.min(TOP_BINS - 1, Math.max(0, Math.floor((x / span + 1) / 2 * TOP_BINS)));
    for (let i = 0; i < n; i++) if (inBody[i] === 1) topOf[facing[i]][binOf(p.getX(i))] = Math.max(topOf[facing[i]][binOf(p.getX(i))], p.getY(i));
    for (const tops of topOf) {      // columns without a point take their neighbour's
      for (let k = 1; k < TOP_BINS; k++) if (!Number.isFinite(tops[k])) tops[k] = tops[k - 1];
      for (let k = TOP_BINS - 2; k >= 0; k--) if (!Number.isFinite(tops[k])) tops[k] = tops[k + 1];
    }
    const neck = kit.shape.neck;      // front neckline in the sheet (tools/kit_sheet.py front_neckline): depth in the middle, half width
    const sheetTop = (fx, front) => {
      if (!front || !neck) return BODY[2];
      const u = (fx - 0.5) / neck.half;
      return Math.abs(u) < 1 ? Math.max(BODY[2], BODY[2] + ((neck.depth - 0.02) / 0.94 - BODY[2]) * (1 - u * u)) : BODY[2];
    };
    for (let i = 0; i < n; i++) {
      const x = p.getX(i), y = p.getY(i), front = facing[i] === 1, r = front ? B.shirtFront : B.shirtBack;
      const side = x >= 0 ? 1 : -1;      // +x = left of the player: in front on the right of the image, at the back (view from behind) on the left of the image
      const imgSide = front ? side : -side;          // +1 = right half of the image
      if (inBody[i] === 1) {
        // the flat shirt of the sheet narrows a little towards its hem; at full width the side seam would read the filled background and the
        // specks along the outline there (a dark staircase above the hem)
        const down = (yTop - y) / (yTop - yBot);
        const taper = 0.96 - SHIRT_TAPER * Math.min(1, Math.max(0, (down - 0.7) / 0.3)) ** 2;
        const fx = 0.5 + imgSide * Math.min(1, Math.abs(x) / hemHalf) * taper * (BODY[1] - BODY[0]) / 2;
        const top = sheetTop(fx, front), local = topOf[facing[i]][binOf(x)];
        const fy = top + Math.min(1, Math.max(0, (local - y) / Math.max(local - yBot, 1e-6))) * (1 - top);
        put(i, ...at(r, fx, 0.02 + 0.94 * fy));
      } else {
        const a = Math.min(1.15, Math.max(0, (Math.abs(x) - sx) / length)), mirror = imgSide;
        const S = at(r, mirror > 0 ? 1 - SLEEVE.s[0] : SLEEVE.s[0], SLEEVE.s[1]), C = at(r, mirror > 0 ? 1 - SLEEVE.c[0] : SLEEVE.c[0], SLEEVE.c[1]);
        const dx = C[0] - S[0], dy = C[1] - S[1], len = Math.hypot(dx, dy);
        let px = dy / len, py = -dx / len;
        if (py > 0) { px = -px; py = -py; }      // perpendicular to the sleeve axis, upwards in the image
        // half the sleeve width, a little inside it: at its very edge the sheet has the outline and shadow of the drawn sleeve, which the
        // underside of the sleeve (clamped there) showed as dark patches at the armpit
        const ky = r[3] * (1 - BODY[2]) / (yTop - yBot), half = SLEEVE.w ? SLEEVE_INSET * 0.3 * r[3] * (SLEEVE.w[0] + Math.min(1, a) * (SLEEVE.w[1] - SLEEVE.w[0])) : Infinity;
        const w = Math.max(-half, Math.min(half, (y - sy) * ky));      // the sleeve does not lie flat: points under the armpit would otherwise lie outside the sleeve area of the sheet
        put(i, S[0] + a * dx + w * px, S[1] + a * dy + w * py);
      }
    }
  } else if (name === 'shorts') {
    for (let i = 0; i < n; i++) {
      const front = facing[i] === 1, r = front ? B.shortsFront : B.shortsBack, edge = front ? kit.shape.shortsFront : kit.shape.shortsBack;
      let fx = (p.getX(i) - b.min.x) / (b.max.x - b.min.x);      // at the front +x (left of the player) is on the right of the image, from behind on the left
      if (!front) fx = 1 - fx;
      const fy = (b.max.y - p.getY(i)) / (b.max.y - b.min.y);
      fx = fx < 0.5 ? 0.04 + fx * 0.8 : 0.96 - (1 - fx) * 0.8;      // sample neither the gap between the trouser legs nor the light edge of the sheet
      if (edge) {      // waistband narrower than hem: inside the outline of the shorts at this height (rows of the sheet, mixed in between)
        const q = Math.min(edge.length - 1, Math.max(0, fy * edge.length - 0.5)), k = Math.min(edge.length - 2, Math.floor(q)), t = q - k;
        const lo = edge[k][0] + t * (edge[k + 1][0] - edge[k][0]), hi = edge[k][1] + t * (edge[k + 1][1] - edge[k][1]);
        fx = lo + fx * (hi - lo);
      }
      put(i, ...at(r, fx, 0.02 + (ctx.shortsSpan ?? 0.94) * fy));
    }
  } else if (name === 'socks') {
    const half = (b.max.x + b.min.x) / 2;
    for (let i = 0; i < n; i++) {
      const x = p.getX(i), side = x >= half ? 1 : -1, r = side > 0 ? B.sockR : B.sockL;
      const xs = side > 0 ? [half, b.max.x] : [b.min.x, half];
      const fx = (x - xs[0]) / Math.max(1e-6, xs[1] - xs[0]);
      const tube = r === B.sockL ? [0.5, 0.98] : [0.02, 0.5];      // the leg of the flat sock lies on the right in the left sock sheet, on the left in the right one (mirrored pair), the foot next to it
      put(i, ...at(r, tube[0] + fx * (tube[1] - tube[0]), 0.62 * (b.max.y - p.getY(i)) / (b.max.y - b.min.y)));
    }
  }
  return uv;
}

// new THREE.Color('#rrggbb') is already linear (colour management of three.js): converting again would render every colour too dark
const flat = (colour, roughness = 0.85) => new THREE.MeshStandardMaterial({ color: new THREE.Color(colour), roughness, metalness: 0, side: THREE.DoubleSide });

/** Meshes of the garments for a figure: `base` from garmentBases, `skeletonMesh` the cloned body (same skeleton),
 *  `kit` { texture, boxes, shape, size, variant: { baseLayer, gloves, boots } } (team sheet including printed number, what the player additionally wears). */
/** Shadow and hem edge as vertex colour: under the shirt hem the shorts are darker (shadow cast by the overhang), the hem itself is a narrow darker band. */
export function shade(name, geometry) {
  const p = geometry.attributes.position, n = p.count, out = new Float32Array(n * 3).fill(1), b = box(geometry);
  for (let i = 0; i < n; i++) {
    let f = 1;
    if (name === 'shorts') {
      const t = Math.min(1, Math.max(0, 1 - (b.max.y - p.getY(i)) / HEM_SHADOW.shorts)); f = 1 - HEM_SHADOW.strength * t * t * (3 - 2 * t);
    } else if (name === 'shirt') {
      if (p.getY(i) < b.min.y + HEM_SHADOW.rim) f = 1 - HEM_SHADOW.strength * 0.5;
    }
    out[i * 3] = out[i * 3 + 1] = out[i * 3 + 2] = f;
  }
  return out;
}

/** Material of a boot: upper in the player's colour, sole light (dark for a light boot), stud plate dark, lacing slightly lighter.
 *  The zones arise in the fragment shader from height and normal of the rest pose (per pixel, not per vertex: the mesh of the foot is coarse, colour changes per vertex came out jagged). */
const LIGHT_BOOT = 0.63;   // linear luminance from which a boot counts as light and gets the dark sole (a light grey, #d0d0d0)

/**
 * @param {THREE.ColorRepresentation} colour
 * @param {{ studs?: number, height?: number, laces?: number, footX?: number, laceWidth?: number, sole?: THREE.ColorRepresentation } | null} [zones]
 */
export function bootMaterial(colour, zones = null) {
  const upper = new THREE.Color(colour), luma = 0.2126 * upper.r + 0.7152 * upper.g + 0.0722 * upper.b;
  const light = luma > LIGHT_BOOT;
  const sole = new THREE.Color(zones?.sole ?? (light ? '#2a2a2a' : '#e6e6e6')), studs = new THREE.Color('#1b1b1b');
  const laces = upper.clone().lerp(new THREE.Color(light ? '#000000' : '#ffffff'), 0.28);
  const material = new THREE.MeshStandardMaterial({ color: upper, roughness: 0.55, metalness: 0, side: THREE.DoubleSide });
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, { uSole: { value: sole }, uStuds: { value: studs }, uLaces: { value: laces },
      uZones: { value: new THREE.Vector3(zones?.studs ?? SOLE.studs, zones?.height ?? SOLE.height, zones?.laces ?? 0.06) },
      uLaceRows: { value: new THREE.Vector3(zones?.footX ?? 0, zones?.laceWidth ?? 0, 0.011) } });
    shader.vertexShader = shader.vertexShader.replace('#include <common>', '#include <common>\nvarying float vRestY;\nvarying float vRestNy;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvRestY = position.y;\nvRestNy = normal.y;');
    shader.vertexShader = shader.vertexShader.replace('vRestY = position.y;', 'vRestY = position.y;\nvRestXZ = position.xz;').replace('varying float vRestY;', 'varying float vRestY;\nvarying vec2 vRestXZ;');
    shader.fragmentShader = shader.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vRestY;\nvarying float vRestNy;\nvarying vec2 vRestXZ;\nuniform vec3 uSole;\nuniform vec3 uStuds;\nuniform vec3 uLaces;\nuniform vec3 uZones;\nuniform vec3 uLaceRows;')
      .replace('#include <color_fragment>', `#include <color_fragment>
      float e = 0.0015;
      float onTop = smoothstep(0.55, 0.8, vRestNy) * smoothstep(uZones.z - 0.01, uZones.z + 0.01, vRestY);
      if (uLaceRows.y > 0.0) {      // laces: rows across a strip along the instep
        float across = 1.0 - smoothstep(uLaceRows.y * 0.8, uLaceRows.y, abs(abs(vRestXZ.x) - uLaceRows.x));
        float row = smoothstep(0.35, 0.5, abs(fract(vRestXZ.y / uLaceRows.z) - 0.5) * 2.0);
        diffuseColor.rgb = mix(diffuseColor.rgb, uLaces, onTop * across * (0.35 + 0.65 * row));
      } else {
        diffuseColor.rgb = mix(diffuseColor.rgb, uLaces, 0.5 * onTop);
      }
      diffuseColor.rgb = mix(uSole, diffuseColor.rgb, smoothstep(uZones.y - e, uZones.y + e, vRestY));
      diffuseColor.rgb = mix(uStuds, diffuseColor.rgb, smoothstep(uZones.x - e, uZones.x + e, vRestY));`);
  };
  return material;
}

export function dressUp(base, skeletonMesh, kit) {
  const meshes = [], v = kit.variant ?? {};
  // With sheet: texture of the team. Without sheet (kit.flat = { shirt, shorts, socks } as colours, e.g. referee, goalkeeper, scene without sheet): plain-coloured pieces, otherwise same shape and hem shadow.
  const cloth = (colour) => new THREE.MeshStandardMaterial({ ...(kit.flat ? { color: colour } : { map: kit.texture }), vertexColors: true, roughness: 0.85, metalness: 0, side: THREE.DoubleSide });
  const textured = kit.flat ? null : cloth();
  const parts = [['shirt', textured ?? cloth(kit.flat.shirt)], ['shorts', textured ?? cloth(kit.flat.shorts)], ['socks', textured ?? cloth(kit.flat.socks)], ['boots', bootMaterial(v.boots ?? '#202020')]];
  if (v.baseLayer) parts.push(['under', flat(v.baseLayer)]);
  if (v.gloves) parts.push(['gloves', flat(v.gloves, 0.7)]);
  for (const [name, material] of parts) {
    let g = base[name].clone();
    if (name === 'shirt' || name === 'shorts' || name === 'socks') {
      g = g.index ? g.toNonIndexed() : g;
      if (!kit.flat) g.setAttribute('uv', new THREE.BufferAttribute(garmentUv(name, g, kit, base.ctx), 2));
      g.setAttribute('color', new THREE.BufferAttribute(shade(name, g), 3));
    }
    const mesh = new THREE.SkinnedMesh(g, material);
    mesh.name = `Kit_${name}`;
    mesh.frustumCulled = false;
    mesh.castShadow = true;
    mesh.bind(skeletonMesh.skeleton, skeletonMesh.bindMatrix);
    meshes.push(mesh);
  }
  return meshes;
}
