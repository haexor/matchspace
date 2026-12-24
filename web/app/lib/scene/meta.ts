// Match metadata (format matchspace-track): the types of the fields the viewer relies on and their validation.
// Fields that only the scene modules read (pitch texture, looks, events, ...) are passed through unchecked.

export interface PitchMeta {
  length: number
  width: number
  backdrop?: { sky?: string, [key: string]: unknown }
  [key: string]: unknown
}

export interface TeamMeta {
  name: string
  color: string
  /** Body preset of the template figure this team wears (tools/kit_sheet.py --figure; lib/scene/presets.ts). */
  figure?: string
  [key: string]: unknown
}

export interface Period {
  id: number
  startFrame: number
  clockStartS?: number
}

export interface PlayerEntity {
  kind: 'player'
  id: string
  team: string
  number?: number | null
  label?: string
  role?: string
  /** A kit of the player's own measured from the video (goalkeeper or beside the pitch; tools/keeper_role.py): sRGB hex colours. */
  kit?: { shirt: string, shorts: string, socks: string }
  /** Body preset of the player's girth class (tools/body_girth.py), before the team's preset. */
  figure?: string
  /** Girth measured from the video (tools/body_girth.py). */
  build?: { girth?: number | null, girthClass?: 'slim' | 'average' | 'broad', girthFrames?: { front: number, side: number }, [key: string]: unknown }
  [key: string]: unknown
}

export interface BallEntity {
  kind: 'ball'
  id: string
  [key: string]: unknown
}

export type Entity = PlayerEntity | BallEntity

export interface JointDef {
  name: string
  radius: number
  part: string
}

export interface BoneDef {
  from: number
  to: number
  radius: number
  part: string
}

export interface PosesMeta {
  path: string
  chunkFrames: number
  chunks: number
  scale: number
  missing: number
  synthetic?: boolean
  estimatedShare?: number
  skeleton: { joints: JointDef[], bones: BoneDef[] }
}

export interface QualityMeta {
  ok: boolean
  near?: boolean
  leadHeightPx?: number
  minPx?: number
  ballJumps?: number
}

export interface SceneMeta {
  fps: number
  frames: number
  pitch: PitchMeta
  teams: Record<string, TeamMeta>
  periods: Period[]
  entities: Entity[]
  tracks: { file: string, scale: number, missing: number }
  source: { name: string, [key: string]: unknown }
  poses: PosesMeta | null
  quality: QualityMeta | null
  // read by the scene modules (looks.js, stadium.js) and the page that shows the original video
  looks?: unknown
  reference?: unknown
  /** tools/motion_update.py: version of the code that computed the motion and the folder of the previous one (page /compare). */
  motion?: unknown
  /** tools/light_estimate.py: the light measured from the players' shadows (lighting.ts parseLight). */
  light?: unknown
  /** tools/camera_look.py: the source camera's look (camera-look.ts readCameraLook). */
  cameraLook?: unknown
  /** tools/camera_path.py: the broadcast camera of every frame (camera-path.ts readCameraPathMeta; feature 032). */
  cameraPath?: unknown
}

/** Folder of the previous motion next to the scene (`meta.motion.previous`, e.g. "motion.previous/"); null when there is none or the
 *  value is not a plain folder name (it becomes part of a URL). */
export function previousMotion(meta: SceneMeta): string | null {
  const motion = meta.motion
  if (!isRec(motion) || typeof motion.previous !== 'string') return null
  const folder = motion.previous.replace(/\/$/, '')
  return /^[A-Za-z0-9._-]+$/.test(folder) && folder !== '.' && folder !== '..' ? `${folder}/` : null
}

/** How the previous motion of a scene came out: the scene has none, it loaded, or its request failed. */
export type PreviousMotion = 'absent' | 'loaded' | 'failed'

type Rec = Record<string, unknown>

const isRec = (value: unknown): value is Rec => typeof value === 'object' && value !== null && !Array.isArray(value)

function fail(path: string, expected: string): never {
  throw new TypeError(`meta.json: ${path} must be ${expected}`)
}

function rec(value: unknown, path: string): Rec {
  return isRec(value) ? value : fail(path, 'an object')
}

function list(value: unknown, path: string): unknown[] {
  return Array.isArray(value) ? value : fail(path, 'an array')
}

function str(value: unknown, path: string): string {
  return typeof value === 'string' ? value : fail(path, 'a string')
}

function num(value: unknown, path: string): number {
  return typeof value === 'number' && Number.isFinite(value) ? value : fail(path, 'a number')
}

function positive(value: unknown, path: string): number {
  const n = num(value, path)
  return n > 0 ? n : fail(path, 'positive')
}

function optNum(value: unknown, path: string): number | undefined {
  return value === undefined || value === null ? undefined : num(value, path)
}

function entity(value: unknown, path: string): Entity {
  const e = rec(value, path)
  const id = str(e.id, `${path}.id`)
  if (e.kind === 'ball') return { ...e, kind: 'ball', id }
  if (e.kind !== 'player') return fail(`${path}.kind`, '"player" or "ball"')
  const team = str(e.team, `${path}.team`)
  return { ...e, kind: 'player', id, team }
}

function poses(value: unknown): PosesMeta {
  const p = rec(value, 'poses')
  const skeleton = rec(p.skeleton, 'poses.skeleton')
  const joints = list(skeleton.joints, 'poses.skeleton.joints').map((j, i): JointDef => {
    const r = rec(j, `poses.skeleton.joints[${i}]`)
    return { name: str(r.name, `poses.skeleton.joints[${i}].name`), radius: num(r.radius, `poses.skeleton.joints[${i}].radius`), part: str(r.part, `poses.skeleton.joints[${i}].part`) }
  })
  const bones = list(skeleton.bones, 'poses.skeleton.bones').map((b, i): BoneDef => {
    const r = rec(b, `poses.skeleton.bones[${i}]`)
    const at = (name: string) => {
      const n = num(r[name], `poses.skeleton.bones[${i}].${name}`)
      return Number.isInteger(n) && n >= 0 && n < joints.length ? n : fail(`poses.skeleton.bones[${i}].${name}`, 'a joint index')
    }
    return { from: at('from'), to: at('to'), radius: num(r.radius, `poses.skeleton.bones[${i}].radius`), part: str(r.part, `poses.skeleton.bones[${i}].part`) }
  })
  return {
    path: str(p.path, 'poses.path'),
    chunkFrames: positive(p.chunkFrames, 'poses.chunkFrames'),
    chunks: positive(p.chunks, 'poses.chunks'),
    scale: positive(p.scale, 'poses.scale'),
    missing: num(p.missing, 'poses.missing'),
    synthetic: p.synthetic === true,
    estimatedShare: optNum(p.estimatedShare, 'poses.estimatedShare'),
    skeleton: { joints, bones },
  }
}

function quality(value: unknown): QualityMeta {
  const q = rec(value, 'quality')
  return {
    ok: q.ok === true,
    near: q.near === true,
    leadHeightPx: optNum(q.leadHeightPx, 'quality.leadHeightPx'),
    minPx: optNum(q.minPx, 'quality.minPx'),
    ballJumps: optNum(q.ballJumps, 'quality.ballJumps'),
  }
}

/** Validates the fields of meta.json that the viewer relies on; throws a TypeError naming the first one that is wrong. */
export function parseMeta(raw: unknown): SceneMeta {
  const m = rec(raw, 'meta')
  const pitch = rec(m.pitch, 'pitch')
  const tracks = rec(m.tracks, 'tracks')
  const periods = list(m.periods, 'periods').map((p, i): Period => {
    const r = rec(p, `periods[${i}]`)
    return { id: num(r.id, `periods[${i}].id`), startFrame: num(r.startFrame, `periods[${i}].startFrame`), clockStartS: optNum(r.clockStartS, `periods[${i}].clockStartS`) }
  })
  if (!periods.length) fail('periods', 'not empty')
  const teams = Object.fromEntries(Object.entries(rec(m.teams, 'teams')).map(([key, t]) => {
    const r = rec(t, `teams.${key}`)
    return [key, { ...r, name: str(r.name, `teams.${key}.name`), color: str(r.color, `teams.${key}.color`) }]
  }))
  const entities = list(m.entities, 'entities').map((e, i) => entity(e, `entities[${i}]`))
  const meta: SceneMeta = {
    ...m,
    fps: positive(m.fps, 'fps'),
    frames: positive(m.frames, 'frames'),
    pitch: { ...pitch, length: positive(pitch.length, 'pitch.length'), width: positive(pitch.width, 'pitch.width') },
    teams,
    periods,
    entities,
    tracks: { file: str(tracks.file, 'tracks.file'), scale: positive(tracks.scale, 'tracks.scale'), missing: num(tracks.missing, 'tracks.missing') },
    source: { ...rec(m.source, 'source'), name: str(rec(m.source, 'source').name, 'source.name') },
    poses: m.poses === undefined || m.poses === null ? null : poses(m.poses),
    quality: m.quality === undefined || m.quality === null ? null : quality(m.quality),
  }
  for (const e of entities) {
    if (e.kind === 'player' && !(e.team in teams)) fail(`entities ${e.id}.team`, 'a key of teams')
  }
  return meta
}
