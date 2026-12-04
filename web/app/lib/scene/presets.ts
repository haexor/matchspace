// Which body preset of the template figure (tools/template_presets.json, built ones in web/models/player/presets.json) a figure wears:
// the player's own `entities[].figure` (the girth class, tools/body_girth.py), else `teams.<team>.figure` of the scene (set with
// tools/kit_sheet.py --figure), the referee an adult unless the scene says otherwise, every other team the default preset (the own youth
// team).
import type { BodyModel } from './body-model'

export interface PresetListing {
  default: string
  /** Figures built from the current inputs (tools/template_build.py leaves stale ones out); fingerprint: sha256 of those inputs. */
  built?: Record<string, { file: string, bytes?: number, fingerprint?: string, bodyModel?: BodyModel }>
}

export type SceneTeams = Record<string, { figure?: string } | undefined>

/** The referee's preset when the scene names none. */
export const REFEREE_PRESET = 'adult-male'

/** Preset of a figure: its own `figure` when that is built, else its team's; only built presets are chosen, otherwise the default. */
export function presetFor(team: string | undefined, teams: SceneTeams, presets: PresetListing, figure?: string | null): string {
  const built = presets.built ?? {}
  if (figure && Object.hasOwn(built, figure)) return figure
  const wanted = (team && teams[team]?.figure) || (team === 'referee' ? REFEREE_PRESET : null)
  return wanted && Object.hasOwn(built, wanted) ? wanted : presets.default
}

/** The presets a scene needs: the default, one per team and the built figures its players name (`entities[].figure`). */
export function scenePresets(teams: SceneTeams, presets: PresetListing, figures: readonly (string | null | undefined)[] = []): string[] {
  const built = presets.built ?? {}
  const own = figures.filter((f): f is string => Boolean(f) && Object.hasOwn(built, f!))
  return [...new Set([presets.default, ...Object.keys(teams).map((team) => presetFor(team, teams, presets)), ...own])]
}
