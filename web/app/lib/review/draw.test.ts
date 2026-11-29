import { describe, expect, it } from 'vitest'
import type { Box, Participant, Spot } from './api'
import { drawFrame, type Surface } from './draw'

function who(letter: string, boxes: Record<number, Box>): Participant {
  const map = new Map(Object.entries(boxes).map(([f, b]) => [Number(f), b]))
  return { player: letter, letter, boxes: map, frames: [...map.keys()].sort((a, b) => a - b) }
}

/** A context that records what is drawn. */
function recorder() {
  const calls: { op: string, args: unknown[], dash?: number[], alpha?: number }[] = []
  let dash: number[] = []
  const ctx = {
    canvas: { width: 200, height: 100 },
    lineWidth: 1, globalAlpha: 1, strokeStyle: '', fillStyle: '', font: '', imageSmoothingQuality: 'low',
    drawImage: (...args: unknown[]) => calls.push({ op: 'drawImage', args }),
    beginPath: () => {}, moveTo: () => {}, lineTo: () => {}, stroke: () => {},
    setLineDash: (d: number[]) => { dash = d },
    strokeRect: (...args: unknown[]) => calls.push({ op: 'strokeRect', args, dash, alpha: ctx.globalAlpha }),
    fillText: (...args: unknown[]) => calls.push({ op: 'fillText', args }),
  }
  return { calls, ctx: ctx as unknown as Surface }
}

const spot: Spot = {
  id: 's', kinds: [], frame: 50, from: 35, to: 65, lens: 1, crop: [0, 0, 100, 50],
  before: [who('A', { 40: [10, 10, 20, 30], 60: [10, 10, 20, 30] })],
  after: [who('B', { 40: [40, 10, 50, 30], 60: [40, 10, 50, 30] })],
  proposal: {}, number: null,
}
const params = { video: {} as CanvasImageSource, spot, view: [0, 0, 100, 50] as [number, number, number, number], lensHeight: 1024, fps: 25, estimatedLabel: (l: string) => `${l}~` }

describe('drawFrame', () => {
  it('draws the lens of the spot scaled to the surface', () => {
    const { calls, ctx } = recorder()
    drawFrame(ctx, { ...params, frame: 40 })
    expect(calls[0]?.args.slice(1)).toEqual([0, 1024, 100, 50, 0, 0, 200, 100])
  })
  it('shows only the boxes of the current side, dashed before the mark, labelled as estimated in a gap', () => {
    const { calls, ctx } = recorder()
    drawFrame(ctx, { ...params, frame: 45 })
    const rects = calls.filter((c) => c.op === 'strokeRect')
    expect(rects).toHaveLength(1)
    expect(rects[0]?.dash).toEqual([3, 7])
    expect(rects[0]?.alpha).toBe(0.55)
    expect(calls.find((c) => c.op === 'fillText')?.args[0]).toBe('A~')
  })
  it('draws the box of the after side solid', () => {
    const { calls, ctx } = recorder()
    drawFrame(ctx, { ...params, frame: 60 })
    const rects = calls.filter((c) => c.op === 'strokeRect')
    expect(rects.map((r) => r.args)).toEqual([[80, 20, 20, 40]])
    expect(rects[0]?.dash).toEqual([])
    expect(calls.find((c) => c.op === 'fillText')?.args[0]).toBe('B')
  })
})
