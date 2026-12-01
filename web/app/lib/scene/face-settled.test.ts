import { describe, expect, it } from 'vitest'
import { stageFaceTextures } from './face'

describe('stageFaceTextures settled', () => {
  it('resolves after every asked texture arrived or failed, and after the first callers attached it', async () => {
    let release: (v: TexImageSource) => void = () => {}
    const image = (url: string) => url === 'bad'
      ? Promise.reject(new Error('missing'))
      : new Promise<TexImageSource>((resolve) => { release = resolve })
    const faces = stageFaceTextures(image)
    const order: string[] = []
    faces.get('a').then(() => order.push('attached'), () => {})
    faces.get('bad').catch(() => order.push('failed'))
    let done = false
    const settled = faces.settled().then(() => { done = true; order.push('settled') })
    await Promise.resolve()
    expect(done).toBe(false)
    release({ width: 1, height: 1 } as unknown as TexImageSource)
    await settled
    expect(order).toEqual(['failed', 'attached', 'settled'])
  })

  it('resolves at once with nothing asked', async () => {
    await expect(stageFaceTextures(() => Promise.reject(new Error('unused'))).settled()).resolves.toBeUndefined()
  })
})
