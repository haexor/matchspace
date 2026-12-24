// Texture coordinates of the garment shells on the team sheet of the image AI (tools/kit_sheet.py): each piece reads its rectangle of the sheet,
// the shirt's torso, sleeves and the sock tops by their own mappings (garmentUv). Used by garments.js (the avatar's shells) and template.ts (the template figure).

export const box = (g) => g.boundingBox ?? (g.computeBoundingBox(), g.boundingBox);

// The sleeve of a shirt reaches at most this far below the shoulder joint (m, T-pose); below that everything is torso
const ARMPIT_DROP = 0.12;

// Share of the sleeve's half width of the sheet that the sleeve mapping uses (garmentUv)
const SLEEVE_INSET = 0.75;

// The cuff is read this many pixels inside the end of the drawn sleeve: at the outline the sheet has the light fringe and beyond it the
// filled background (light streaks around the sleeve ends)
const CUFF_INSET = 7;

// Over this depth (m) below the top edge of the torso its columns go over to one height for the whole width: the top edge follows neckline and
// shoulders column by column, and carried further down that difference bent the lettering on the chest into an arch
const TOP_FADE = 0.14;

// Width (m) of the columns in which garmentUv finds the top edge of a shirt (neckline, shoulders); between the column centres the edge is
// interpolated (a stepwise edge put a staircase into the collar)
const TOP_COLUMN = 0.005;

// Height bands (m) in which sheetSides finds the middle of a garment
const SIDE_BAND = 0.02;

// Height bands (m) in which garmentUv finds the half width of the torso
const WIDTH_BAND = 0.02;

// Share of its half width out to which the torso of the sheet is read (the outline and its fringe stay outside)
export const TORSO_READ = 0.96;

// The mapping starts this far (share of the rectangle height) below the top of the drawn shirt: its outline is a light fringe
const SHEET_TOP_INSET = 0.012;

// Sheets imported before the shoulder line was measured (shape.top): the line runs flat across the neck (half width, share of the
// rectangle width) and then down to this share of the way from the top of the shirt to the centre of the sleeve root
const NECK_HALF = 0.15;
const SHOULDER_DROP = 0.35;

// The drawn collar ring: the torso mapping stays this far (share of the rectangle height) below its outer edge; beyond its half width the
// ring's sides are left out down to its centre row for this share of the half width, and then up to the top of the shirt over as much again
// (the drawn ring is rarely centred and round: its fitted half width is widened by RING.widen)
const RING = { margin: 0.02, widen: 1.12, flank: 0.35 };

/** Value of a profile of evenly spread samples over [0, 1] at t (linear between the samples, the end values beyond them). */
export function profileAt(values, t) {
  const q = Math.min(values.length - 1, Math.max(0, t * (values.length - 1))), k = Math.min(values.length - 2, Math.floor(q));
  return values.length < 2 ? values[0] : values[k] + (q - k) * (values[k + 1] - values[k]);
}

/**
 * Top edge of a surface seen per column: the highest y of the points (xs[i], ys[i]) in each column of `width` m, linear between the
 * column centres; empty columns lie on the line between their neighbours. Returns x => y.
 */
export function columnTop(xs, ys, width = TOP_COLUMN) {
  let lo = Infinity, hi = -Infinity;
  for (const x of xs) { lo = Math.min(lo, x); hi = Math.max(hi, x); }
  if (!Number.isFinite(lo)) return () => 0;
  const count = Math.max(1, Math.floor((hi - lo) / width) + 1), top = new Float64Array(count).fill(-Infinity);
  for (let i = 0; i < xs.length; i++) { const k = Math.min(count - 1, Math.floor((xs[i] - lo) / width)); top[k] = Math.max(top[k], ys[i]); }
  // empty columns (no point of the mesh fell into them) lie on the line between their neighbours: copying one neighbour made steps
  for (let k = 0, last = -1; k <= count; k++) {
    if (k < count && !Number.isFinite(top[k])) continue;
    for (let j = last + 1; j < k; j++) top[j] = last < 0 ? top[k] : k === count ? top[last] : top[last] + ((j - last) / (k - last)) * (top[k] - top[last]);
    last = k;
  }
  return (x) => {
    const q = Math.min(count - 1, Math.max(0, (x - lo) / width - 0.5)), k = Math.min(count - 2, Math.floor(q));
    return count < 2 ? top[0] : top[k] + (q - k) * (top[k + 1] - top[k]);
  };
}

/**
 * Top of the shirt on the kit sheet at column fx (share of the rectangle width), as a share of the rectangle height: the shoulder line
 * of the drawn shirt (shape.top, tools/kit_sheet.py top_profile) a little inside its outline. `band` (the template figure lays the rib
 * as a band along its neck opening, collarBand): the drawn collar is left out, at the front everything inside the ring (shape.collar.ring,
 * whose inside also shows the inner back collar), at the back the rib under the top edge. Without the band the previous figure maps
 * the drawn front collar onto its neckline (shape.neck).
 */
export function sheetTop(shape, fx, front, band = false) {
  const [left, right, top] = shape.body;
  const u = Math.abs(fx - 0.5), profile = shape.top?.[front ? 'front' : 'back'];
  let y;
  if (profile) y = profileAt(profile, (fx - left) / (right - left));
  else {
    const edge = (right - left) / 2, edgeTop = top + SHOULDER_DROP * Math.max(0, (shape.sleeveS?.[1] ?? top) - top);
    y = top + Math.min(1, Math.max(0, (u - NECK_HALF) / Math.max(edge - NECK_HALF, 1e-6))) * (edgeTop - top);
  }
  y += SHEET_TOP_INSET;
  const collar = shape.collar;
  if (band && collar) {
    const cy = collar.ring[0], half = collar.ring[1] * RING.widen;
    if (front) {
      const bottom = collar.ring[2] ?? collar.front[1];
      // the lower half of the ring is an ellipse; above its centre its sides can flare out a little towards the top of the shirt
      const flank = Math.min(1, Math.max(0, (u - half * (1 + RING.flank)) / (RING.flank * half)));
      const ring = u < half ? cy + (bottom - cy) * Math.sqrt(1 - (u / half) ** 2) : cy * (1 - flank);
      y = Math.max(y, ring + RING.margin);
    } else {
      y += ((collar.height?.[1] ?? collar.back[1] - collar.back[0]) + RING.margin) * Math.min(1, Math.max(0, (1 + RING.flank - u / half) / RING.flank));
    }
  } else if (front && shape.neck) {
    const v = u / shape.neck.half;
    if (v < 1) y = Math.max(y, top + (shape.neck.depth - top) * (1 - v * v));
  }
  return y;
}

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

// The top edge of shorts and socks on the sheet is the outline with its light fringe: the waistband is read from this row (share of the
// rectangle) down, the sock from this one down to the row where its foot begins
const SHORTS_TOP = 0.035;
const SOCK_TOP = 0.015, SOCK_FOOT = 0.62;
// Share of the sock rectangle's width that the leg is read inside its measured outline
const SOCK_INSET = 0.03;

/**
 * Texture coordinates of a shell from the position in the rest pose and the rectangles of the kit sheet (pixels, `kit.boxes`, image size
 * `kit.size`, measured shape `kit.shape`). Front/back per triangle by the middle of the garment (sheetSides). `ctx`: the sleeves
 * ({ l, r }: from, dir, length), the span of the shorts on the sheet (`shortsSpan`) and, for a shirt with the collar band of the template
 * figure, `collar` (collarBand): the torso then starts below the band and leaves the drawn collar out.
 */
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
    let yTop = -1e9, yBot = 1e9;
    for (let i = 0; i < n; i++) {
      const ax = Math.abs(p.getX(i)), y = p.getY(i);
      if (ax < sx * 0.95) { yTop = Math.max(yTop, y); yBot = Math.min(yBot, y); }
    }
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
    // Half width of the torso per height band: its side meets the side of the drawn torso at every height (one width for the whole torso,
    // that of the hem, clamped the wider chest to the edge column of the sheet: streaks along the sides). Above the armpit the torso reaches
    // out to the sleeve root; the narrower top of the shoulders keeps that width instead of being stretched out to the edge of the sheet.
    const bands = Math.max(1, Math.ceil((yTop - yBot) / WIDTH_BAND) + 1), widths = new Float64Array(bands);
    const bandOf = (y) => Math.min(bands - 1, Math.max(0, Math.floor((y - yBot) / WIDTH_BAND)));
    for (let i = 0; i < n; i++) if (inBody[i] === 1) { const k = bandOf(p.getY(i)); widths[k] = Math.max(widths[k], Math.abs(p.getX(i))); }
    for (let k = 0; k < bands; k++) {
      if (yBot + (k + 0.5) * WIDTH_BAND > armpit) widths[k] = Math.max(widths[k], sx);
      if (!(widths[k] > 0)) widths[k] = k > 0 ? widths[k - 1] : sx;
    }
    const halfAt = (y) => {
      const q = Math.min(bands - 1, Math.max(0, (y - yBot) / WIDTH_BAND - 0.5)), k = Math.min(bands - 2, Math.floor(q));
      return bands < 2 ? widths[0] : widths[k] + (q - k) * (widths[k + 1] - widths[k]);
    };
    // The top edge of the torso column by column (neckline and shoulders), front and back apart: it meets the top edge of the shirt in the
    // sheet at that column. A single height for the whole torso put the collar drawn in the sheet a few centimetres below the real neckline
    // (a double neckline): in the sheet the inside of the back collar shows through the neck opening and is the top of its middle.
    // With the collar band (ctx.collar, collarBand) the torso starts at the lower edge of the band: where the band ends inside a triangle,
    // the point on its edge where the depth crosses zero counts.
    const band = ctx.collar ?? null, columns = [[[], []], [[], []]];
    for (let t = 0; t + 2 < n; t += 3) {
      if (inBody[t] !== 1) continue;
      const cols = columns[facing[t]];
      for (let k = 0; k < 3; k++) {
        const a = t + k, b = t + (k + 1) % 3, da = band ? band.depth[a] : 0, db = band ? band.depth[b] : 0;
        if (da >= 0) { cols[0].push(p.getX(a)); cols[1].push(p.getY(a)); }
        if ((da >= 0) !== (db >= 0)) {
          const s = da / (da - db);
          cols[0].push(p.getX(a) + s * (p.getX(b) - p.getX(a))); cols[1].push(p.getY(a) + s * (p.getY(b) - p.getY(a)));
        }
      }
    }
    const topOf = columns.map(([xs, ys]) => columnTop(xs, ys));
    for (let i = 0; i < n; i++) {
      const x = p.getX(i), y = p.getY(i), front = facing[i] === 1, r = front ? B.shirtFront : B.shirtBack;
      const side = x >= 0 ? 1 : -1;      // +x = left of the player: in front on the right of the image, at the back (view from behind) on the left of the image
      const imgSide = front ? side : -side;          // +1 = right half of the image
      if (inBody[i] === 1) {
        // the flat shirt of the sheet narrows a little towards its hem; at full width the side seam would read the filled background and the
        // specks along the outline there (a dark staircase above the hem)
        const down = (yTop - y) / (yTop - yBot);
        const taper = TORSO_READ - SHIRT_TAPER * Math.min(1, Math.max(0, (down - 0.7) / 0.3)) ** 2;
        const fx = 0.5 + imgSide * Math.min(1, Math.abs(x) / halfAt(y)) * taper * (BODY[1] - BODY[0]) / 2;
        const top = (sheetTop(kit.shape, fx, front, Boolean(band)) - 0.02) / 0.94, local = topOf[facing[i]](x);
        const column = top + Math.min(1, Math.max(0, (local - y) / Math.max(local - yBot, 1e-6))) * (1 - top);
        const q = Math.min(1, Math.max(0, (local - y) / TOP_FADE)), level = q * q * (3 - 2 * q);
        const fy = column + level * (Math.min(1, Math.max(0, down)) - column);
        put(i, ...at(r, fx, 0.02 + 0.94 * fy));
      } else {
        const S = at(r, imgSide > 0 ? 1 - SLEEVE.s[0] : SLEEVE.s[0], SLEEVE.s[1]), C = at(r, imgSide > 0 ? 1 - SLEEVE.c[0] : SLEEVE.c[0], SLEEVE.c[1]);
        const dx = C[0] - S[0], dy = C[1] - S[1], len = Math.hypot(dx, dy);
        const a = Math.min(1 - CUFF_INSET / Math.max(len, 1), Math.max(0, (Math.abs(x) - sx) / length));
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
      put(i, ...at(r, fx, SHORTS_TOP + (0.02 + (ctx.shortsSpan ?? 0.94) - SHORTS_TOP) * fy));
    }
  } else if (name === 'socks') {
    const half = (b.max.x + b.min.x) / 2;
    for (let i = 0; i < n; i++) {
      const x = p.getX(i), side = x >= half ? 1 : -1, r = side > 0 ? B.sockR : B.sockL;
      const xs = side > 0 ? [half, b.max.x] : [b.min.x, half];
      const fx = (x - xs[0]) / Math.max(1e-6, xs[1] - xs[0]);
      let tube = r === B.sockL ? [0.5, 0.98] : [0.02, 0.5];      // the leg of the flat sock lies on the right in the left sock sheet, on the left in the right one (mirrored pair), the foot next to it
      const fy = (b.max.y - p.getY(i)) / (b.max.y - b.min.y), edge = kit.shape[r === B.sockL ? 'sockL' : 'sockR'];
      const row = SOCK_TOP + (SOCK_FOOT - SOCK_TOP) * fy;      // the row of the sheet this vertex reads
      if (edge) {      // the measured outline of the leg at that row (tools/kit_sheet.py sock_shape measures the top SOCK_FOOT of the rectangle), a little inside it
        const q = Math.min(edge.length - 1, Math.max(0, (row / SOCK_FOOT) * edge.length - 0.5)), k = Math.min(edge.length - 2, Math.floor(q)), t = q - k;
        tube = [edge[k][0] + t * (edge[k + 1][0] - edge[k][0]) + SOCK_INSET, edge[k][1] + t * (edge[k + 1][1] - edge[k][1]) - SOCK_INSET];
      }
      put(i, ...at(r, tube[0] + fx * (tube[1] - tube[0]), row));
    }
  }
  return uv;
}
