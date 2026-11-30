import * as THREE from 'three'
import { describe, expect, it, vi } from 'vitest'
import { faceImageCache, faceUrl, stageFaceTextures } from './face'

/** A fake image loader: each call is pending until the test resolves or rejects it. */
function fakeLoader() {
  const calls: Array<{ url: string, resolve: (image: TexImageSource) => void, reject: (err: Error) => void }> = []
  const load = vi.fn((url: string) => new Promise<TexImageSource>((resolve, reject) => calls.push({ url, resolve, reject })))
  return { load, calls }
}
const image = (): TexImageSource => ({ width: 8, height: 8 }) as unknown as TexImageSource

describe('face textures of a stage', () => {
  it('shares one texture between the figures of a stage and loads the image once for every stage', async () => {
    const { load, calls } = fakeLoader()
    const cache = faceImageCache(load)
    const first = stageFaceTextures(cache), second = stageFaceTextures(cache)
    const pending = [first.get('faces/own-6.png'), first.get('faces/own-6.png'), second.get('faces/own-6.png')]
    calls[0]!.resolve(image())
    const [a, b, c] = await Promise.all(pending)
    expect(load).toHaveBeenCalledTimes(1)
    expect(a).toBe(b)
    expect(c).not.toBe(a) // each stage's renderer uploads its own texture
    expect(a!.image).toBe(c!.image)
    expect(a!.flipY).toBe(false)
    expect(a!.colorSpace).toBe(THREE.SRGBColorSpace)
  })

  it('disposes the textures of a closed stage only, and a later stage reuses the image without loading it again', async () => {
    const { load, calls } = fakeLoader()
    const cache = faceImageCache(load)
    const closing = stageFaceTextures(cache), staying = stageFaceTextures(cache)
    const pending = Promise.all([closing.get('faces/own-6.png'), staying.get('faces/own-6.png')])
    calls[0]!.resolve(image())
    const [gone, kept] = await pending
    const goneDisposed = vi.fn(), keptDisposed = vi.fn()
    gone!.addEventListener('dispose', goneDisposed)
    kept!.addEventListener('dispose', keptDisposed)
    closing.dispose()
    expect(goneDisposed).toHaveBeenCalledTimes(1)
    expect(keptDisposed).not.toHaveBeenCalled()
    await expect(closing.get('faces/own-6.png')).resolves.toBeNull()
    const later = await stageFaceTextures(cache).get('faces/own-6.png')
    expect(later).toBeInstanceOf(THREE.Texture)
    expect(later!.image).toBe(gone!.image)
    expect(load).toHaveBeenCalledTimes(1)
  })

  it('tries a failed image again on a later stage', async () => {
    const { load, calls } = fakeLoader()
    const cache = faceImageCache(load)
    const failed = stageFaceTextures(cache).get('faces/missing.png')
    calls[0]!.reject(new Error('404'))
    await expect(failed).rejects.toThrow('404')
    const retried = stageFaceTextures(cache).get('faces/missing.png')
    expect(load).toHaveBeenCalledTimes(2)
    calls[1]!.resolve(image())
    await expect(retried).resolves.toBeInstanceOf(THREE.Texture)
  })

  it('attaches nothing when the image arrives after the stage closed', async () => {
    const { load, calls } = fakeLoader()
    const stage = stageFaceTextures(faceImageCache(load))
    const late = stage.get('faces/own-6.png')
    stage.dispose()
    calls[0]!.resolve(image())
    await expect(late).resolves.toBeNull()
  })
})

describe('faceUrl', () => {
  it('appends the content version so a rewritten image gets its own cache entry', () => {
    expect(faceUrl('/data/s/', 'faces/own-6.png', 'a1b2c3')).toBe('/data/s/faces/own-6.png?v=a1b2c3')
    expect(faceUrl('/data/s/', 'faces/own-6.png', 'a b')).toBe('/data/s/faces/own-6.png?v=a%20b')
  })

  it('keeps the bare file for scenes written without a version', () => {
    expect(faceUrl('/data/s/', 'faces/own-6.png')).toBe('/data/s/faces/own-6.png')
    expect(faceUrl('/data/s/', 'faces/own-6.png', null)).toBe('/data/s/faces/own-6.png')
    expect(faceUrl('/data/s/', 'faces/own-6.png', '')).toBe('/data/s/faces/own-6.png')
  })
})
