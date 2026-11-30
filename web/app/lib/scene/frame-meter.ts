/**
 * Mean frame time over windows of `windowMs` (5 s by default): `tick(now)` once per drawn frame returns the mean in ms when a window has
 * just been completed, otherwise null. The stage writes it to `<html data-frame-ms>` (read by tools/viewer_shot.py --frame-time).
 */
export function createFrameMeter(windowMs = 5000) {
  let start: number | null = null
  let frames = 0
  return {
    tick(now: number): number | null {
      if (start === null) {
        start = now
        frames = 0
        return null
      }
      frames++
      const elapsed = now - start
      if (elapsed < windowMs) return null
      const mean = elapsed / frames
      start = now
      frames = 0
      return mean
    },
  }
}
