import { describe, expect, it } from 'vitest'
import { changeKind, FidelityReportError, parseFidelityReport, reportFile, worstFirst } from './report'
import type { MeasuredPlayer } from './report'

function measured(id: string, positionM: number, iou: number, shirt: number) {
  return { id, status: 'measured', reason: null, uncertain: false, numberUnread: true, positionM, acrossM: 0.1, alongM: -0.2,
    centroidPx: [1, 2], iou, deltaE: { shirt, shorts: null, socks: 10, skin: null, hair: null }, crop: `crops/0012/${id}.png` }
}

function raw() {
  return {
    version: 1, scene: 'veo-szene-nah-ki', inputs: {}, settings: {},
    cameraCheck: { lineMedianPx: 1.24 },
    noiseFloor: { 'positionM': 0.09, 'iou': 0.86, 'deltaE.all': 2.5 },
    tolerances: { item: { positionM: 0.2 }, mean: { 'positionM': 0.06, 'iou': 0.05, 'deltaE.all': 1.0 } },
    summary: {
      'positionM': { mean: 0.49, median: 0.4, n: 17 }, 'iou': { mean: 0.46, median: 0.5, n: 17 }, 'deltaE.all': { mean: 18.7, median: 18, n: 60 },
      'pitch': { deltaE: 4.4, contrastRatio: 1.19, stripeCorrelation: 0.98 }, 'shadows': null, 'score': 28.7,
      'counts': { measured: 17, notMeasurable: 4, uncertain: 0, numberUnread: 12 }, 'origins': { 'measured': 0.4, 'image-ai': 0.3, 'default': 0.3 },
    },
    moments: [{ frame: 12, videoFrame: 14, twinFrame: 15, time: 0.48, region: 'crops/0012/region.jpg',
      players: [measured('a', 0.2, 0.7, 5), measured('b', 1.0, 0.2, 30), { id: 'c', status: 'notMeasurable', reason: 'occluded' }],
      ball: { status: 'measured', reason: null, errorPx: 5.5, errorM: 0.08 }, pitch: { deltaE: 4.4, contrastRatio: 1.2, stripeCorrelation: 0.97 }, shadows: null }],
    notMeasurable: [{ frame: 12, id: 'c', reason: 'occluded' }],
    comparison: { against: 'baseline', file: 'baseline.json', change: { positionM: 0.1 }, worse: [{ measure: 'positionM', change: 0.1, tolerance: 0.06 }],
      largestDrop: { frame: 12, id: 'b', measure: 'positionM', change: 0.8 } },
    circularity: 'Positions … consistency …',
    run: { started: '2026-12-01T15:00:00Z', seconds: 110, renderer: 'llvmpipe' },
  }
}

describe('parseFidelityReport', () => {
  it('reads a report as the tool writes it', () => {
    const r = parseFidelityReport(raw())
    expect(r.summary.measures.positionM).toEqual({ mean: 0.49, median: 0.4, n: 17 })
    expect(r.summary.measures['deltaE.all']!.mean).toBe(18.7)
    expect(r.summary.score).toBe(28.7)
    expect(r.moments[0]!.players).toHaveLength(3)
    expect(r.comparison!.largestDrop!.id).toBe('b')
    expect(r.summary.origins!['image-ai']).toBe(0.3)
  })

  it('never trusts the file', () => {
    expect(() => parseFidelityReport(null)).toThrow(FidelityReportError)
    expect(() => parseFidelityReport({ ...raw(), version: 2 })).toThrow(FidelityReportError)
    const badCrop = raw()
    badCrop.moments[0]!.players[0] = { ...measured('a', 0.2, 0.7, 5), crop: '../../secret.png' }
    expect(() => parseFidelityReport(badCrop)).toThrow(/leaves the report folder/)
    const badReason = raw()
    badReason.moments[0]!.players[2] = { id: 'c', status: 'notMeasurable', reason: 'whatever' }
    expect(() => parseFidelityReport(badReason)).toThrow(FidelityReportError)
    const badNumber = raw()
    ;(badNumber.summary as Record<string, unknown>).positionM = { mean: 'x', median: 1, n: 1 }
    expect(() => parseFidelityReport(badNumber)).toThrow(FidelityReportError)
  })

  it('has no comparison on the first run', () => {
    const first = raw() as Record<string, unknown>
    delete first.comparison
    expect(parseFidelityReport(first).comparison).toBeNull()
  })
})

describe('worstFirst and changeKind', () => {
  it('orders measured players worst first, the not measurable ones last', () => {
    const r = parseFidelityReport(raw())
    const order = worstFirst(r.moments[0]!.players, r.noiseFloor).map((p) => p.id)
    expect(order).toEqual(['b', 'a', 'c'])
    expect((worstFirst(r.moments[0]!.players, r.noiseFloor)[0] as MeasuredPlayer).iou).toBe(0.2)
  })

  it('reads changes against the tolerance in the right direction', () => {
    expect(changeKind('positionM', 0.1, 0.06)).toBe('worse')
    expect(changeKind('positionM', -0.1, 0.06)).toBe('better')
    expect(changeKind('positionM', 0.02, 0.06)).toBe('same')
    expect(changeKind('iou', -0.1, 0.05)).toBe('worse')
    expect(changeKind('iou', 0.1, 0.05)).toBe('better')
    expect(changeKind('deltaE.shirt', 3, 1)).toBe('worse')
    expect(changeKind('positionM', null, 0.06)).toBe('none')
  })

  it('maps runs to files', () => {
    expect(reportFile('latest')).toBe('report.json')
    expect(reportFile('baseline')).toBe('baseline.json')
    expect(reportFile('2026-12-01T10-00-00Z')).toBe('history/2026-12-01T10-00-00Z.json')
    expect(() => reportFile('../x')).toThrow(FidelityReportError)
  })
})
