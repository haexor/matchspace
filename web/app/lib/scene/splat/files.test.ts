import { describe, expect, it, vi } from 'vitest'
import { FRAME_VALUES, readFigure, readFile, readScene } from './files'
import { packLevel } from './figure'
import { ROW } from './material'

const scene = {
  format: 1, players: [{ id: 'own-7', name: 'Own 7' }], missing: [], frames: 2, fps: 25, camera: null, ball: [[0, 0, 0], null], ballLook: null, figureLight: 0.8,
  pitch: { length: 100, width: 60, ground: { file: 'ground.jpg', margin: { left: 3, right: 3, far: 2, near: 2 } } },
  surroundings: { walls: [], sky: '#ffffff', near: null, rail: null },
}

describe('readScene', () => {
  it('takes a complete description', () => {
    expect(readScene(scene).players[0]!.id).toBe('own-7')
  })
  it.each([
    ['format', { ...scene, format: 2 }], ['frames', { ...scene, frames: 0 }], ['ball', { ...scene, ball: [] }],
    ['players', { ...scene, players: [{ id: '../x', name: 'x' }] }],
    ['picture', { ...scene, pitch: { ...scene.pitch, ground: { ...scene.pitch.ground, file: '../a.jpg' } } }],
  ])('names what is wrong: %s', (word, value) => {
    expect(() => readScene(value)).toThrow(word)
  })
})

describe('readFile', () => {
  it('asks again when the connection broke off, but not after an answer of the server', async () => {
    const broken = vi.fn<typeof fetch>().mockRejectedValueOnce(new TypeError('Failed to fetch')).mockResolvedValue(new Response('here'))
    expect(await readFile('/a', (response) => response.text(), broken)).toBe('here')
    const missing = vi.fn<typeof fetch>().mockResolvedValue(new Response('', { status: 404 }))
    await expect(readFile('/data/a.bin', (response) => response.text(), missing)).rejects.toThrow('a.bin: 404')
    expect(missing).toHaveBeenCalledTimes(1)
  })
})

/** Splats in the layout of PLAYER.bin (contracts/figure-files.md). */
function splats(n: number): ArrayBuffer {
  const buffer = new ArrayBuffer(n * 36)
  new Float32Array(buffer, 0, n * 3).forEach((_, i, a) => { a[i] = i + 0.5 })
  new Uint8Array(buffer, n * 12, n * 4).forEach((_, i, a) => { a[i] = i })
  new Uint16Array(buffer, n * 16, n * 6).forEach((_, i, a) => { a[i] = 100 + i })
  new Uint8Array(buffer, n * 28, n * 4).forEach((_, i, a) => { a[i] = i % 55 })
  new Uint8Array(buffer, n * 32, n * 4).fill(255)
  return buffer
}
const bones = (frames: number) => new Float32Array(frames * FRAME_VALUES).buffer

describe('readFigure', () => {
  const description = { levels: [{ n: 3, offset: 0 }], frames: 2, hip: [[0, 0], [1, 1]] as Array<[number, number]> }
  it('cuts the file into levels that packLevel puts on textures', () => {
    const { levels } = readFigure('a', description, splats(3), bones(2))
    const packed = packLevel(levels[0]!)
    expect(packed.rows).toBe(1)
    expect(packed.placeAndColour).toHaveLength(ROW * 4)
    expect(new Float32Array(packed.placeAndColour.buffer, 16, 3)).toEqual(new Float32Array([3.5, 4.5, 5.5]))
    expect(packed.placeAndColour[7]).toBe(0x07060504)
    expect([...packed.covariance.slice(8, 15)]).toEqual([106, 107, 108, 0, 109, 110, 111])
    expect(packed.boneAndWeight[3]).toBe(0xffffffff)
  })
  it('refuses files that do not belong together', () => {
    expect(() => readFigure('a', description, splats(2), bones(2))).toThrow('shorter')
    expect(() => readFigure('a', description, splats(3), bones(1))).toThrow('movement')
  })
})
