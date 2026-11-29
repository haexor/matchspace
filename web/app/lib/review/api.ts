// The review server API (specs/003-own-reference/contracts/review-api.md). Responses are validated here once; the rest of the
// page works with the domain types below. The paths are root-absolute on purpose: the page only works behind tools/review_server.py.

export type Fetcher = typeof fetch
export type Box = [number, number, number, number] // x1, y1, x2, y2 in lens pixels
export type Rect = [number, number, number, number] // x, y, width, height in lens pixels
export type Size = [number, number]
export type Choice = 'proposed' | 'swapped' | 'mapped' | 'unclear'

const CHOICES: readonly Choice[] = ['proposed', 'swapped', 'mapped', 'unclear']

export interface Participant {
  player: string
  letter: string
  boxes: Map<number, Box>
  /** Frames that have a box, ascending. */
  frames: number[]
}

export interface Spot {
  id: string
  kinds: string[]
  /** The frame of the mark. */
  frame: number
  from: number
  to: number
  lens: number
  crop: Rect
  before: Participant[]
  after: Participant[]
  /** Letter after -> letter before; null (or absent) means a new person. */
  proposal: Record<string, string | null>
  number: number | null
}

export interface Answer {
  spot: string
  choice: Choice
  mapping: Record<string, string>
  numbers: Record<string, number>
  repeat: boolean
  source: 'hand' | 'auto'
}

export interface ReviewData {
  scene: string
  fps: number
  lensSize: Size | null
  spots: Spot[]
  answers: Record<string, Answer>
  open: number
}

export interface AnswerBody {
  spot: string
  choice: Choice
  mapping: Record<string, string>
  numbers: Record<string, number>
  repeat: boolean
}

/** What the user decided at a spot; the page adds the spot and the repeat flag. */
export type Decision = Pick<AnswerBody, 'choice' | 'mapping' | 'numbers'>

export interface AnswerResult {
  warnings: string[]
  open: number
}

/** `network`: no usable response; `refused`: the server said no (message is its text); `shape`: the response does not fit the contract. */
export class ReviewApiError extends Error {
  constructor(readonly kind: 'network' | 'refused' | 'shape', message: string, options?: { cause?: unknown }) {
    super(message, options)
    this.name = 'ReviewApiError'
  }
}

type Json = Record<string, unknown>

const isRecord = (v: unknown): v is Json => typeof v === 'object' && v !== null && !Array.isArray(v)
const shape = (what: string): never => { throw new ReviewApiError('shape', `unexpected server response: ${what}`) }

function record(v: unknown, what: string): Json {
  return isRecord(v) ? v : shape(what)
}
function text(v: unknown, what: string): string {
  return typeof v === 'string' ? v : shape(what)
}
function count(v: unknown, what: string): number {
  return typeof v === 'number' && Number.isFinite(v) ? v : shape(what)
}
function list(v: unknown, what: string): unknown[] {
  return Array.isArray(v) ? v : shape(what)
}
function quad(v: unknown, what: string): [number, number, number, number] {
  const a = list(v, what)
  if (a.length !== 4) shape(what)
  return [count(a[0], what), count(a[1], what), count(a[2], what), count(a[3], what)]
}
function size(v: unknown): Size {
  const a = list(v, 'lensSize')
  if (a.length !== 2) shape('lensSize')
  return [count(a[0], 'lensSize'), count(a[1], 'lensSize')]
}
function strings(v: unknown, what: string): Record<string, string> {
  return Object.fromEntries(Object.entries(record(v, what)).map(([k, x]) => [k, text(x, what)]))
}

function participant(raw: unknown): Participant {
  const p = record(raw, 'participant')
  const boxes = new Map<number, Box>()
  for (const [frame, box] of Object.entries(record(p.boxes ?? {}, 'participant.boxes'))) boxes.set(Number(frame), quad(box, 'box'))
  return { player: text(p.player, 'participant.player'), letter: text(p.letter, 'participant.letter'), boxes, frames: [...boxes.keys()].sort((a, b) => a - b) }
}

function spot(raw: unknown): Spot {
  const s = record(raw, 'spot')
  const proposal: Record<string, string | null> = {}
  for (const [letter, to] of Object.entries(record(s.proposal ?? {}, 'spot.proposal'))) proposal[letter] = to === null ? null : text(to, 'spot.proposal')
  return {
    id: text(s.id, 'spot.id'),
    kinds: list(s.kinds, 'spot.kinds').map((k) => text(k, 'spot.kinds')),
    frame: count(s.frame, 'spot.frame'),
    from: count(s.from, 'spot.from'),
    to: count(s.to, 'spot.to'),
    lens: count(s.lens, 'spot.lens'),
    crop: quad(s.crop, 'spot.crop'),
    before: list(s.before, 'spot.before').map(participant),
    after: list(s.after, 'spot.after').map(participant),
    proposal,
    number: s.number === null || s.number === undefined ? null : count(s.number, 'spot.number'),
  }
}

function answer(raw: unknown): Answer {
  const a = record(raw, 'answer')
  const choice = CHOICES.find((c) => c === a.choice) ?? shape('answer.choice')
  const numbers: Record<string, number> = {}
  for (const [letter, n] of Object.entries(record(a.numbers ?? {}, 'answer.numbers'))) numbers[letter] = count(n, 'answer.numbers')
  return {
    spot: text(a.spot, 'answer.spot'),
    choice,
    mapping: strings(a.mapping ?? {}, 'answer.mapping'),
    numbers,
    repeat: a.repeat === true,
    source: a.source === 'auto' ? 'auto' : 'hand',
  }
}

/** Validates the body of `GET /spots`. */
export function parseSpots(raw: unknown): ReviewData {
  const d = record(raw, 'spots')
  const fps = count(d.fps, 'fps')
  if (fps <= 0) shape('fps')
  return {
    scene: text(d.scene, 'scene'),
    fps,
    lensSize: d.lensSize === null || d.lensSize === undefined ? null : size(d.lensSize),
    spots: list(d.spots, 'spots').map(spot),
    answers: Object.fromEntries(Object.entries(record(d.answers ?? {}, 'answers')).map(([id, a]) => [id, answer(a)])),
    open: count(d.open, 'open'),
  }
}

/** Validates the body of `POST /answer`. */
export function parseAnswerResult(raw: unknown): AnswerResult {
  const r = record(raw, 'answer result')
  if (r.ok !== true) throw new ReviewApiError('refused', typeof r.error === 'string' ? r.error : 'answer refused')
  return { warnings: list(r.warnings ?? [], 'warnings').map((w) => text(w, 'warnings')), open: count(r.open, 'open') }
}

async function body(res: Response): Promise<unknown> {
  try {
    return await res.json()
  } catch (cause) {
    throw new ReviewApiError('shape', `unexpected server response (HTTP ${res.status})`, { cause })
  }
}

async function request(fetchFn: Fetcher, path: string, init?: RequestInit): Promise<Response> {
  try {
    return await fetchFn(path, init)
  } catch (cause) {
    throw new ReviewApiError('network', cause instanceof Error ? cause.message : String(cause), { cause })
  }
}

export async function fetchSpots(fetchFn: Fetcher): Promise<ReviewData> {
  const res = await request(fetchFn, '/spots')
  return parseSpots(await body(res))
}

export async function postAnswer(fetchFn: Fetcher, answerBody: AnswerBody): Promise<AnswerResult> {
  const res = await request(fetchFn, '/answer', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(answerBody),
  })
  return parseAnswerResult(await body(res))
}
