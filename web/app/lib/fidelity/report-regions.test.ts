import { describe, expect, it } from 'vitest'
import { FidelityReportError, parseFidelityReport } from './report'

function report(moment: Record<string, unknown>) {
  return {
    version: 1, scene: 's', inputs: {}, settings: {}, cameraCheck: { lineMedianPx: 1 }, noiseFloor: {}, tolerances: { item: {}, mean: {} },
    summary: { score: 30, counts: { measured: 0, notMeasurable: 0, uncertain: 0, numberUnread: 0 } },
    moments: [{ frame: 12, time: 0.48, players: [], ball: { status: 'notMeasurable', reason: 'noPose' }, pitch: null, ...moment }],
    notMeasurable: [], circularity: '', run: { started: '2026-12-01T15:00:00Z', seconds: 1, renderer: 'llvmpipe' },
  }
}

describe('regions of a moment (one per lens)', () => {
  it('lists every region image', () => {
    const r = parseFidelityReport(report({ region: 'crops/0012/region.jpg', regions: ['crops/0012/region.jpg', 'crops/0012/region-right.jpg'] }))
    expect(r.moments[0]!.regions).toEqual(['crops/0012/region.jpg', 'crops/0012/region-right.jpg'])
  })

  it('falls back to the single region of older reports', () => {
    expect(parseFidelityReport(report({ region: 'crops/0012/region.jpg' })).moments[0]!.regions).toEqual(['crops/0012/region.jpg'])
  })

  it('rejects a region outside the report folder', () => {
    expect(() => parseFidelityReport(report({ region: 'crops/0012/region.jpg', regions: ['../x.jpg'] }))).toThrow(FidelityReportError)
  })
})
