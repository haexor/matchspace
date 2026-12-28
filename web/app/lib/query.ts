// URL query of the pages, parsed once into a typed options object. Every parser takes the route query
// (vue-router's `route.query` fits) and never throws: a parameter that is missing or invalid gives its default.
import { parseQuality } from './scene/quality'
import type { Quality } from './scene/quality'
import { LOOK_PARTS } from './scene/camera-look'
import type { LookPart } from './scene/camera-look'
import { COMPARE_VIEWS } from './scene/compare-view'
import type { CompareView } from './scene/compare-view'

/** The shape of vue-router's LocationQuery; a repeated parameter arrives as an array, a bare `?name` as null. */
export type RawQuery = Record<string, string | null | Array<string | null> | undefined>

/** Settings of the address that a link to another scene page keeps: the quality gate, the drawing level and how the figures look. */
const CARRIED = ['far', 'quality', 'fx', 'face', 'figure', 'kit'] as const

/** The settings above as the address gives them; the link adds its own parameters (undefined takes one out). */
export function carriedSettings(q: RawQuery): RawQuery {
  return Object.fromEntries(CARRIED.filter((name) => has(q, name)).map((name) => [name, q[name]]))
}

/** `broadcast`: the scene's broadcast camera (only where the scene has a camera path, feature 032). */
export type CameraMode = 'free' | 'follow' | 'fp' | 'broadcast'
export type LookMode = 'body' | 'sticks' | 'simple'
/** Figure layers: 'both' is the normal figure, 'skin' the bare body, 'cloth' only the garments. */
export type Layer = 'both' | 'skin' | 'cloth'
/** Body model: the template built from MakeHuman (tools/template_build.py) or the previous reshaped model. */
export type Figure = 'template' | 'legacy'
export type Side = 'front' | 'back'

export const DEFAULT_MATCH = 'game1'

const MODES: readonly CameraMode[] = ['free', 'follow', 'fp', 'broadcast']
const LOOKS: readonly LookMode[] = ['body', 'sticks', 'simple']
const LAYERS: readonly Layer[] = ['both', 'skin', 'cloth']
const FIGURES: readonly Figure[] = ['template', 'legacy']
const SIDES: readonly Side[] = ['front', 'back']

const has = (q: RawQuery, name: string) => q[name] !== undefined

/** The first value of a parameter; null when it is missing or has no value. */
function text(q: RawQuery, name: string): string | null {
  const value = q[name]
  return (Array.isArray(value) ? value[0] : value) ?? null
}

/** A number from the URL; `fallback` when the parameter is missing, empty or no number (0 is a value). */
function numberParam(q: RawQuery, name: string, fallback: number): number
function numberParam(q: RawQuery, name: string, fallback: null): number | null
function numberParam(q: RawQuery, name: string, fallback: number | null): number | null {
  const raw = text(q, name)
  const value = raw === null || raw.trim() === '' ? NaN : Number(raw)
  return Number.isFinite(value) ? value : fallback
}

function choice<T extends string>(q: RawQuery, name: string, allowed: readonly T[], fallback: T): T {
  const raw = text(q, name)
  return allowed.find((a) => a === raw) ?? fallback
}

/** Parameters every page that shows a scene understands. */
export interface SceneQuery {
  /** Scene folder under data/. Not validated here: the loader checks it before it becomes part of a path. */
  match: string
  /** Open a scene although its quality gate failed. */
  far: boolean
  /** Player id, null when not given. */
  player: string | null
  /** Clothing as shells from the kit sheet (default); kit=0 shows the old body texture. */
  kit: boolean
  /** figure=legacy shows the previous body model. */
  figure: Figure
  /** False at quality low (fx=0): no ambient occlusion, edge smoothing and physical skin and fabric shading. */
  fx: boolean
  /** quality=high|standard|low (scene/quality.ts); fx=0 is low, fx=1 high, standard by default. */
  quality: Quality
  /** cloth=0/1: cloth motion of shirt and shorts (025); null when the address does not say, then the viewer's stored choice counts. */
  cloth: boolean | null
  /** face=video: no image-AI face for anyone, every figure shows its standard face (019 US4); face=ai (default): the image-AI face where
   *  the video holds enough information about it (tools/face_standard.py). */
  face: FaceLayer
}

export const FACE_LAYERS = ['ai', 'video'] as const
export type FaceLayer = typeof FACE_LAYERS[number]

function sceneQuery(q: RawQuery): SceneQuery {
  const quality = parseQuality(text(q, 'quality') || null, has(q, 'fx') ? text(q, 'fx') : null)
  return {
    match: text(q, 'match') || DEFAULT_MATCH,
    far: text(q, 'far') === '1',
    player: text(q, 'player') || null,
    kit: text(q, 'kit') !== '0',
    figure: choice(q, 'figure', FIGURES, 'template'),
    fx: quality !== 'low',
    quality,
    face: choice(q, 'face', FACE_LAYERS, 'ai'),
    cloth: text(q, 'cloth') === '0' ? false : text(q, 'cloth') === '1' ? true : null,
  }
}

/** `/`: the match viewer. */
export interface MatchQuery extends SceneQuery {
  /** Start time in seconds; null when not given. */
  t: number | null
  mode: CameraMode
  look: LookMode
  /** Follow camera: factor of the distance (below 1 is closer). */
  zoom: number
  /** Follow camera: degrees rotated around the player. */
  orbit: number
  /** Follow camera: height as a multiple; 0 is a level camera. */
  tilt: number
  /** view=top: start in the tactical view. */
  topView: boolean
  /** ui=0: no controls and texts (for videos). */
  ui: boolean
  /** labels=0: no number tags and rings. */
  labels: boolean
  /** trail=0: no ball trail. */
  trail: boolean
  /** ref=0: do not show the original video. */
  reference: boolean
  /** bake=1 (any value): expose window.__bake for tools/avatar_bake.py. */
  bake: boolean
  /** check=1: expose window.__figureCheck, the garment penetration check (tools/viewer_shot.py --penetration), and window.__clothReport
   *  (tools/viewer_shot.py --cloth-report, 025). */
  check: boolean
  /** fidelity=1: expose window.__fidelity for tools/fidelity_report.py (the scene runs deterministically, the camera is set from outside). */
  fidelity: boolean
  /** meter=1: show the mean frame time and the GPU in the scene info (022 R1). */
  meter: boolean
  /** sky=0: today's hemisphere light instead of the sky light (022 US1), for before/after comparison. */
  sky: boolean
  /** film=0/1: the camera look as a whole (022 US4); null when the address does not say, then the viewer's stored choice counts. */
  film: boolean | null
  /** film.<part>=0/1: one part of the camera look for this page load (softness, grain, bloom, vignette, dof). */
  filmParts: Partial<Record<LookPart, boolean>>
  layer: Layer
}

/** The `film.<part>` parameters that are given as 0 or 1. */
function filmParts(q: RawQuery): Partial<Record<LookPart, boolean>> {
  const out: Partial<Record<LookPart, boolean>> = {}
  for (const part of LOOK_PARTS) {
    const raw = text(q, `film.${part}`)
    if (raw === '0' || raw === '1') out[part] = raw === '1'
  }
  return out
}

export function parseMatchQuery(q: RawQuery): MatchQuery {
  return {
    ...sceneQuery(q),
    t: has(q, 't') ? numberParam(q, 't', 0) : null, // a start time that is no number would make every position NaN
    mode: choice(q, 'mode', MODES, 'free'),
    look: choice(q, 'look', LOOKS, 'body'),
    zoom: numberParam(q, 'zoom', 1),
    orbit: numberParam(q, 'orbit', 0),
    tilt: numberParam(q, 'tilt', 1),
    topView: text(q, 'view') === 'top',
    ui: text(q, 'ui') !== '0',
    labels: text(q, 'labels') !== '0',
    trail: text(q, 'trail') !== '0',
    reference: text(q, 'ref') !== '0',
    bake: has(q, 'bake'),
    check: text(q, 'check') === '1',
    fidelity: text(q, 'fidelity') === '1',
    meter: text(q, 'meter') === '1',
    sky: text(q, 'sky') !== '0',
    film: text(q, 'film') === '0' ? false : text(q, 'film') === '1' ? true : null,
    filmParts: filmParts(q),
    layer: choice(q, 'layer', LAYERS, 'both'),
  }
}

/** Close-up camera of /player: height and distance in metres, viewing direction in degrees, optional sideways shift of the target. */
export interface CameraShot {
  height: number
  distance: number
  turn: number
  aside: number
}

/** `cam=height,distance,turn[,aside]`; null unless it has three or four finite numbers. */
function cameraShot(q: RawQuery): CameraShot | null {
  const parts = (text(q, 'cam') ?? '').split(',').map(Number)
  if ((parts.length !== 3 && parts.length !== 4) || !parts.every(Number.isFinite)) return null
  const [height, distance, turn, aside = 0] = parts as [number, number, number, number?]
  return { height, distance, turn, aside }
}

/** `/player`: one player on their own. */
export interface PlayerQuery extends SceneQuery {
  /** Frame of the pose; null: the middle of the scene. */
  frame: number | null
  /** tpose=1: rest pose instead of the pose of the frame. */
  tpose: boolean
  /** turn=0: the turntable stands still (the figure faces the camera of `cam`). */
  turn: boolean
  layer: Layer
  cam: CameraShot | null
}

export function parsePlayerQuery(q: RawQuery): PlayerQuery {
  return {
    ...sceneQuery(q),
    frame: numberParam(q, 'frame', null),
    tpose: text(q, 'tpose') === '1',
    turn: text(q, 'turn') !== '0',
    layer: choice(q, 'layer', LAYERS, 'both'),
    cam: cameraShot(q),
  }
}

/** `/play`: control a player. */
export type PlayQuery = SceneQuery

export function parsePlayQuery(q: RawQuery): PlayQuery {
  return sceneQuery(q)
}

/** `/squad`: every figure of a scene in the T-pose. */
export interface SquadQuery extends SceneQuery {
  /** turn=0: the turntables stand still. */
  turn: boolean
  /** Which side faces the camera while the turntables stand still. */
  side: Side
  /** origins=1: the sheet of the attributes' origins is open (019 US5). */
  origins: boolean
}

export function parseSquadQuery(q: RawQuery): SquadQuery {
  return {
    ...sceneQuery(q),
    turn: text(q, 'turn') !== '0',
    side: choice(q, 'side', SIDES, 'front'),
    origins: text(q, 'origins') === '1',
  }
}

/** Playback speeds of /compare. */
export const COMPARE_SPEEDS = [0.25, 0.5, 1] as const
export type CompareSpeed = (typeof COMPARE_SPEEDS)[number]

/** `/compare`: one player's current motion with the previous one as a ghost (tools/motion_update.py keeps it). */
export interface CompareQuery extends SceneQuery {
  /** Range in scene seconds; null: from the start / to the end. */
  from: number | null
  to: number | null
  speed: CompareSpeed
  /** ghost=0 hides the previous motion. */
  ghost: boolean
  /** Camera angle around the figure (lib/scene/compare-view.ts); free when missing or unknown. */
  view: CompareView
}

export function parseCompareQuery(q: RawQuery): CompareQuery {
  const from = numberParam(q, 'from', null)
  const to = numberParam(q, 'to', null)
  const speed = numberParam(q, 'speed', 0.25)
  return {
    ...sceneQuery(q),
    from: from !== null && from >= 0 ? from : null,
    to: to !== null && to >= 0 && (from === null || to > from) ? to : null,
    speed: COMPARE_SPEEDS.find((s) => s === speed) ?? 0.25,
    ghost: text(q, 'ghost') !== '0',
    view: choice(q, 'view', COMPARE_VIEWS, 'free'),
  }
}

/** Frame range of `/compare`: `from`/`to` in scene seconds, clamped to the loaded track (0 to its final frame). */
export function compareFrames(from: number | null, to: number | null, fps: number, frames: number): { first: number, last: number } {
  const end = Math.max(0, frames - 1)
  const first = Math.min(end, Math.max(0, Math.round((from ?? 0) * fps)))
  const last = Math.max(first, Math.min(end, to === null ? end : Math.round(to * fps)))
  return { first, last }
}

/** `/review`: the disputed spots of a scene (served by tools/review_server.py). */
export interface ReviewQuery {
  /** Spot to open, counted from 1; the page checks it against the number of spots. */
  spot: number | null
}

export function parseReviewQuery(q: RawQuery): ReviewQuery {
  const spot = parseInt(text(q, 'spot') ?? '', 10) // as the review page always read it: '6x' opens spot 6
  return { spot: spot >= 1 ? spot : null }
}

/** `/fidelity`: the owner's view of a scene's fidelity report (tools/fidelity_report.py). */
export interface FidelityQuery {
  /** Scene folder under data/ (checked by the loader before it becomes part of a path). */
  match: string
  /** `latest`, `baseline` or a history stamp; checked by `reportFile` before it becomes part of a path. */
  run: string
  /** Frame of the moment shown in detail; null: the moment of the largest drop, else the first. */
  moment: number | null
  /** Player highlighted in that moment; null: the worst one. */
  player: string | null
}

export function parseFidelityQuery(q: RawQuery): FidelityQuery {
  const moment = numberParam(q, 'moment', null)
  return {
    match: text(q, 'match') || DEFAULT_MATCH,
    run: text(q, 'run') || 'latest',
    moment: moment !== null && Number.isInteger(moment) && moment >= 0 ? moment : null,
    player: text(q, 'player') || null,
  }
}
