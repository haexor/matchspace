// Which body preset of the template figure (tools/template_presets.json, built ones in web/models/player/presets.json) a team wears:
// `teams.<team>.figure` of the scene (set with tools/kit_sheet.py --figure), the referee an adult unless the scene says otherwise, every
// other team the default preset (the own youth team).

export interface PresetListing {
  default: string
  /** Figures built from the current inputs (tools/template_build.py leaves stale ones out); fingerprint: sha256 of those inputs. */
  built?: Record<string, { file: string, bytes?: number, fingerprint?: string }>
}

export type SceneTeams = Record<string, { figure?: string } | undefined>

/** The referee's preset when the scene names none. */
export const REFEREE_PRESET = 'adult-male'

/** Preset of a team; only built presets are chosen, otherwise the default. */
export function presetFor(team: string | undefined, teams: SceneTeams, presets: PresetListing): string {
  const built = presets.built ?? {}
  const wanted = (team && teams[team]?.figure) || (team === 'referee' ? REFEREE_PRESET : null)
  return wanted && Object.hasOwn(built, wanted) ? wanted : presets.default
}

/** The presets a scene needs: the default and one per team. */
export function scenePresets(teams: SceneTeams, presets: PresetListing): string[] {
  return [...new Set([presets.default, ...Object.keys(teams).map((team) => presetFor(team, teams, presets))])]
}
