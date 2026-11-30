import * as THREE from 'three'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { faceTexture } from './template'

afterEach(() => {
  vi.restoreAllMocks()
})

describe('faceTexture', () => {
  it('loads a face image once and hands every figure the same texture', async () => {
    const load = vi.spyOn(THREE.TextureLoader.prototype, 'loadAsync').mockImplementation(async () => new THREE.Texture())
    const [a, b] = await Promise.all([faceTexture('data/scene/face-own-1.png'), faceTexture('data/scene/face-own-1.png')])
    expect(load).toHaveBeenCalledTimes(1)
    expect(a).toBe(b)
    expect(a.flipY).toBe(false)
    expect(a.colorSpace).toBe(THREE.SRGBColorSpace)
    await faceTexture('data/scene/face-own-2.png')
    expect(load).toHaveBeenCalledTimes(2)
  })

  it('tries a failed image again', async () => {
    const load = vi.spyOn(THREE.TextureLoader.prototype, 'loadAsync').mockRejectedValueOnce(new Error('404')).mockImplementation(async () => new THREE.Texture())
    await expect(faceTexture('data/scene/face-missing.png')).rejects.toThrow('404')
    await expect(faceTexture('data/scene/face-missing.png')).resolves.toBeInstanceOf(THREE.Texture)
    expect(load).toHaveBeenCalledTimes(2)
  })
})
