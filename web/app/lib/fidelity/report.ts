// The fidelity report (tools/fidelity_report.py; contracts/files.md of specs/019) for the owner's page /fidelity: parsed and checked here,
// never trusted as it comes. Pure functions: parsing, the order of the players (worst first) and the change labels.

export const COLOUR_REGIONS = ['shirt', 'shorts', 'socks', 'skin', 'hair'] as const
export type ColourRegion = typeof COLOUR_REGIONS[number]
export const REASONS = ['cutOff', 'occluded', 'noMask', 'noPose', 'camera', 'notDetected'] as const
export type Reason = typeof REASONS[number]
/** Measures where a smaller value is better; the others (iou, stripes) are better when larger. */
const LOWER = new Set(['positionM', 'acrossM', 'alongM', 'ballM', 'pitch.deltaE', 'deltaE.all', ...COLOUR_REGIONS.map((r) => `deltaE.${r}`)])
const HIGHER = new Set(['iou', 'pitch.stripeCorrelation', 'score'])

export interface MeasuredPlayer {
  id: string
  status: 'measured'
  positionM: number
  acrossM: number
  alongM: number
  iou: number
  deltaE: Partial<Record<ColourRegion, number | null>>
  crop: string
  numberUnread: boolean
  uncertain: boolean
}
export interface UnmeasuredPlayer { id: string, status: 'notMeasurable', reason: Reason, numberUnread: boolean, uncertain: boolean }
export type PlayerEntry = MeasuredPlayer | UnmeasuredPlayer

export interface Moment {
  frame: number
  time: number
  region: string
  /** Video and render side by side per lens region (the first is `region`); older reports have only `region`. */
  regions: string[]
  players: PlayerEntry[]
  ball: { status: string, reason?: string | null, errorPx?: number, errorM?: number }
  pitch: { deltaE: number | null, contrastRatio: number | null, stripeCorrelation: number | null } | null
}

export interface SummaryValue { mean: number | null, median: number | null, n: number }

export interface FidelityReport {
  scene: string
  cameraCheck: { lineMedianPx: number | null }
  noiseFloor: Record<string, number | null>
  tolerances: { item: Record<string, number | null>, mean: Record<string, number | null> }
  summary: {
    measures: Record<string, SummaryValue>
    pitch: Moment['pitch']
    score: number | null
    counts: { measured: number, notMeasurable: number, uncertain: number, numberUnread: number }
    origins: Record<string, number> | null
  }
  moments: Moment[]
  comparison: {
    against: string
    file: string
    change: Record<string, number | null>
    worse: Array<{ measure: string, change: number, tolerance: number }>
    largestDrop: { frame: number, id: string, measure: string, change: number } | null
  } | null
  circularity: string
  run: { started: string, seconds: number, renderer: string }
}

export class FidelityReportError extends Error {}

type Raw = Record<string, unknown>
const isObj = (v: unknown): v is Raw => typeof v === 'object' && v !== null && !Array.isArray(v)
function obj(v: unknown, what: string): Raw {
  if (!isObj(v)) throw new FidelityReportError(`${what} is not an object`)
  return v
}
function num(v: unknown, what: string): number {
  if (typeof v !== 'number' || !Number.isFinite(v)) throw new FidelityReportError(`${what} is not a number`)
  return v
}
const numOrNull = (v: unknown, what: string): number | null => (v === null || v === undefined ? null : num(v, what))
function str(v: unknown, what: string): string {
  if (typeof v !== 'string') throw new FidelityReportError(`${what} is not text`)
  return v
}
const numbers = (v: unknown, what: string): Record<string, number | null> =>
  Object.fromEntries(Object.entries(isObj(v) ? v : obj(v, what)).map(([k, x]) => [k, numOrNull(x, `${what}.${k}`)]))
/** Relative file path inside the fidelity folder: no way out of it. */
function file(v: unknown, what: string): string {
  const s = str(v, what)
  if (s.startsWith('/') || s.split('/').includes('..') || s.includes('\\')) throw new FidelityReportError(`${what} leaves the report folder`)
  return s
}

function player(v: unknown, i: string): PlayerEntry {
  const p = obj(v, i)
  const base = { id: str(p.id, `${i}.id`), numberUnread: p.numberUnread === true, uncertain: p.uncertain === true }
  if (p.status === 'measured') {
    const de = obj(p.deltaE, `${i}.deltaE`)
    return {
      ...base, status: 'measured', positionM: num(p.positionM, `${i}.positionM`), acrossM: num(p.acrossM, `${i}.acrossM`),
      alongM: num(p.alongM, `${i}.alongM`), iou: num(p.iou, `${i}.iou`), crop: file(p.crop, `${i}.crop`),
      deltaE: Object.fromEntries(COLOUR_REGIONS.map((r) => [r, numOrNull(de[r], `${i}.deltaE.${r}`)])),
    }
  }
  if (p.status === 'notMeasurable') {
    if (!REASONS.includes(p.reason as Reason)) throw new FidelityReportError(`${i}.reason is unknown`)
    return { ...base, status: 'notMeasurable', reason: p.reason as Reason }
  }
  throw new FidelityReportError(`${i}.status is unknown`)
}

function pitch(v: unknown, what: string): Moment['pitch'] {
  if (v === null || v === undefined) return null
  const p = obj(v, what)
  return { deltaE: numOrNull(p.deltaE, `${what}.deltaE`), contrastRatio: numOrNull(p.contrastRatio, `${what}.contrastRatio`),
    stripeCorrelation: numOrNull(p.stripeCorrelation, `${what}.stripeCorrelation`) }
}

export function parseFidelityReport(raw: unknown): FidelityReport {
  const r = obj(raw, 'report')
  if (r.version !== 1) throw new FidelityReportError('unknown report version')
  const s = obj(r.summary, 'summary')
  const measures: Record<string, SummaryValue> = {}
  for (const [k, v] of Object.entries(s)) {
    if (!isObj(v) || !('mean' in v) || !('n' in v)) continue
    measures[k] = { mean: numOrNull(v.mean, `summary.${k}.mean`), median: numOrNull(v.median, `summary.${k}.median`), n: num(v.n, `summary.${k}.n`) }
  }
  const counts = obj(s.counts, 'summary.counts')
  const tol = obj(r.tolerances, 'tolerances')
  const comparison = isObj(r.comparison)
    ? {
        against: str(r.comparison.against, 'comparison.against'),
        file: file(r.comparison.file, 'comparison.file'),
        change: numbers(r.comparison.change, 'comparison.change'),
        worse: (Array.isArray(r.comparison.worse) ? r.comparison.worse : []).map((w, i) => {
          const x = obj(w, `comparison.worse[${i}]`)
          return { measure: str(x.measure, 'measure'), change: num(x.change, 'change'), tolerance: num(x.tolerance, 'tolerance') }
        }),
        largestDrop: isObj(r.comparison.largestDrop)
          ? { frame: num(r.comparison.largestDrop.frame, 'largestDrop.frame'), id: str(r.comparison.largestDrop.id, 'largestDrop.id'),
              measure: str(r.comparison.largestDrop.measure, 'largestDrop.measure'), change: num(r.comparison.largestDrop.change, 'largestDrop.change') }
          : null,
      }
    : null
  if (!Array.isArray(r.moments)) throw new FidelityReportError('moments is not a list')
  const run = obj(r.run, 'run')
  return {
    scene: str(r.scene, 'scene'),
    cameraCheck: { lineMedianPx: numOrNull(obj(r.cameraCheck, 'cameraCheck').lineMedianPx, 'cameraCheck.lineMedianPx') },
    noiseFloor: numbers(r.noiseFloor, 'noiseFloor'),
    tolerances: { item: numbers(tol.item, 'tolerances.item'), mean: numbers(tol.mean, 'tolerances.mean') },
    summary: {
      measures, pitch: pitch(s.pitch, 'summary.pitch'), score: numOrNull(s.score, 'summary.score'),
      counts: { measured: num(counts.measured, 'counts.measured'), notMeasurable: num(counts.notMeasurable, 'counts.notMeasurable'),
        uncertain: num(counts.uncertain, 'counts.uncertain'), numberUnread: num(counts.numberUnread, 'counts.numberUnread') },
      origins: isObj(s.origins) ? Object.fromEntries(Object.entries(s.origins).map(([k, v]) => [k, num(v, `origins.${k}`)])) : null,
    },
    moments: r.moments.map((m, i) => {
      const x = obj(m, `moments[${i}]`)
      const ball = obj(x.ball, `moments[${i}].ball`)
      return {
        frame: num(x.frame, `moments[${i}].frame`), time: num(x.time, `moments[${i}].time`), region: file(x.region, `moments[${i}].region`),
        regions: Array.isArray(x.regions) ? x.regions.map((g, j) => file(g, `moments[${i}].regions[${j}]`)) : [file(x.region, `moments[${i}].region`)],
        players: (Array.isArray(x.players) ? x.players : []).map((p, j) => player(p, `moments[${i}].players[${j}]`)),
        ball: { status: str(ball.status, 'ball.status'), reason: typeof ball.reason === 'string' ? ball.reason : null,
          errorPx: numOrNull(ball.errorPx, 'ball.errorPx') ?? undefined, errorM: numOrNull(ball.errorM, 'ball.errorM') ?? undefined },
        pitch: pitch(x.pitch, `moments[${i}].pitch`),
      }
    }),
    comparison,
    circularity: typeof r.circularity === 'string' ? r.circularity : '',
    run: { started: str(run.started, 'run.started'), seconds: num(run.seconds, 'run.seconds'), renderer: str(run.renderer, 'run.renderer') },
  }
}

/** 0-100 per player as the scene score (100 = as close as the video to itself): position, outline and the mean colour difference. */
export function playerScore(p: MeasuredPlayer, floor: Record<string, number | null>): number {
  const parts: number[] = []
  const lower = (value: number, f: number | null | undefined) => { if (f != null) parts.push(100 * f / Math.max(f, value, 1e-9)) }
  lower(p.positionM, floor.positionM)
  if (floor.iou != null && floor.iou > 0) parts.push(100 * Math.min(1, p.iou / floor.iou))
  const de = Object.values(p.deltaE).filter((v): v is number => v != null)
  if (de.length) lower(de.reduce((a, b) => a + b, 0) / de.length, floor['deltaE.all'])
  return parts.length ? parts.reduce((a, b) => a + b, 0) / parts.length : 0
}

/** Measured players worst first (lowest score), then the not measurable ones by id. */
export function worstFirst(players: readonly PlayerEntry[], floor: Record<string, number | null>): PlayerEntry[] {
  const measured = players.filter((p): p is MeasuredPlayer => p.status === 'measured')
    .map((p) => ({ p, s: playerScore(p, floor) })).sort((a, b) => a.s - b.s || a.p.id.localeCompare(b.p.id)).map((x) => x.p)
  const rest = players.filter((p) => p.status !== 'measured').sort((a, b) => a.id.localeCompare(b.id))
  return [...measured, ...rest]
}

export type ChangeKind = 'better' | 'worse' | 'same' | 'none'

/** How a change of a scene mean reads: worse/better beyond the tolerance of the mean, else the same; none without a change. */
export function changeKind(measure: string, change: number | null | undefined, tolerance: number | null | undefined): ChangeKind {
  if (change == null) return 'none'
  const bad = LOWER.has(measure) ? change : HIGHER.has(measure) ? -change : 0
  const tol = tolerance ?? 0
  if (bad > tol) return 'worse'
  if (-bad > tol) return 'better'
  return 'same'
}

/** The report file of a run: latest, baseline or a history stamp. */
export function reportFile(run: string): string {
  if (run === 'latest' || run === '') return 'report.json'
  if (run === 'baseline') return 'baseline.json'
  if (!/^[0-9TZ:.-]+$/.test(run)) throw new FidelityReportError('unknown run')
  return `history/${run}.json`
}
