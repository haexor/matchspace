import { describe, expect, it } from 'vitest'
import { squadLayout, squadTeams } from './layout'
import type { Entity } from '~/lib/scene/meta'

// 019 T041: the squad list names the girth class measured from the video (tools/body_girth.py), and nothing for an unmeasured figure.
const entities: Entity[] = [
  { kind: 'player', id: 'own-5', team: 'own', number: 5, build: { girth: 0.91, girthClass: 'slim' } },
  { kind: 'player', id: 'own-6', team: 'own', number: 6, build: { girth: null, girthClass: 'average' } },
  { kind: 'player', id: 'own-7', team: 'own', number: 7 },
]
const playerSlots = new Map(entities.map((_, i) => [i, i]))

describe('squadTeams girth', () => {
  it('lists a measured girth class and leaves the default out', () => {
    const rows = squadLayout({ entities, playerSlots, poses: {} as never })
    const [team] = squadTeams(rows, { entities, meta: { teams: {} } as never })
    expect(team!.figures.map((f) => f.girth)).toEqual(['slim', undefined, undefined])
    expect('girth' in team!.figures[1]!).toBe(false)
  })
})
