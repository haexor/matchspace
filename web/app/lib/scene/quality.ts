// Quality levels of the 3D pages (019 US3, FR-014, research R13): `quality=high|standard|low` in the address, standard by default.
// high is what fx=1 rendered so far, low what fx=0 rendered (fx=0 stays an alias of low, fx=1 of high); standard halves the cost of the
// ambient occlusion and the multisampling. A page whose frame time stays above SLOW_MS for two measuring windows names the lower level.
import type { PostfxOptions } from './postfx'

export const QUALITIES = ['high', 'standard', 'low'] as const
export type Quality = typeof QUALITIES[number]

export interface QualityLevel {
  /** Overrides of the post-processing; null renders without it. */
  postfx: Partial<PostfxOptions> | null
  /** Largest shadow map of the sun. */
  shadowMap: number
  /** Physical skin and fabric materials. */
  physical: boolean
}

export const LEVELS: Record<Quality, QualityLevel> = {
  high: { postfx: { aoScale: 1, msaa: 4, smaa: true }, shadowMap: 4096, physical: true },
  standard: { postfx: { aoScale: 0.5, msaa: 2, smaa: true }, shadowMap: 2048, physical: true },
  low: { postfx: null, shadowMap: 1024, physical: false },
}

/** Frame time (ms) above which a measuring window counts as slow, and how many slow windows in a row bring up the hint. */
export const SLOW_MS = 33
export const SLOW_WINDOWS = 2

/** The level of the address: `quality` when valid, otherwise fx=0 → low, fx=1 → high, nothing → standard. */
export function parseQuality(quality: string | null | undefined, fx: string | null | undefined): Quality {
  const level = QUALITIES.find((q) => q === quality)
  if (level) return level
  if (fx === '0') return 'low'
  if (fx === '1') return 'high'
  return 'standard'
}

/** The next lower level, null below low. */
export function lowerLevel(level: Quality): Quality | null {
  return level === 'high' ? 'standard' : level === 'standard' ? 'low' : null
}

/** Whether the last SLOW_WINDOWS frame-time windows were all slow (a level that has a lower one only). */
export function isSlow(windows: readonly number[], level: Quality): boolean {
  if (!lowerLevel(level) || windows.length < SLOW_WINDOWS) return false
  return windows.slice(-SLOW_WINDOWS).every((ms) => ms > SLOW_MS)
}
