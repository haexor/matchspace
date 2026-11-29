import { describe, expect, it } from 'vitest'
import { fetchSpots, parseSpots, postAnswer, ReviewApiError } from './api'

const spotJson = {
  id: 's1', kinds: ['occlusion'], frame: 50, from: 35, to: 65, lens: 0, crop: [0, 0, 64, 64],
  before: [{ player: 'a', letter: 'A', anchor: [49, 0, 0, 1, 2, 3, 4], boxes: { 49: [1, 2, 3, 4], 47: [1, 2, 3, 4] } }],
  after: [{ player: 'a', letter: 'A', anchor: [50, 0, 0, 1, 2, 3, 4], boxes: { 50: [1, 2, 3, 4] } }],
  proposal: { A: 'A', B: null }, priority: 2, number: null,
}
const spotsJson = { scene: 'scene', fps: 10, lensSize: [64, 64], spots: [spotJson], answers: {}, open: 1 }

const reply = (body: unknown, status = 200): typeof fetch => async () => new Response(JSON.stringify(body), { status })

describe('parseSpots', () => {
  it('reads the contract', () => {
    const d = parseSpots(spotsJson)
    expect(d.scene).toBe('scene')
    expect(d.lensSize).toEqual([64, 64])
    expect(d.spots[0]?.before[0]?.frames).toEqual([47, 49])
    expect(d.spots[0]?.before[0]?.boxes.get(49)).toEqual([1, 2, 3, 4])
    expect(d.spots[0]?.proposal).toEqual({ A: 'A', B: null })
  })
  it('accepts a scene without lens size and answers of the analysis', () => {
    const d = parseSpots({ ...spotsJson, lensSize: null, answers: { s1: { spot: 's1', choice: 'proposed', mapping: {}, numbers: { A: 7 }, source: 'auto' } } })
    expect(d.lensSize).toBeNull()
    expect(d.answers.s1).toMatchObject({ source: 'auto', numbers: { A: 7 }, repeat: false })
  })
  it.each([
    ['no object', 'x'],
    ['fps missing', { ...spotsJson, fps: undefined }],
    ['fps zero', { ...spotsJson, fps: 0 }],
    ['spots not a list', { ...spotsJson, spots: {} }],
    ['crop with three numbers', { ...spotsJson, spots: [{ ...spotJson, crop: [0, 0, 1] }] }],
    ['box with a string', { ...spotsJson, spots: [{ ...spotJson, before: [{ player: 'a', letter: 'A', boxes: { 1: [1, 2, 3, 'x'] } }] }] }],
    ['unknown choice', { ...spotsJson, answers: { s1: { spot: 's1', choice: 'maybe' } } }],
    ['open missing', { ...spotsJson, open: undefined }],
  ])('refuses %s', (_name, raw) => {
    expect(() => parseSpots(raw)).toThrow(ReviewApiError)
  })
})

describe('fetchSpots', () => {
  it('returns validated data', async () => {
    expect((await fetchSpots(reply(spotsJson))).spots).toHaveLength(1)
  })
  it('reports a missing server as a network error', async () => {
    const failing: typeof fetch = async () => { throw new TypeError('Failed to fetch') }
    await expect(fetchSpots(failing)).rejects.toMatchObject({ kind: 'network', message: 'Failed to fetch' })
  })
  it('reports a page that is not JSON as a shape error', async () => {
    const html: typeof fetch = async () => new Response('<html>', { status: 404 })
    await expect(fetchSpots(html)).rejects.toMatchObject({ kind: 'shape' })
  })
})

describe('postAnswer', () => {
  const body = { spot: 's1', choice: 'proposed' as const, mapping: {}, numbers: {}, repeat: false }
  it('sends JSON to /answer and returns warnings and the open count', async () => {
    let seen: { url: string, init?: RequestInit } | null = null
    const stub: typeof fetch = async (url, init) => {
      seen = { url: String(url), init }
      return new Response(JSON.stringify({ ok: true, warnings: ['w'], open: 3 }))
    }
    expect(await postAnswer(stub, body)).toEqual({ warnings: ['w'], open: 3 })
    expect(seen).toMatchObject({ url: '/answer', init: { method: 'POST', body: JSON.stringify(body) } })
    expect(new Headers(seen!.init?.headers).get('Content-Type')).toBe('application/json')
  })
  it('passes on the text of a refusal', async () => {
    await expect(postAnswer(reply({ ok: false, error: 'unknown spot' }, 400), body)).rejects.toMatchObject({ kind: 'refused', message: 'unknown spot' })
  })
  it('refuses a response without the count of open spots', async () => {
    await expect(postAnswer(reply({ ok: true, warnings: [] }), body)).rejects.toMatchObject({ kind: 'shape' })
  })
})
