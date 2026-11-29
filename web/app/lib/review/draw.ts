// Draws one video frame of a spot with the paths and boxes of its participants onto a canvas.
import type { Rect, Spot } from './api'
import { boxAt, letterColor, participantsOf, pathPoints, phaseOf } from './geometry'

/** What the drawing needs of a 2D context (a recording stand-in satisfies it in tests). */
export type Surface = Pick<CanvasRenderingContext2D,
  'drawImage' | 'beginPath' | 'moveTo' | 'lineTo' | 'stroke' | 'strokeRect' | 'fillText' | 'setLineDash' |
  'lineWidth' | 'globalAlpha' | 'strokeStyle' | 'fillStyle' | 'font' | 'imageSmoothingQuality'> & { canvas: { width: number, height: number } }

export interface DrawParams {
  video: CanvasImageSource
  spot: Spot
  /** The visible part of the lens image (see cropView). */
  view: Rect
  /** Height of one lens in the video; the lens of the spot starts at `spot.lens * lensHeight`. */
  lensHeight: number
  fps: number
  /** Number of the displayed video frame. */
  frame: number
  /** The translated label of an estimated box, e.g. "A (estimated)". */
  estimatedLabel: (letter: string) => string
}

export function drawFrame(ctx: Surface, { video, spot, view, lensHeight, fps, frame, estimatedLabel }: DrawParams): void {
  const [x, y, w, h] = view
  const k = ctx.canvas.width / w
  ctx.imageSmoothingQuality = 'high'
  ctx.drawImage(video, x, y + spot.lens * lensHeight, w, h, 0, 0, ctx.canvas.width, ctx.canvas.height)
  const after = phaseOf(spot, frame) === 'after'
  const everyone = participantsOf(spot)
  // path: strong up to now, pale afterwards; gaps are bridged by the straight line
  ctx.lineWidth = 5
  for (const p of everyone) {
    for (const [from, to, alpha] of [[0, frame, 0.9], [frame, Infinity, 0.35]] as const) {
      const part = pathPoints(p, from, to)
      if (part.length < 2) continue
      ctx.globalAlpha = alpha
      ctx.strokeStyle = letterColor(p.letter)
      ctx.beginPath()
      part.forEach(([px, py], i) => {
        if (i) ctx.lineTo((px - x) * k, (py - y) * k)
        else ctx.moveTo((px - x) * k, (py - y) * k)
      })
      ctx.stroke()
    }
  }
  ctx.globalAlpha = 1
  const side = after ? spot.after : spot.before
  for (const p of everyone) {
    if (!side.some((q) => q.letter === p.letter)) continue
    const found = boxAt(p, frame, fps)
    if (!found) continue
    const { box, estimated } = found
    ctx.strokeStyle = letterColor(p.letter)
    ctx.lineWidth = 3
    ctx.globalAlpha = estimated ? 0.55 : 1
    ctx.setLineDash(estimated ? [3, 7] : after ? [] : [10, 6])
    ctx.strokeRect((box[0] - x) * k, (box[1] - y) * k, (box[2] - box[0]) * k, (box[3] - box[1]) * k)
    ctx.setLineDash([])
    ctx.fillStyle = letterColor(p.letter)
    ctx.font = 'bold 28px system-ui, sans-serif'
    ctx.fillText(estimated ? estimatedLabel(p.letter) : p.letter, (box[0] - x) * k, (box[1] - y) * k - 6)
    ctx.globalAlpha = 1
  }
}
