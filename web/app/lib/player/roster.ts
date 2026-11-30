// The figures the single-player page can show and the starting values it derives from the scene.
import type { PlayerEntity } from '~/lib/scene/meta'
import type { Track } from '~/lib/scene/track'

export interface PlayerOption {
  id: string
  /** Index into `track.entities`. */
  entity: number
  /** Row of the player in the pose chunks. */
  slot: number
  /** `own-6 · 6 (Team name)`; the team falls back to its key. */
  label: string
}

/** Only players that have poses are figures: any other id would select nothing. */
export function playerOptions(track: Pick<Track, 'entities' | 'playerSlots' | 'meta' | 'poses'>): PlayerOption[] {
  if (!track.poses) return []
  const options: PlayerOption[] = []
  for (const [entity, e] of track.entities.entries()) {
    const slot = track.playerSlots.get(entity)
    if (e.kind !== 'player' || slot === undefined) continue
    options.push({ id: e.id, entity, slot, label: playerLabel(e, track.meta.teams[e.team]?.name ?? e.team) })
  }
  return options
}

/** `own-6 · 6 (Team name)`: how a player is named in lists. */
export function playerLabel(e: PlayerEntity, team: string): string {
  return `${e.id}${e.number ? ` · ${e.number}` : ''} (${team})`
}

/** The requested player when it is among the options, otherwise the first one; null without options. */
export function pickPlayer(options: readonly PlayerOption[], id: string | null): PlayerOption | null {
  return options.find((o) => o.id === id) ?? options[0] ?? null
}

/** The requested frame, or the middle of the scene; always a whole frame inside the scene. */
export function startFrame(frame: number | null, frames: number): number {
  const wanted = frame ?? Math.floor(frames / 2)
  return Math.min(Math.max(0, frames - 1), Math.max(0, Math.round(wanted)))
}
