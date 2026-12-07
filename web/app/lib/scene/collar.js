// The collar band of a shirt on the template figure: the neck opening of the shell, the drawn rib of the team sheet read along it (collarBand),
// and the material that shows the band (withCollarBand). Used by template.ts.
import * as THREE from 'three';
import { TORSO_READ } from './garment-uv.js';
import { smoothstep } from './garments.js';

// The collar band of the template figure (collarBand): half width (share of the rectangle width) of the strip around the middle of the
// drawn rib that it reads, angle bins around the neck in which it finds the opening, how far from the neck (m) and how far below the top of
// the shirt (m) the opening is searched, the band of cos(angle) over which front and back rib blend at the sides of the neck, and the widest
// soft edge of the band (m, withCollarBand)
const COLLAR = { strip: 0.03, bins: 64, reach: 0.13, depth: 0.12, blend: 0.3, edge: 0.002 };

// triangle wave through 0 at t = 0, between −1 and 1 with period 4: the strip is read back and forth, so the band has no seam
const zigzag = (t) => 1 - Math.abs(((t + 1) % 4 + 4) % 4 - 2);

/**
 * The neck opening of a shirt (positions p in the rest pose, front +z): per angle around the neck (0 = front, growing towards +x) the
 * highest point within COLLAR.reach of the neck, smoothed; densified 4 times. Returns { points: [x, y, z] per sample, along: arc length (m)
 * from the front middle, the shorter way round, angle } or null.
 */
export function neckOpening(p, { bins = COLLAR.bins, reach = COLLAR.reach, depth = COLLAR.depth } = {}) {
  const n = p.count;
  let yTop = -Infinity;
  for (let i = 0; i < n; i++) if (Math.abs(p.getX(i)) < reach) yTop = Math.max(yTop, p.getY(i));
  let zLo = Infinity, zHi = -Infinity;
  for (let i = 0; i < n; i++) if (Math.abs(p.getX(i)) < 0.03 && p.getY(i) > yTop - depth / 2) { zLo = Math.min(zLo, p.getZ(i)); zHi = Math.max(zHi, p.getZ(i)); }
  if (!Number.isFinite(zLo)) return null;
  const cz = (zLo + zHi) / 2, best = new Float64Array(bins).fill(-Infinity), radius = new Float64Array(bins);
  const consider = (x, y, z) => {
    const r = Math.hypot(x, z - cz);
    if (r > reach || y < yTop - depth) return;
    const k = Math.min(bins - 1, Math.floor(((Math.atan2(x, z - cz) / (2 * Math.PI) + 1) % 1) * bins));
    if (y > best[k]) { best[k] = y; radius[k] = r; }
  };
  // corners and edge midpoints of the triangles: a bin narrower than the mesh between two corners of the edge would otherwise take a lower
  // point of the shoulder and dent the opening
  for (let t = 0; t + 2 < n; t += 3) {
    for (let k = 0; k < 3; k++) {
      const a = t + k, b = t + (k + 1) % 3;
      consider(p.getX(a), p.getY(a), p.getZ(a));
      consider((p.getX(a) + p.getX(b)) / 2, (p.getY(a) + p.getY(b)) / 2, (p.getZ(a) + p.getZ(b)) / 2);
    }
  }
  const known = [...best.keys()].filter((k) => Number.isFinite(best[k]));
  if (known.length < bins / 2) return null;
  for (let k = 0; k < bins; k++) {
    if (Number.isFinite(best[k])) continue;
    const j = known.reduce((m, q) => (Math.min(Math.abs(q - k), bins - Math.abs(q - k)) < Math.min(Math.abs(m - k), bins - Math.abs(m - k)) ? q : m), known[0]);
    best[k] = best[j]; radius[k] = radius[j];
  }
  for (let pass = 0; pass < 3; pass++) {      // the highest point of a bin jumps between the vertices of the mesh
    const y = Float64Array.from(best), r = Float64Array.from(radius);
    for (let k = 0; k < bins; k++) {
      const a = (k + bins - 1) % bins, b = (k + 1) % bins;
      best[k] = (y[a] + 2 * y[k] + y[b]) / 4; radius[k] = (r[a] + 2 * r[k] + r[b]) / 4;
    }
  }
  const points = [], angle = [], dense = bins * 4;
  for (let j = 0; j < dense; j++) {
    const q = j / 4, k = Math.floor(q), f = q - k, k1 = (k + 1) % bins;
    const a = ((k + 0.5 + f) / bins) * 2 * Math.PI, y = best[k] + f * (best[k1] - best[k]), r = radius[k] + f * (radius[k1] - radius[k]);
    points.push([r * Math.sin(a), y, cz + r * Math.cos(a)]); angle.push(a);
  }
  const forward = [0];
  for (let j = 1; j < dense; j++) forward.push(forward[j - 1] + Math.hypot(...points[j].map((v, c) => v - points[j - 1][c])));
  const total = forward[dense - 1] + Math.hypot(...points[0].map((v, c) => v - points[dense - 1][c]));
  const start = -total / (2 * bins);      // the first sample lies half a bin past the front middle
  const along = forward.map((s) => { const d = (((s - start) % total) + total) % total; return Math.min(d, total - d); });
  return { points, along, angle };
}

/**
 * The rib of the kit sheet as a band along the neck opening of a shirt (template figure; non-indexed geometry `g` in the rest pose, front +z).
 * The drawn collar of the sheet is a ring of its own shape; mapping it with the torso put it below the real opening as a wide patch with a
 * stepped edge. Instead every point within the rib height of the opening reads the strip around the middle of the drawn rib (front rib in
 * front, back rib behind, blended at the sides), at its distance from the opening; the torso mapping starts below the band (garmentUv with
 * ctx.collar) and leaves the drawn ring out (sheetTop). Returns { depth: distance below the band's lower edge per vertex (m, < 0 on the
 * band), uv: front and back strip coordinates per vertex (u, v, u, v), back: share of the back rib per vertex } or null without a measured
 * collar (shape.collar, tools/kit_sheet.py collar_of).
 */
export function collarBand(g, kit, ctx) {
  const collar = kit.shape?.collar;
  const p = g.attributes.position, n = p.count;
  const opening = collar ? neckOpening(p) : null;
  if (!opening) return null;
  const [W, H] = kit.size, F = kit.boxes.shirtFront, Bk = kit.boxes.shirtBack, BODY = kit.shape.body;
  const sx = Math.abs(ctx.sleeve.l.from.x);
  let yTop = -Infinity, yBot = Infinity;
  for (let i = 0; i < n; i++) if (Math.abs(p.getX(i)) < sx * 0.95) { yTop = Math.max(yTop, p.getY(i)); yBot = Math.min(yBot, p.getY(i)); }
  // rib height on the sheet in metres of the torso: the torso mapping spreads 0.94 of the rectangle over the shirt's height
  const metres = (share) => (share / 0.94) * (yTop - yBot);
  // the band is as high as the drawn rib with its edge lines and reads the rib between them (sheets measured before the heights: the strip)
  const height = [0, 1].map((k) => metres(collar.height?.[k] ?? (k ? collar.back[1] - collar.back[0] : collar.front[1] - collar.front[0])));
  const across = ((BODY[1] - BODY[0]) * TORSO_READ) / (2 * sx);      // share of the rectangle width per metre across the torso
  // every vertex, also far from the neck: a placeholder there made the depth jump inside the triangles at the edge of the neck region, and
  // the soft edge of the band drew a line of rib colour along them
  const depth = new Float32Array(n), uv = new Float32Array(n * 4), back = new Float32Array(n);
  const { points, along, angle } = opening;
  for (let i = 0; i < n; i++) {
    const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
    let near = 0, d2 = Infinity;
    for (let j = 0; j < points.length; j++) {
      const q = points[j], e = (q[0] - x) ** 2 + (q[1] - y) ** 2 + (q[2] - z) ** 2;
      if (e < d2) { d2 = e; near = j; }
    }
    const d = Math.sqrt(d2), w = smoothstep(COLLAR.blend, -COLLAR.blend, Math.cos(angle[near]));
    const h = height[0] + w * (height[1] - height[0]);
    depth[i] = d - h;
    back[i] = w;
    const u = 0.5 + COLLAR.strip * zigzag((along[near] * across) / COLLAR.strip);
    const vFront = collar.front[0] + Math.min(1, d / height[0]) * (collar.front[1] - collar.front[0]);
    const vBack = collar.back[0] + Math.min(1, d / height[1]) * (collar.back[1] - collar.back[0]);
    uv[i * 4] = (F[0] + u * F[2]) / W; uv[i * 4 + 1] = (F[1] + vFront * F[3]) / H;
    uv[i * 4 + 2] = (Bk[0] + u * Bk[2]) / W; uv[i * 4 + 3] = (Bk[1] + vBack * Bk[3]) / H;
  }
  return { depth, uv, back };
}

/**
 * Material of a shirt on the kit sheet with the collar band (collarBand, attributes collarUv and collarBand): on the band the fragment
 * reads the rib strip instead of the torso mapping, with a soft edge one pixel wide (at most COLLAR.edge m: where the depth jumps to its
 * placeholder beyond the neck region, the width of a pixel in depth is large and mixed rib into the shirt as a light line along the
 * triangles). Both are sampled everywhere (a texture read inside a branch has no reliable mip level).
 * @param {THREE.Material} material
 */
export function withCollarBand(material) {
  material.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nattribute vec4 collarUv;\nattribute vec2 collarBand;\nvarying vec4 vCollarUv;\nvarying vec2 vCollarBand;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvCollarUv = collarUv;\nvCollarBand = collarBand;');
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\nvarying vec4 vCollarUv;\nvarying vec2 vCollarBand;')
      .replace('#include <map_fragment>', `#ifdef USE_MAP
        vec4 sampledDiffuseColor = texture2D(map, vMapUv);
        vec4 ribColour = mix(texture2D(map, vCollarUv.xy), texture2D(map, vCollarUv.zw), vCollarBand.y);
        float ribEdge = clamp(fwidth(vCollarBand.x), 1e-5, ${COLLAR.edge.toFixed(4)});
        sampledDiffuseColor = mix(sampledDiffuseColor, ribColour, 1.0 - smoothstep(-ribEdge, ribEdge, vCollarBand.x));
        diffuseColor *= sampledDiffuseColor;
        #endif`);
  };
  material.customProgramCacheKey = () => 'matchspace-collar-band';
  return material;
}
