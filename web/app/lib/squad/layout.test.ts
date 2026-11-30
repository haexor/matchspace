import { describe, expect, it } from 'vitest'
import { SPACING, squadExtent, squadLayout, squadTeams } from './layout'
import type { Entity } from '~/lib/scene/meta'

function track(entities: Entity[], withPoses = true) {
  const playerSlots = new Map<number, number>()
  entities.forEach((e, i) => { if (e.kind === 'player') playerSlots.set(i, playerSlots.size) })
  return { entities, playerSlots, poses: withPoses ? ({} as never) : null }
}

const player = (id: string, team: string, number?: number | null): Entity => ({ kind: 'player', id, team, number })

describe('squadLayout', () => {
  it('puts the own team first, then the opponent, then the rest', () => {
    const rows = squadLayout(track([player('referee-1', 'referee'), player('opponent-7', 'opponent', 7), player('own-5', 'own', 5)]))
    expect(rows.map((r) => r.team)).toEqual(['own', 'opponent', 'referee'])
    expect(rows.map((r) => r.z)).toEqual([0, -SPACING.z, -2 * SPACING.z])
  })

  it('sorts by number, figures without a number last by id in natural order', () => {
    const rows = squadLayout(track([player('own-1010', 'own'), player('own-15', 'own', 15), player('own-1003', 'own', null), player('own-5', 'own', 5)]))
    expect(rows[0]!.figures.map((f) => f.id)).toEqual(['own-5', 'own-15', 'own-1003', 'own-1010'])
  })

  it('labels with the number, otherwise the id', () => {
    const rows = squadLayout(track([player('own-6', 'own', 6), player('own-1003', 'own')]))
    expect(rows[0]!.figures.map((f) => f.label)).toEqual(['6', 'own-1003'])
  })

  it('centres each row on x = 0', () => {
    const rows = squadLayout(track([player('a', 'own', 1), player('b', 'own', 2), player('c', 'own', 3)]))
    expect(rows[0]!.figures.map((f) => f.x)).toEqual([-SPACING.x, 0, SPACING.x])
  })

  it('skips the ball and players without poses; a scene without poses has no rows', () => {
    const entities: Entity[] = [player('own-6', 'own', 6), { kind: 'ball', id: 'ball' }]
    expect(squadLayout(track(entities))[0]!.figures).toHaveLength(1)
    expect(squadLayout(track(entities, false))).toEqual([])
    const noSlot = { entities, playerSlots: new Map<number, number>(), poses: {} as never }
    expect(squadLayout(noSlot)).toEqual([])
  })

  it('keeps the entity index for picking the pose and look', () => {
    const rows = squadLayout(track([{ kind: 'ball', id: 'ball' }, player('own-6', 'own', 6)]))
    expect(rows[0]!.figures[0]!.entity).toBe(1)
  })

  it('wraps a team into rows of at most perRow figures, the next team starts a new row', () => {
    const own = Array.from({ length: 7 }, (_, i) => player(`own-${i + 1}`, 'own', i + 1))
    const rows = squadLayout(track([...own, player('opponent-1', 'opponent', 1)]), SPACING, 6)
    expect(rows.map((r) => [r.team, r.figures.length])).toEqual([['own', 6], ['own', 1], ['opponent', 1]])
    expect(rows[1]!.figures[0]!.x).toBe(0)
  })
})

describe('squadExtent', () => {
  it('spans the widest row and all rows', () => {
    const rows = squadLayout(track([player('a', 'own', 1), player('b', 'own', 2), player('c', 'opponent', 3)]))
    expect(squadExtent(rows)).toEqual({ halfWidth: SPACING.x, depth: SPACING.z })
    expect(squadExtent([])).toEqual({ halfWidth: SPACING.x / 2, depth: 0 })
  })
})

describe('squadTeams', () => {
  it('groups the rows by team in their order, named as the player page names them', () => {
    const entities = [...Array.from({ length: 7 }, (_, i) => player(`own-${i + 1}`, 'own', i + 1)), player('referee-1001', 'referee')]
    const rows = squadLayout(track(entities), SPACING, 6)
    const teams = squadTeams(rows, { entities, meta: { teams: { own: { name: 'Wir', color: '#c00' } } } as never })
    expect(teams.map((t) => [t.team, t.name, t.figures.length])).toEqual([['own', 'Wir', 7], ['referee', 'referee', 1]])
    expect(teams[0]!.figures[6]).toEqual({ id: 'own-7', label: '7', name: 'own-7 · 7 (Wir)' })
    expect(teams[1]!.figures[0]).toEqual({ id: 'referee-1001', label: 'referee-1001', name: 'referee-1001 (referee)' })
  })
})
