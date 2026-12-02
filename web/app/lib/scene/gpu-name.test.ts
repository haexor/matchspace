import { describe, expect, it } from 'vitest'
import { gpuName } from './gpu-name'

// 022 T004: the GPU behind a frame-time measurement.
function context(extension: boolean, unmasked: unknown, masked: unknown) {
  return {
    getExtension: (name: string) => (extension && name === 'WEBGL_debug_renderer_info' ? {} : null),
    getParameter: (p: number) => (p === 0x9246 ? unmasked : p === 0x1F01 ? masked : null),
  }
}

describe('gpuName', () => {
  it('takes the unmasked renderer when the browser offers it', () => {
    expect(gpuName(context(true, 'ANGLE (NVIDIA, NVIDIA RTX A2000 8GB Laptop GPU)', 'WebKit WebGL'))).toBe('ANGLE (NVIDIA, NVIDIA RTX A2000 8GB Laptop GPU)')
  })

  it('falls back to the masked renderer without the extension', () => {
    expect(gpuName(context(false, 'hidden', 'WebKit WebGL'))).toBe('WebKit WebGL')
  })

  it('falls back when the unmasked string is empty', () => {
    expect(gpuName(context(true, '  ', 'Mesa llvmpipe'))).toBe('Mesa llvmpipe')
  })

  it('says unknown without a context or a name', () => {
    expect(gpuName(null)).toBe('unknown')
    expect(gpuName(context(true, null, 42))).toBe('unknown')
  })
})
