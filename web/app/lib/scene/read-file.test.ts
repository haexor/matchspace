import { describe, expect, it, vi } from 'vitest'
import { readFile } from './read-file'

describe('readFile', () => {
  it('asks again when the connection broke off, but not after an answer of the server', async () => {
    const broken = vi.fn<typeof fetch>().mockRejectedValueOnce(new TypeError('Failed to fetch')).mockResolvedValue(new Response('here'))
    expect(await readFile('/a', (response) => response.text(), broken)).toBe('here')
    const missing = vi.fn<typeof fetch>().mockResolvedValue(new Response('', { status: 404 }))
    await expect(readFile('/data/a.bin', (response) => response.text(), missing)).rejects.toThrow('a.bin: 404')
    expect(missing).toHaveBeenCalledTimes(1)
  })
})
