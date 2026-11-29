import { describe, expect, it } from 'vitest'
import type { Answer, Box, Participant, Spot } from './api'
import { answerCounts, boxAt, cropView, nextOpenSpot, pathPoints, startIndex, timelinePercent, zoomIn, zoomOut, ZOOM_MAX, ZOOM_MIN } from './geometry'

function who(letter: string, boxes: Record<number, Box>): Participant {
  const map = new Map(Object.entries(boxes).map(([f, b]) => [Number(f), b]))
  return { player: letter.toLowerCase(), letter, boxes: map, frames: [...map.keys()].sort((a, b) => a - b) }
}
function spot(id: string): Spot {
  return { id, kinds: ['occlusion'], frame: 50, from: 35, to: 65, lens: 0, crop: [0, 0, 100, 50], before: [], after: [], proposal: {}, number: null }
}
const answer = (id: string, source: 'hand' | 'auto' = 'hand'): Answer => ({ spot: id, choice: 'proposed', mapping: {}, numbers: {}, repeat: false, source })

describe('cropView', () => {
  it('is the proposed crop at zoom 1', () => {
    expect(cropView([100, 200, 300, 150], [2048, 1024], 1)).toEqual([100, 200, 300, 150])
  })
  it('zooms around the centre', () => {
    const [x, y, w, h] = cropView([100, 200, 300, 150], [2048, 1024], 2)
    expect([x, y, w, h]).toEqual([175, 237.5, 150, 75])
  })
  it('stays inside the lens image when zooming out or at the edge', () => {
    const [x, y, w, h] = cropView([0, 0, 1000, 800], [2048, 1024], 0.4)
    expect(x).toBeGreaterThanOrEqual(0)
    expect(y).toBeGreaterThanOrEqual(0)
    expect(x + w).toBeLessThanOrEqual(2048)
    expect(y + h).toBeLessThanOrEqual(1024)
    expect(w / h).toBeCloseTo(1000 / 800)
  })
  it('uses the default lens size when the scene gives none', () => {
    expect(cropView([0, 0, 4096, 2048], null, 1)).toEqual([0, 0, 2048, 1024])
  })
})

describe('zoom', () => {
  it('is limited', () => {
    let z = 1
    for (let i = 0; i < 20; i++) z = zoomIn(z)
    expect(z).toBe(ZOOM_MAX)
    for (let i = 0; i < 40; i++) z = zoomOut(z)
    expect(z).toBe(ZOOM_MIN)
  })
})

describe('boxAt', () => {
  const p = who('A', { 10: [0, 0, 10, 10], 30: [20, 20, 30, 30], 100: [0, 0, 1, 1] })
  it('returns the real box', () => {
    expect(boxAt(p, 10, 25)).toEqual({ box: [0, 0, 10, 10], estimated: false })
  })
  it('interpolates inside a gap of 2 s at most', () => {
    expect(boxAt(p, 20, 25)).toEqual({ box: [10, 10, 20, 20], estimated: true })
  })
  it('does not bridge a longer gap, nor before the first or after the last box', () => {
    expect(boxAt(p, 60, 25)).toBeNull() // 30..100 is 70 frames > 2 s at 25 fps
    expect(boxAt(p, 5, 25)).toBeNull()
    expect(boxAt(p, 101, 25)).toBeNull()
  })
  it('bridges exactly 2 s', () => {
    const q = who('B', { 0: [0, 0, 0, 0], 50: [10, 10, 10, 10] })
    expect(boxAt(q, 25, 25)?.estimated).toBe(true)
    expect(boxAt(who('C', { 0: [0, 0, 0, 0], 51: [1, 1, 1, 1] }), 25, 25)).toBeNull()
  })
})

describe('pathPoints', () => {
  it('takes the bottom middle of the boxes inside the range', () => {
    const p = who('A', { 1: [0, 0, 10, 20], 2: [10, 0, 20, 40], 3: [20, 0, 30, 60] })
    expect(pathPoints(p, 2, Infinity)).toEqual([[15, 40], [25, 60]])
  })
})

describe('spots', () => {
  const spots = [spot('s1'), spot('s2'), spot('s3')]
  it('finds the next open spot after the current one', () => {
    expect(nextOpenSpot(spots, { s2: answer('s2') }, 0)).toBe(2)
    expect(nextOpenSpot(spots, { s3: answer('s3') }, 1)).toBe(-1)
  })
  it('starts at the asked spot, else the first open one, else the first', () => {
    expect(startIndex(spots, {}, 2)).toBe(1)
    expect(startIndex(spots, { s1: answer('s1') }, null)).toBe(1)
    expect(startIndex(spots, { s1: answer('s1') }, 9)).toBe(1)
    expect(startIndex(spots, { s1: answer('s1'), s2: answer('s2'), s3: answer('s3') }, null)).toBe(0)
  })
  it('counts automatic and manual answers', () => {
    expect(answerCounts({ s1: answer('s1', 'auto'), s2: answer('s2'), s3: answer('s3') })).toEqual({ auto: 1, manual: 2 })
  })
  it('places the mark and keeps the head on the timeline', () => {
    expect(timelinePercent(spot('s1'), 50)).toEqual({ mark: 50, head: 50 })
    expect(timelinePercent(spot('s1'), 0).head).toBe(0)
    expect(timelinePercent(spot('s1'), 999).head).toBe(100)
  })
})
