import { describe, expect, it } from 'vitest'
import { gradeUniforms, passPlan, postfxOptions } from './postfx'

// 019 T051: the scene's colour grade after the output pass, before edge smoothing; no pass at all without post-processing.
describe('grade pass', () => {
  it('sits after the output pass and before SMAA', () => {
    expect(passPlan(postfxOptions(true)!)).toEqual(['render', 'ao', 'output', 'grade', 'smaa'])
    expect(postfxOptions(false)).toBeNull()
  })

  it('hands the matrix to the shader column by column', () => {
    const u = gradeUniforms({ matrix: [[1, 2, 3], [4, 5, 6], [7, 8, 9]], offset: [0.1, 0.2, 0.3] })
    expect(u.matrix).toEqual([1, 4, 7, 2, 5, 8, 3, 6, 9])
    expect(u.offset).toEqual([0.1, 0.2, 0.3])
  })
})
