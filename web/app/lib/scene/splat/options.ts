// The choices of the page for photorealistic scenes: its address and its cameras.
import type { CameraMode, RawQuery } from '../../query'
import { parseMatchQuery } from '../../query'

/** Through a player's eyes their own figure is not drawn. */
export const PHOTOREAL_MODES = ['broadcast', 'free', 'follow', 'fp'] as const satisfies readonly CameraMode[]
export type PhotorealMode = (typeof PHOTOREAL_MODES)[number]
export const isPhotorealMode = (value: string): value is PhotorealMode => PHOTOREAL_MODES.some((mode) => mode === value)

export interface PhotorealQuery {
  match: string
  mode: PhotorealMode
  /** Start time in seconds. */
  t: number
  player: string | null
  orbit: number
  /** ui=0: no controls (for pictures and videos). The note about missing players stays: an unfinished scene must not look finished. */
  ui: boolean
  /** surroundings=0: only the pitch. */
  surroundings: boolean
  /** labels=1: the names above the figures. */
  labels: boolean
  /** trail=0: no trail behind the ball. */
  trail: boolean
}

/** The addresses mean what they mean in the match viewer; without a mode the scene opens as the recording shows it. */
export function parsePhotorealQuery(q: RawQuery): PhotorealQuery {
  const { match, mode, t, player, orbit, ui, trail } = parseMatchQuery(q)
  const first = (value: RawQuery[string]) => (Array.isArray(value) ? value[0] : value)
  return {
    match, mode: q.mode !== undefined && isPhotorealMode(mode) ? mode : 'broadcast', t: t ?? 0, player, orbit, ui, trail,
    surroundings: first(q.surroundings) !== '0', labels: first(q.labels) === '1',
  }
}
