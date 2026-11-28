// Match data of the scene (format matchspace-track): paths of all figures and body poses in chunks.
// The data are loaded on import; without them the page aborts with a message.

const $ = (id) => document.getElementById(id);
export const query = new URLSearchParams(location.search);
export const base = `data/${query.get('match') || 'game1'}/`;

// ---------- Loading the data (format: matchspace-track v0) ----------
export let meta, data;
try {
  meta = await (await fetch(base + 'meta.json', { cache: 'no-cache' })).json();
  const tracks = await fetch(base + meta.tracks.file, { cache: 'no-cache' });
  if (!tracks.ok) throw new Error(`${meta.tracks.file}: ${tracks.status}`);
  data = new Int16Array(await tracks.arrayBuffer());
  // a cut-off file would be read as positions that are neither there nor marked missing
  if (data.length !== meta.frames * meta.entities.length * 3) throw new Error(`${meta.tracks.file}: ${data.length} values, expected ${meta.frames * meta.entities.length * 3}`);
} catch (err) {
  $('status').textContent = `Spieldaten unter ${base} nicht gefunden. Siehe README.`;
  throw err;
}
// Distant scenes (player with the ball under ~80 px) or scenes with a bouncing ball are not reliable: open only with &ferne=1.
if (meta.quality && !meta.quality.ok && query.get('ferne') !== '1') {
  const q = meta.quality;
  const why = !q.near ? `zu fern (Spieler am Ball ${q.leadHeightPx ?? '?'} px hoch, nötig ab ${q.minPx})` : `Ball springt in ${q.ballJumps} Bildern`;
  $('status').textContent = `Szene nicht geladen: ${why}. Mit &ferne=1 trotzdem öffnen.`;
  throw new Error('Szene nicht zuverlässig');
}
export const N = meta.frames;
export const ENTITIES = meta.entities;
const STRIDE = ENTITIES.length * 3;
const { scale: SCALE, missing: MISSING } = meta.tracks;
export const L = meta.pitch.length, W = meta.pitch.width;

// ---------- Body poses (optional, loaded afterwards in chunks) ----------
export const POSES = meta.poses ?? null;
export const PLAYER_SLOTS = ENTITIES.map((e) => e.kind === 'player').reduce((acc, isPlayer, i) => {
  if (isPlayer) acc.set(i, acc.size);
  return acc;
}, new Map());
export const JOINTS = POSES ? POSES.skeleton.joints : [];
export const BONES = POSES ? POSES.skeleton.bones : [];
export const J = JOINTS.length;
export const JOINT_INDEX = Object.fromEntries(JOINTS.map((j, i) => [j.name, i]));
const chunkCache = new Map(); // chunk number -> Int16Array | null (loading) | false (missing)

export function poseChunk(frame) {
  const c = Math.floor(frame / POSES.chunkFrames);
  if (c < 0 || c >= POSES.chunks) return null;
  const cached = chunkCache.get(c);
  if (cached !== undefined) return cached || null;
  chunkCache.set(c, null);
  fetch(base + POSES.path.replace('{chunk}', String(c).padStart(3, '0')), { cache: 'no-cache' })
    .then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(new Error(r.statusText))))
    .then((buf) => {
      chunkCache.set(c, new Int16Array(buf));
      for (const key of chunkCache.keys()) if (Math.abs(key - c) > 4) chunkCache.delete(key);
    })
    .catch((err) => {
      console.warn(`pose chunk ${c} not loaded, its players are drawn without a pose:`, err);
      chunkCache.set(c, false);
    });
  return null;
}

/** Joint positions of a player at frame t in Three coordinates; root = position on the ground. */
export function samplePose(slot, t, root, out) {
  if (!POSES) return false;   // a scene without poses: the caller draws the simple figure
  const f0 = Math.min(N - 1, Math.max(0, Math.floor(t)));
  const f1 = Math.min(N - 1, f0 + 1);
  const c0 = poseChunk(f0);
  if (!c0) return false;
  const perFrame = PLAYER_SLOTS.size * J * 3;
  const o0 = (f0 % POSES.chunkFrames) * perFrame + slot * J * 3;
  if (c0[o0] === POSES.missing) return false;
  let c1 = poseChunk(f1);
  let o1 = (f1 % POSES.chunkFrames) * perFrame + slot * J * 3;
  if (!c1 || c1[o1] === POSES.missing) { c1 = c0; o1 = o0; }
  const a = t - f0, k = POSES.scale;
  for (let j = 0; j < J; j++) {
    const i0 = o0 + j * 3, i1 = o1 + j * 3;
    const x = c0[i0] + (c1[i1] - c0[i0]) * a;
    const y = c0[i0 + 1] + (c1[i1 + 1] - c0[i0 + 1]) * a;
    const z = c0[i0 + 2] + (c1[i1 + 2] - c0[i0 + 2]) * a;
    out[j].set(root.x + x * k, z * k, root.z - y * k);
  }
  return true;
}

/** Position of an object at the (fractional) frame t, in Three coordinates. */
export function sample(entity, t, out) {
  const f0 = Math.min(N - 1, Math.max(0, Math.floor(t)));
  const f1 = Math.min(N - 1, f0 + 1);
  const i0 = f0 * STRIDE + entity * 3, i1 = f1 * STRIDE + entity * 3;
  if (data[i0] === MISSING) return false;
  const a = data[i1] === MISSING ? 0 : t - f0;
  const x = data[i0] + (data[i1] - data[i0]) * a;
  const y = data[i0 + 1] + (data[i1 + 1] - data[i0 + 1]) * a;
  const z = data[i0 + 2] + (data[i1 + 2] - data[i0 + 2]) * a;
  out.set(x * SCALE, z * SCALE, -y * SCALE); // pitch: x length, y width, z up
  return true;
}
