// The choices of the match viewer's controls and the guards that turn a value from a control into one of them.
import type { CameraMode, LookMode } from '~/lib/query'
import type { Track } from './track'

export const CAMERA_MODES: readonly CameraMode[] = ['free', 'follow', 'fp', 'broadcast']
export const LOOK_MODES: readonly LookMode[] = ['body', 'sticks', 'simple']
/** Playback speeds, as multiples of real time. */
export const SPEEDS: readonly number[] = [0.25, 0.5, 1, 2, 4, 8]

export const isCameraMode = (value: string): value is CameraMode => CAMERA_MODES.some((mode) => mode === value)
/** The camera modes a scene offers: `broadcast` only with a camera path (meta.cameraPath). */
export const offeredCameraModes = (hasCameraPath: boolean): CameraMode[] => CAMERA_MODES.filter((mode) => mode !== 'broadcast' || hasCameraPath)
export const isLookMode = (value: string): value is LookMode => LOOK_MODES.some((look) => look === value)

/** The speed a control value names; null for anything that is not one of SPEEDS. */
export function parseSpeed(value: string): number | null {
  return SPEEDS.find((speed) => String(speed) === value) ?? null
}

/** What the page mirrors from the scene (everything that changes only on a user action). */
export interface MatchState {
  playing: boolean
  mode: CameraMode
  /** Entity index of the selected player, -1 for none. */
  selected: number
  look: LookMode
  speed: number
}

/** One entry of the player select: the entity index as the value, team and shirt number (or track name) as the label. */
export interface PlayerChoice {
  value: string
  label: string
}

/** The players of a scene as select entries. Without a read shirt number the label shows ? and the name of the track. */
export function playerChoices(track: Pick<Track, 'entities' | 'meta'>): PlayerChoice[] {
  return track.entities.flatMap((entity, index): PlayerChoice[] => {
    if (entity.kind !== 'player') return []
    const name = entity.number == null ? (entity.label ? `? (${entity.label})` : '?') : entity.label ?? entity.number
    return [{ value: String(index), label: `${track.meta.teams[entity.team].name} ${name}` }]
  })
}
