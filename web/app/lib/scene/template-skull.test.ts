import { readFileSync } from 'node:fs'
import { describe, expect, it, vi } from 'vitest'
import { skullFor } from './template'
import type { BodyModel } from './body-model'

// 026 US3: the scene build corrects the motion with the preset's body model, so its figures need no skull check of their own.
const model = JSON.parse(readFileSync(new URL('../../../../tests/fixtures/body-model.json', import.meta.url), 'utf8')).model as BodyModel

describe('skull of a template figure', () => {
  it('is not measured for a preset with a body model', () => {
    const measure = vi.fn(() => ({ centre: 0 }))
    expect(skullFor(model, measure)).toBeNull()
    expect(measure).not.toHaveBeenCalled()
  })

  it('is measured for a preset built before the body model', () => {
    const skull = { centre: 1 }
    expect(skullFor(null, () => skull)).toBe(skull)
    expect(skullFor(undefined, () => skull)).toBe(skull)
  })
})
