// The picture of a real camera (022 US4, research R6): the source camera's lens softness, sensor grain, glow around bright kit and sky,
// corner darkening; depth of field and motion blur on high. Every strength comes from `meta.cameraLook` (tools/camera_look.py), clamped
// when read; without it the defaults below. Only the match view asks for the look (stage option `film`); the fidelity hook forces it off.
import type { QualityEffects } from './quality'

// Motion blur (R6) follows with its own pass; until then it has no switch.
export const LOOK_PARTS = ['softness', 'grain', 'bloom', 'vignette', 'dof'] as const
/** Parts that `auto` leaves off even where the level offers them. Depth of field (owner, 2026-12-03): at broadcast distance it changes
 *  nothing visible and costs a second scene render; a viewer can still switch it on at high. */
const AUTO_OFF: readonly LookPart[] = ['dof']
export type LookPart = typeof LOOK_PARTS[number]
export type LookParts = Record<LookPart, boolean>
/** A viewer's stored choice for one part: `auto` follows the quality level. */
export type PartSetting = 'on' | 'off' | 'auto'

export interface CameraLook {
  /** Lens softness: blur radius in px at 1080 lines. */
  softness: number
  /** Standard deviation of the luminance grain, display units 0..1. */
  noise: number
  bloom: { threshold: number, strength: number, radius: number }
  /** Share of the brightness lost in the corners. */
  vignette: number
  /** Exposure time per frame (s), for motion blur. */
  shutter: number
  /** Depth of field at the view target: aperture (mm) and the largest blur (px at 1080 lines). */
  focus: { apertureMm: number, maxBlurPx: number }
  source: 'video' | 'default'
}

/** Values when the scene has no measured look: a mild consumer-camera picture at 25 fps with a half-frame shutter. */
export const DEFAULT_LOOK: CameraLook = {
  softness: 0.7,
  noise: 0.015,
  bloom: { threshold: 1.0, strength: 0.2, radius: 0.3 },
  vignette: 0.12,
  shutter: 1 / 50,
  focus: { apertureMm: 2, maxBlurPx: 3 },
  source: 'default',
}

const clamp = (v: unknown, lo: number, hi: number, fallback: number) =>
  typeof v === 'number' && Number.isFinite(v) ? Math.min(hi, Math.max(lo, v)) : fallback
const record = (v: unknown): Record<string, unknown> => (v && typeof v === 'object' ? v as Record<string, unknown> : {})

/** `meta.cameraLook` clamped to the data-model ranges; a missing block or field gives the default. Never throws. */
export function readCameraLook(block: unknown, fps = 25): CameraLook {
  const b = record(block)
  const bloom = record(b.bloom)
  const focus = record(b.focus)
  const d = DEFAULT_LOOK
  return {
    softness: clamp(b.softness, 0, 2, d.softness),
    noise: clamp(b.noise, 0, 0.1, d.noise),
    bloom: {
      threshold: clamp(bloom.threshold, 0.8, 1.5, d.bloom.threshold),
      strength: clamp(bloom.strength, 0, 1, d.bloom.strength),
      radius: clamp(bloom.radius, 0, 1, d.bloom.radius),
    },
    vignette: clamp(b.vignette, 0, 0.5, d.vignette),
    shutter: clamp(b.shutter, 0, 1 / Math.max(1, fps), Math.min(d.shutter, 1 / Math.max(1, fps))),
    focus: {
      apertureMm: clamp(focus.apertureMm, 0, Infinity, d.focus.apertureMm),
      maxBlurPx: clamp(focus.maxBlurPx, 0, Infinity, d.focus.maxBlurPx),
    },
    source: b.source === 'video' ? 'video' : 'default',
  }
}

/** Whether a level offers a part at all (research R8): depth of field on high only, the rest from standard on. */
export function offered(part: LookPart, effects: QualityEffects): boolean {
  if (part === 'dof') return effects.dof
  return effects.film
}

export interface PartsInput {
  effects: QualityEffects
  /** The stage asked for the look (match view only) and the address did not switch it off (`film=0`). */
  film: boolean
  /** fidelity=1: every part off, whatever else is set. */
  fidelity: boolean
  /** `film.<part>` of the address; wins over the stored choice. */
  address: Partial<Record<LookPart, boolean>>
  /** The viewer's stored choice; ignored with ui=0, so tool pictures follow the address only. */
  stored: Partial<Record<LookPart, PartSetting>>
  ui: boolean
}

/** Which parts are on. `on` and `auto` follow what the level offers (the panel disables the rest), `auto` without AUTO_OFF; the
 *  address can force a part on any level with the look. */
export function resolveParts(o: PartsInput): LookParts {
  const anyFilm = o.effects.film
  const out = {} as LookParts
  for (const part of LOOK_PARTS) {
    if (!o.film || o.fidelity || !anyFilm) { out[part] = false; continue }
    const forced = o.address[part]
    if (forced !== undefined) { out[part] = forced; continue }
    const stored = o.ui ? o.stored[part] : undefined
    out[part] = offered(part, o.effects) && (stored === 'on' || (stored !== 'off' && !AUTO_OFF.includes(part)))
  }
  return out
}

/** What the address says about the look (`film`, `film.<part>`). */
export interface AddressLook {
  all: boolean | null
  parts: Partial<Record<LookPart, boolean>>
}

/** The address without the setting a switch has just changed (`part`, or the whole look when null), so that the switch counts and not the
 *  address the page was opened with; `param` is the parameter to take out of the address. */
export function releaseAddress(address: AddressLook, part: LookPart | null): { address: AddressLook, param: string } {
  if (part === null) return { address: { ...address, all: null }, param: 'film' }
  const { [part]: _released, ...parts } = address.parts
  return { address: { ...address, parts }, param: `film.${part}` }
}

const STORE_KEY = 'matchspace.film'

export interface StoredLook {
  /** The look as a whole; false switches every part off. */
  all: boolean
  parts: Partial<Record<LookPart, PartSetting>>
}

/** The viewer's stored look settings; a missing or broken entry gives everything on auto. */
export function loadStoredLook(storage: Pick<Storage, 'getItem'> | null): StoredLook {
  try {
    const raw = storage?.getItem(STORE_KEY)
    const v = record(raw ? JSON.parse(raw) : null)
    const parts: Partial<Record<LookPart, PartSetting>> = {}
    const p = record(v.parts)
    for (const part of LOOK_PARTS) if (p[part] === 'on' || p[part] === 'off' || p[part] === 'auto') parts[part] = p[part] as PartSetting
    return { all: v.all !== false, parts }
  } catch {
    return { all: true, parts: {} }
  }
}

/** Stores the look settings; throws when the browser refuses (the panel shows that as a toast). */
export function saveStoredLook(storage: Pick<Storage, 'setItem'>, look: StoredLook): void {
  storage.setItem(STORE_KEY, JSON.stringify(look))
}

/** Softness: a separable Gaussian, run once across and once down (`direction` in texels). Taps at 0.75 σ out to 3 σ. */
export const SOFTNESS_SHADER = {
  uniforms: { tDiffuse: { value: null }, direction: { value: [0, 0] as [number, number] } },
  vertexShader: 'varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
  fragmentShader: `uniform sampler2D tDiffuse; uniform vec2 direction; varying vec2 vUv;
    void main() {
      vec4 sum = vec4(0.0); float total = 0.0;
      for (int i = -4; i <= 4; i++) {
        float x = float(i) * 0.75;
        float w = exp(-0.5 * x * x);
        sum += w * texture2D(tDiffuse, vUv + direction * x);
        total += w;
      }
      gl_FragColor = sum / total;
    }`,
}

/** Grain: luminance noise with standard deviation `amount` (uniform on ±√3·amount), a new pattern per `seed`, in cells of `cell` px (the
 *  size of a source pixel at 1080 lines, as the measured noise is per source pixel). */
export const GRAIN_SHADER = {
  uniforms: { tDiffuse: { value: null }, amount: { value: 0 }, seed: { value: 0 }, cell: { value: 1 }, resolution: { value: [1, 1] as [number, number] } },
  vertexShader: SOFTNESS_SHADER.vertexShader,
  fragmentShader: `uniform sampler2D tDiffuse; uniform float amount; uniform float seed; uniform float cell; uniform vec2 resolution; varying vec2 vUv;
    // integer hash (PCG 2D): no rows, columns or diagonals, unlike the sine and fract hashes on some GPUs
    uvec2 pcg(uvec2 v) {
      v = v * 1664525u + 1013904223u;
      v.x += v.y * 1664525u; v.y += v.x * 1664525u;
      v ^= v >> 16u;
      v.x += v.y * 1664525u; v.y += v.x * 1664525u;
      v ^= v >> 16u;
      return v;
    }
    void main() {
      vec4 c = texture2D(tDiffuse, vUv);
      uvec2 h = pcg(uvec2(floor(vUv * resolution / cell)) + uvec2(uint(seed) * 7919u, uint(seed) * 104729u));
      float n = (float(h.x) / 4294967295.0 - 0.5) * 2.0 * 1.7320508 * amount;
      gl_FragColor = vec4(clamp(c.rgb + n, 0.0, 1.0), c.a);
    }`,
}

/** Vignette: the brightness falls with the squared distance from the centre, by `amount` in the corners. */
export const VIGNETTE_SHADER = {
  uniforms: { tDiffuse: { value: null }, amount: { value: 0 } },
  vertexShader: SOFTNESS_SHADER.vertexShader,
  fragmentShader: `uniform sampler2D tDiffuse; uniform float amount; varying vec2 vUv;
    void main() {
      vec4 c = texture2D(tDiffuse, vUv);
      vec2 d = (vUv - 0.5) * 2.0;
      gl_FragColor = vec4(c.rgb * (1.0 - amount * dot(d, d) * 0.5), c.a);
    }`,
}

/** Vignette factor at a picture position (uv 0..1), the shader's formula: 1 in the centre, 1 − amount in the corners. */
export function vignetteFactor(u: number, v: number, amount: number): number {
  const x = (u - 0.5) * 2, y = (v - 0.5) * 2
  return 1 - amount * (x * x + y * y) * 0.5
}

/** Softness blur step in texels for a picture `height` pixels high (the radius is given at 1080 lines). */
export function softnessTexels(softness: number, height: number): number {
  return softness * Math.max(1, height) / 1080
}
