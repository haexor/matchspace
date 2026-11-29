// Pure geometry and decisions of the review page: crop and zoom, box interpolation, which spot comes next.
import type { Answer, Box, Participant, Rect, Size, Spot } from './api'

export const ZOOM_MIN = 0.4
export const ZOOM_MAX = 3
const ZOOM_STEP = 1.25
const DEFAULT_LENS: Size = [2048, 1024]
/** A gap longer than this is not bridged (seconds). */
const MAX_GAP_SECONDS = 2

const COLORS = ['#e6194b', '#3cb44b', '#4363d8', '#f58231', '#911eb4', '#42d4f4', '#f032e6', '#bfef45']

export const letterColor = (letter: string): string => COLORS[(letter.charCodeAt(0) - 65) % COLORS.length] ?? COLORS[0]!

export const zoomIn = (zoom: number): number => Math.min(ZOOM_MAX, zoom * ZOOM_STEP)
export const zoomOut = (zoom: number): number => Math.max(ZOOM_MIN, zoom / ZOOM_STEP)

/** The crop of a spot with zoom around its centre (1 = proposed crop, above closer, below further away), kept inside the lens image. */
export function cropView(crop: Rect, lensSize: Size | null, zoom: number): Rect {
  const [x, y, w, h] = crop
  const [lw, lh] = lensSize ?? DEFAULT_LENS
  const k = Math.min(1 / zoom, lw / w, lh / h)
  const vw = w * k
  const vh = h * k
  const clamp = (v: number, max: number) => Math.min(Math.max(v, 0), max)
  return [clamp(x + (w - vw) / 2, lw - vw), clamp(y + (h - vh) / 2, lh - vh), vw, vh]
}

/** Height of the drawing surface for a given width so that it keeps the aspect ratio of the view. */
export const surfaceHeight = (view: Rect, width: number): number => Math.round((width * view[3]) / view[2])

export const isNumberSpot = (s: Spot): boolean => s.kinds.some((k) => k === 'number' || k === 'number-unsure')

/** Every letter of the spot once, the box track of the later side winning (as the old page did). */
export function participantsOf(s: Spot): Participant[] {
  const byLetter = new Map<string, Participant>()
  for (const p of [...s.before, ...s.after]) byLetter.set(p.letter, p)
  return [...byLetter.values()]
}

export const phaseOf = (s: Spot, frame: number): 'before' | 'after' => (frame >= s.frame ? 'after' : 'before')

/** Index of the last element of the ascending list that is smaller than `frame`, or -1. */
function lastBelow(frames: number[], frame: number): number {
  let lo = 0
  let hi = frames.length
  while (lo < hi) {
    const mid = (lo + hi) >> 1
    if (frames[mid]! < frame) lo = mid + 1
    else hi = mid
  }
  return lo - 1
}

/** The box of a participant at a frame; inside a gap of at most 2 s it is interpolated between the neighbours (estimated). */
export function boxAt(p: Participant, frame: number, fps: number): { box: Box, estimated: boolean } | null {
  const own = p.boxes.get(frame)
  if (own) return { box: own, estimated: false }
  const below = lastBelow(p.frames, frame)
  const lo = p.frames[below]
  const hi = p.frames[below + 1] // the frame itself has no box, so the next one is the first above
  if (lo === undefined || hi === undefined || hi - lo > MAX_GAP_SECONDS * fps) return null
  const a = p.boxes.get(lo)!
  const b = p.boxes.get(hi)!
  const t = (frame - lo) / (hi - lo)
  const box = a.map((v, i) => v + (b[i]! - v) * t) as Box
  return { box, estimated: true }
}

/** Points of the path (middle of the bottom edge of each box) for frames in [from, to]. */
export function pathPoints(p: Participant, from: number, to: number): [number, number][] {
  const points: [number, number][] = []
  for (const g of p.frames) {
    if (g < from || g > to) continue
    const b = p.boxes.get(g)!
    points.push([(b[0] + b[2]) / 2, b[3]])
  }
  return points
}

/** Positions on the timeline in percent: the mark of the spot and the playhead. */
export function timelinePercent(s: Spot, frame: number): { mark: number, head: number } {
  const span = s.to - s.from || 1
  return { mark: ((s.frame - s.from) / span) * 100, head: Math.min(100, Math.max(0, ((frame - s.from) / span) * 100)) }
}

/** The first spot after `index` without an answer, or -1. */
export function nextOpenSpot(spots: Spot[], answers: Record<string, Answer>, index: number): number {
  return spots.findIndex((s, i) => i > index && !answers[s.id])
}

/** The spot to open first: the one asked for (1-based) if it exists, else the first open one, else the first. */
export function startIndex(spots: Spot[], answers: Record<string, Answer>, asked: number | null): number {
  if (asked !== null && asked >= 1 && asked <= spots.length) return asked - 1
  const first = spots.findIndex((s) => !answers[s.id])
  return first >= 0 ? first : 0
}

export const clampIndex = (spots: Spot[], i: number): number => Math.max(0, Math.min(spots.length - 1, i))

/** Counts for the progress line: answered by the analysis, answered by hand. */
export function answerCounts(answers: Record<string, Answer>): { auto: number, manual: number } {
  const given = Object.values(answers)
  const auto = given.filter((a) => a.source === 'auto').length
  return { auto, manual: given.length - auto }
}
