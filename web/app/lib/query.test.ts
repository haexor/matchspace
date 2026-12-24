import { describe, expect, it } from 'vitest'
import { carriedSettings, compareFrames, parseCompareQuery, parseMatchQuery, parsePlayQuery, parsePlayerQuery, parseReviewQuery, parseSquadQuery } from './query'

describe('parseMatchQuery', () => {
  it('has the defaults of the previous viewer for an empty query', () => {
    expect(parseMatchQuery({})).toEqual({
      match: 'game1', far: false, player: null, kit: true, figure: 'template', fx: true, face: 'ai', quality: 'standard',
      t: null, mode: 'free', look: 'body', zoom: 1, orbit: 0, tilt: 1,
      topView: false, ui: true, labels: true, trail: true, reference: true, bake: false, check: false, fidelity: false, meter: false, sky: true, film: null, filmParts: {}, cloth: null, layer: 'both',
    })
  })

  it('reads every parameter', () => {
    const q = parseMatchQuery({
      match: 'veo-1', t: '12.5', mode: 'fp', player: 'own-6', look: 'sticks', zoom: '0.5', orbit: '90', tilt: '2',
      view: 'top', ui: '0', labels: '0', trail: '0', ref: '0', bake: '1', check: '1', fidelity: '1', meter: '1', kit: '0', layer: 'skin', far: '1', figure: 'legacy', fx: '0',
    })
    expect(q).toEqual({
      match: 'veo-1', far: true, player: 'own-6', kit: false, figure: 'legacy', fx: false, face: 'ai', quality: 'low',
      t: 12.5, mode: 'fp', look: 'sticks', zoom: 0.5, orbit: 90, tilt: 2,
      topView: true, ui: false, labels: false, trail: false, reference: false, bake: true, check: true, fidelity: true, meter: true, sky: true, film: null, filmParts: {}, cloth: null, layer: 'skin',
    })
  })

  it('takes 0 as a value, not as missing', () => {
    const q = parseMatchQuery({ t: '0', zoom: '0', orbit: '0', tilt: '0' })
    expect([q.t, q.zoom, q.orbit, q.tilt]).toEqual([0, 0, 0, 0])
  })

  it.each(['', ' ', 'abc', 'NaN', 'Infinity'])('falls back for the number "%s"', (raw) => {
    const q = parseMatchQuery({ zoom: raw, tilt: raw, t: raw })
    expect([q.zoom, q.tilt]).toEqual([1, 1])
    expect(q.t).toBe(0) // given but no number: from the start
  })

  it('falls back for values outside the allowed ones', () => {
    const q = parseMatchQuery({ mode: 'orbit', look: 'wire', layer: 'x', view: 'side', ui: '1', far: 'yes', match: '', figure: 'old', fx: 'no', check: 'yes' })
    expect([q.mode, q.look, q.layer, q.topView, q.ui, q.far, q.match, q.figure, q.fx, q.check]).toEqual(['free', 'body', 'both', false, true, false, 'game1', 'template', true, false])
  })

  it('takes the first of a repeated parameter and treats a bare parameter as given without a value', () => {
    const q = parseMatchQuery({ match: ['a', 'b'], bake: null, t: null })
    expect([q.match, q.bake, q.t]).toEqual(['a', true, 0])
  })
})

describe('parsePlayerQuery', () => {
  it('has the defaults of the previous page', () => {
    expect(parsePlayerQuery({})).toEqual({ match: 'game1', far: false, player: null, kit: true, figure: 'template', fx: true, face: 'ai', quality: 'standard', cloth: null, frame: null, tpose: false, turn: true, layer: 'both', cam: null })
  })

  it('reads frame, tpose, layer and kit', () => {
    const q = parsePlayerQuery({ player: 'own-6', frame: '22', tpose: '1', layer: 'cloth', kit: '0' })
    expect([q.player, q.frame, q.tpose, q.layer, q.kit]).toEqual(['own-6', 22, true, 'cloth', false])
    expect(parsePlayerQuery({ frame: '0' }).frame).toBe(0)
    expect(parsePlayerQuery({ frame: 'x' }).frame).toBeNull()
    expect(parsePlayerQuery({ tpose: 'true' }).tpose).toBe(false)
    expect(parsePlayerQuery({ turn: '0' }).turn).toBe(false)
  })

  it('reads the close-up camera with three or four numbers', () => {
    expect(parsePlayerQuery({ cam: '1.2,0.8,180' }).cam).toEqual({ height: 1.2, distance: 0.8, turn: 180, aside: 0 })
    expect(parsePlayerQuery({ cam: '1.2,0.8,180,-0.3' }).cam).toEqual({ height: 1.2, distance: 0.8, turn: 180, aside: -0.3 })
    expect(parsePlayerQuery({ cam: '0,0,0' }).cam).toEqual({ height: 0, distance: 0, turn: 0, aside: 0 })
  })

  it.each(['', '1,2', '1,2,3,4,5', '1,x,3', '1,2,Infinity'])('rejects the close-up camera "%s"', (cam) => {
    expect(parsePlayerQuery({ cam }).cam).toBeNull()
  })
})

describe('parsePlayQuery', () => {
  it('reads match, player and kit', () => {
    expect(parsePlayQuery({ match: 'm', player: 'p', kit: '0' })).toEqual({ match: 'm', far: false, player: 'p', kit: false, figure: 'template', fx: true, face: 'ai', quality: 'standard', cloth: null })
    expect(parsePlayQuery({}).match).toBe('game1')
  })
})

describe('parseSquadQuery', () => {
  it('turns the figures and shows their front by default', () => {
    expect(parseSquadQuery({ match: 'm' })).toEqual({ match: 'm', far: false, player: null, kit: true, figure: 'template', fx: true, face: 'ai', quality: 'standard', cloth: null, origins: false, turn: true, side: 'front' })
  })

  it('reads turn, side and figure', () => {
    const q = parseSquadQuery({ turn: '0', side: 'back', figure: 'legacy' })
    expect([q.turn, q.side, q.figure]).toEqual([false, 'back', 'legacy'])
  })

  it('falls back for values outside the allowed ones', () => {
    const q = parseSquadQuery({ turn: 'no', side: 'left', figure: 'x' })
    expect([q.turn, q.side, q.figure]).toEqual([true, 'front', 'template'])
  })
})

describe('carriedSettings', () => {
  it('keeps the settings that hold on every scene page and drops the rest', () => {
    const settings = { far: '1', quality: 'high', fx: '0', face: 'video', figure: 'legacy', kit: '0' }
    expect(carriedSettings({ ...settings, match: 'm', player: 'own-6', turn: '0', cam: '1,2,3' })).toEqual(settings)
    expect(carriedSettings({ match: 'm' })).toEqual({})
  })
})

describe('parseReviewQuery', () => {
  it.each([
    ['6', 6], ['1', 1], ['6x', 6], ['0', null], ['-2', null], ['', null], ['x', null],
  ])('reads spot "%s" as %s', (raw, spot) => {
    expect(parseReviewQuery({ spot: raw }).spot).toBe(spot)
  })

  it('has no spot by default', () => {
    expect(parseReviewQuery({}).spot).toBeNull()
  })
})

describe('parseCompareQuery', () => {
  it('has defaults: whole scene, quarter speed, ghost on', () => {
    const q = parseCompareQuery({ match: 'veo-szene-nah-ki' })
    expect(q).toMatchObject({ match: 'veo-szene-nah-ki', player: null, from: null, to: null, speed: 0.25, ghost: true, view: 'free', figure: 'template', fx: true })
  })

  it('reads range, speed, player and ghost', () => {
    expect(parseCompareQuery({ player: 'own-6', from: '3.2', to: '4.4', speed: '0.5', ghost: '0' }))
      .toMatchObject({ player: 'own-6', from: 3.2, to: 4.4, speed: 0.5, ghost: false })
  })

  it('falls back on invalid values', () => {
    const q = parseCompareQuery({ from: '-1', to: 'x', speed: '3' })
    expect(q).toMatchObject({ from: null, to: null, speed: 0.25 })
    expect(parseCompareQuery({ from: '5', to: '4' }).to).toBeNull()
    expect(parseCompareQuery({ view: 'below' }).view).toBe('free')
  })

  it('reads the camera angle', () => {
    expect(parseCompareQuery({ view: 'left' }).view).toBe('left')
  })
})

describe('compareFrames', () => {
  it('keeps a start inside the track', () => {
    expect(compareFrames(1, null, 25, 250)).toEqual({ first: 25, last: 249 })
    expect(compareFrames(3.2, 4.4, 25, 250)).toEqual({ first: 80, last: 110 })
  })

  it('clamps a start beyond the track to its final frame', () => {
    expect(compareFrames(20, null, 25, 250)).toEqual({ first: 249, last: 249 })
    expect(compareFrames(20, 30, 25, 250)).toEqual({ first: 249, last: 249 })
  })
})
