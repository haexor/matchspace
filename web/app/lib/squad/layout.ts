// Where the figures of the squad page stand: the teams one after the other (own team first, then the opponent, then everyone
// else), each sorted by shirt number, figures without a number last by id, in rows of at most `perRow` figures.
import { playerLabel } from '~/lib/player/roster'
import type { PlayerEntity } from '~/lib/scene/meta'
import type { Track } from '~/lib/scene/track'

export type GirthClass = 'slim' | 'average' | 'broad'

export interface SquadFigure {
  id: string
  /** Index into `track.entities`. */
  entity: number
  team: string
  /** Shirt number, otherwise the id. */
  label: string
  /** Position on the floor in metres; rows run along x, the first row is nearest to the camera (largest z). */
  x: number
  z: number
}

export interface SquadRow {
  team: string
  z: number
  figures: SquadFigure[]
}

/** Gap between two figures in a row (a T-pose spans about the body height) and between two rows, in metres. */
export const SPACING = { x: 1.9, z: 2.6 }
/** Figures per row: more would make each figure too small on a screen. */
export const PER_ROW = 6

const TEAM_ORDER = ['own', 'opponent']
const byId = new Intl.Collator('en', { numeric: true }).compare

function teamRank(team: string): number {
  const rank = TEAM_ORDER.indexOf(team)
  return rank < 0 ? TEAM_ORDER.length : rank
}

/** Rows of figures: every player entity that has poses (only those can be shown as a body). */
export function squadLayout(track: Pick<Track, 'entities' | 'playerSlots' | 'poses'>, spacing = SPACING, perRow = PER_ROW): SquadRow[] {
  if (!track.poses) return []
  const teams = new Map<string, Array<{ entity: number, e: PlayerEntity }>>()
  for (const [entity, e] of track.entities.entries()) {
    if (e.kind !== 'player' || !track.playerSlots.has(entity)) continue
    const list = teams.get(e.team) ?? []
    list.push({ entity, e })
    teams.set(e.team, list)
  }
  const order = [...teams.keys()].sort((a, b) => teamRank(a) - teamRank(b) || byId(a, b))
  const rows: SquadRow[] = []
  for (const team of order) {
    const members = teams.get(team)!.sort((a, b) => {
      const na = a.e.number ?? Infinity, nb = b.e.number ?? Infinity
      return na - nb || byId(a.e.id, b.e.id)
    })
    for (let start = 0; start < members.length; start += perRow) {
      const line = members.slice(start, start + perRow)
      const z = rows.length === 0 ? 0 : -rows.length * spacing.z
      rows.push({
        team,
        z,
        figures: line.map(({ entity, e }, i) => ({
          id: e.id,
          entity,
          team,
          label: e.number != null ? String(e.number) : e.id,
          x: (i - (line.length - 1) / 2) * spacing.x,
          z,
        })),
      })
    }
  }
  return rows
}

/** Half width and depth of the floor the rows take, in metres (for framing the camera). */
export function squadExtent(rows: readonly SquadRow[], spacing = SPACING): { halfWidth: number, depth: number } {
  const widest = Math.max(0, ...rows.map((r) => r.figures.length))
  return { halfWidth: Math.max(0, (widest - 1) / 2) * spacing.x + spacing.x / 2, depth: Math.max(0, rows.length - 1) * spacing.z }
}

/** One team of the figure list, the keyboard and screen-reader way to the figures the canvas shows. */
export interface SquadTeam {
  team: string
  /** Team name of the scene, otherwise its key. */
  name: string
  /** In the order of the rows; `label` as the tag above the figure, `name` as the player page lists it (roster.ts playerLabel); `girth`
   *  the girth class measured from the video (tools/body_girth.py), left out when it was not measured. */
  figures: Array<{ id: string, label: string, name: string, girth?: GirthClass }>
}

/** The rows grouped by team for the figure list. */
export function squadTeams(rows: readonly SquadRow[], track: Pick<Track, 'entities' | 'meta'>): SquadTeam[] {
  const teams: SquadTeam[] = []
  for (const row of rows) {
    let entry = teams.at(-1)
    if (entry?.team !== row.team) {
      entry = { team: row.team, name: track.meta.teams[row.team]?.name ?? row.team, figures: [] }
      teams.push(entry)
    }
    for (const f of row.figures) {
      const e = track.entities[f.entity] as PlayerEntity
      const girth = e.build?.girth != null ? e.build.girthClass : undefined      // a class without a measured girth is the default
      entry.figures.push({ id: f.id, label: f.label, name: playerLabel(e, entry.name), ...(girth ? { girth } : {}) })
    }
  }
  return teams
}
