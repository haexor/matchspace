import { describe, expect, it } from 'vitest'
import { bootMaterial } from './garments.js'

// 019 T058: the boots' upper is smooth, sole and studs stay matt.
describe('bootMaterial roughness', () => {
  it('has a smooth upper and turns matt below the sole line', () => {
    const m = bootMaterial('#202020')
    expect(m.roughness).toBeCloseTo(0.35)
    const shader = { uniforms: {}, vertexShader: '#include <common>\n#include <begin_vertex>', fragmentShader: '#include <common>\n#include <color_fragment>\n#include <roughnessmap_fragment>' }
    m.onBeforeCompile(shader as never, {} as never)
    expect(shader.fragmentShader).toContain('roughnessFactor = mix(0.8, roughnessFactor')
  })
})
