// Sorts the splats of the figures beside the page's own thread.
import { backToFront } from './order'

export interface SortLevel { n: number, position: Float32Array, bone: Uint8Array }
export interface SortFigure { figure: number, level: number, bones: Float32Array, hip: [number, number, number], order: Uint32Array }
export type SortRequest = { levels: Array<Array<SortLevel | null>> } | { figure: number, level: number, data: SortLevel }
  | { figures: SortFigure[], forward: [number, number, number] }
export type SortAnswer = Array<Pick<SortFigure, 'figure' | 'level' | 'order'>>

let levels: Array<Array<SortLevel | null>> = []

self.onmessage = ({ data }: MessageEvent<SortRequest>) => {
  if ('levels' in data) {
    levels = data.levels
    return
  }
  if ('data' in data) {
    levels[data.figure]![data.level] = data.data
    return
  }
  const answer: SortAnswer = data.figures.map(({ figure, level, bones, hip, order }) => {
    const { n, position, bone } = levels[figure]![level]! // the page asks only for levels it has sent
    backToFront(position, bone, n, bones, data.forward, hip, order)
    return { figure, level, order }
  })
  postMessage(answer, { transfer: answer.map((a) => a.order.buffer) })
}
