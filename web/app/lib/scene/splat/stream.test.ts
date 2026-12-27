import { describe, expect, it, vi } from 'vitest'
import { BLOCK_FRAMES, createMovement, partReader } from './stream'

const file = new Uint8Array([0, 1, 2, 3, 4, 5, 6, 7])
const answer = (status: number, bytes: Uint8Array) => new Response(bytes.slice(), { status })

describe('partReader', () => {
  it('asks for a range and takes what comes', async () => {
    const fetchFn = vi.fn(async () => answer(206, file.slice(2, 5)))
    expect(new Uint8Array(await partReader('a.bin', fetchFn)(2, 5))).toEqual(new Uint8Array([2, 3, 4]))
    expect(fetchFn).toHaveBeenCalledWith('a.bin', { cache: 'no-cache', headers: { Range: 'bytes=2-4' } })
  })
  it('keeps the whole file of a server without ranges', async () => {
    const fetchFn = vi.fn(async () => answer(200, file))
    const read = partReader('a.bin', fetchFn)
    expect(new Uint8Array(await read(2, 4))).toEqual(new Uint8Array([2, 3]))
    expect(new Uint8Array(await read(6, 8))).toEqual(new Uint8Array([6, 7]))
    expect(fetchFn).toHaveBeenCalledTimes(1)
  })
  it('fetches the whole file once also for reads that start together', async () => {
    const fetchFn = vi.fn(async () => answer(200, file))
    const read = partReader('a.bin', fetchFn)
    const [a, b] = await Promise.all([read(0, 2), read(4, 6)])
    expect([...new Uint8Array(a), ...new Uint8Array(b)]).toEqual([0, 1, 4, 5])
    expect(fetchFn).toHaveBeenCalledTimes(1)
  })
  it('asks again after a failed first request', async () => {
    const fetchFn = vi.fn(async () => answer(206, file.slice(0, 2))).mockResolvedValueOnce(answer(500, file))
    const read = partReader('a.bin', fetchFn)
    await expect(read(0, 2)).rejects.toThrow('500')
    expect((await read(0, 2)).byteLength).toBe(2)
  })
})

describe('createMovement', () => {
  /** One value per frame: its number. */
  const numbers = (from: number, to: number) => Float32Array.from({ length: (to - from) / 4 }, (_, i) => from / 4 + i).buffer
  const frames = 5 * BLOCK_FRAMES + 7

  it('holds the block of a frame and the next one, and lets old ones go', async () => {
    const read = vi.fn(async (from: number, to: number) => numbers(from, to))
    const movement = createMovement(frames, 1, read)
    expect(movement.at(0)).toBeNull()
    await movement.want(0)
    await movement.want(0)
    expect(movement.at(0)![0]).toBe(0)
    expect(movement.at(BLOCK_FRAMES + 1)![0]).toBe(BLOCK_FRAMES + 1)
    expect(read).toHaveBeenCalledTimes(2)
    await movement.want(3 * BLOCK_FRAMES)
    await new Promise((resolve) => setTimeout(resolve))
    expect(movement.at(0)).toBeNull()
    expect(movement.at(3 * BLOCK_FRAMES)).not.toBeNull()
  })
  it('keeps what is wanted now when an earlier answer comes late', async () => {
    const late: Array<() => void> = []
    const movement = createMovement(frames, 1, (from, to) => (from === 0 ? new Promise((resolve) => late.push(() => resolve(numbers(from, to)))) : Promise.resolve(numbers(from, to))))
    const first = movement.want(0)
    await movement.want(3 * BLOCK_FRAMES)
    await movement.want(2 * BLOCK_FRAMES)
    late[0]!()
    await first
    expect(movement.at(0)).toBeNull()
    expect(movement.at(2 * BLOCK_FRAMES)).not.toBeNull()
    expect(movement.at(3 * BLOCK_FRAMES)).not.toBeNull()
  })
  it('wants the first block after the last one', async () => {
    const movement = createMovement(frames, 1, async (from, to) => numbers(from, to))
    await movement.want(frames - 1)
    await new Promise((resolve) => setTimeout(resolve))
    expect(movement.at(frames - 1)![0]).toBe(frames - 1)
    expect(movement.at(0)![0]).toBe(0)
  })
  it('reports a file that ends too early', async () => {
    const onError = vi.fn()
    await expect(createMovement(10, 1, async () => new ArrayBuffer(4), onError).want(0)).rejects.toThrow('frames')
  })
})
