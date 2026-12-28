// All figures of a scene: poses, levels of detail, the sorting in a worker, and the soft shadows on the ground.
import * as THREE from 'three'
import { createFigure } from './figure'
import type { Figure } from './figure'
import type { FigureData, Level } from './files'
import { chooseLevel, presentLevel } from './order'
import type { SortAnswer, SortFigure, SortLevel, SortRequest } from './sort-worker'

const FIGURE_HEIGHT = 1.85
const FIGURE_REACH = 1.3
const SHADOW_SIZE = 1.1
/** Figures are drawn after the ground (negative), the furthest first. */
const FIRST_ORDER = 1000
/** Finer levels fetched at the same time: they are megabytes each and must leave room for the movement. */
const FETCHES = 2
const RETRY_MS = 2000
export const SHADOW_ORDER = -5

function shadowTexture(): THREE.CanvasTexture {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 64
  const context = canvas.getContext('2d')!
  const fade = context.createRadialGradient(32, 32, 0, 32, 32, 32)
  fade.addColorStop(0, 'rgb(0 0 0 / 60%)')
  fade.addColorStop(1, 'rgb(0 0 0 / 0%)')
  context.fillStyle = fade
  context.fillRect(0, 0, 64, 64)
  return new THREE.CanvasTexture(canvas)
}

export function createCrowd(scene: THREE.Scene, players: FigureData[], light: number) {
  const viewport = new THREE.Vector2(1, 1)
  const figures = players.map((data) => createFigure(data, viewport, light))
  const map = shadowTexture()
  const flat = new THREE.PlaneGeometry(SHADOW_SIZE, SHADOW_SIZE).rotateX(-Math.PI / 2)
  const dark = new THREE.MeshBasicMaterial({ map, transparent: true, depthWrite: false, toneMapped: false })
  const shadows = figures.map(() => new THREE.Mesh(flat, dark))
  for (const shadow of shadows) shadow.renderOrder = SHADOW_ORDER
  scene.add(...figures.map((figure) => figure.mesh), ...shadows)

  const worker = new Worker(new URL('./sort-worker.ts', import.meta.url), { type: 'module' })
  const send = (request: SortRequest, transfer: Transferable[] = []) => worker.postMessage(request, transfer)
  const forSorting = (level: Level): SortLevel => ({
    n: level.n, position: level.position.slice(), bone: Uint8Array.from({ length: level.n }, (_, i) => level.bone[i * 4]!), // the strongest comes first
  })
  send({ levels: players.map((data) => data.levels.map((level) => level && forSorting(level))) })
  let fetches = 0
  const asked = new Set<string>()
  function fetchLevel(index: number, level: number): void {
    const key = `${index}/${level}`
    if (fetches >= FETCHES || asked.has(key)) return
    asked.add(key)
    fetches++
    const data = players[index]!
    data.fetchLevel(level).then(() => {
      fetches--
      asked.delete(key)
      send({ figure: index, level, data: forSorting(data.levels[level]!) })
    }, (cause) => {
      fetches--
      console.error(cause)
      setTimeout(() => asked.delete(key), RETRY_MS)
    })
  }
  let busy = false
  let settle: { done: () => void, failed: (cause: Error) => void } | null = null
  worker.onmessage = ({ data }: MessageEvent<SortAnswer>) => {
    for (const { figure, level, order } of data) figures[figure]!.show(level, order as Uint32Array<ArrayBuffer>)
    busy = false
    settle?.done()
  }
  let broken: Error | null = null
  worker.onerror = (event) => {
    const cause = broken = new Error(`the figures cannot be sorted: ${event.message}`)
    if (settle) settle.failed(cause)
    else console.error(cause)
  }

  const frustum = new THREE.Frustum()
  const matrix = new THREE.Matrix4()
  const forward = new THREE.Vector3()
  const ball = new THREE.Sphere(new THREE.Vector3(), FIGURE_REACH)

  /** The visible figures with their level, and where they are drawn. */
  function look(camera: THREE.PerspectiveCamera): SortFigure[] {
    camera.updateMatrixWorld()
    camera.getWorldDirection(forward)
    frustum.setFromProjectionMatrix(matrix.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse))
    const wanted: SortFigure[] = []
    figures.forEach((figure, index) => {
      const depth = ball.center.copy(figure.hip).sub(camera.position).dot(forward)
      ball.center.copy(figure.hip)
      figure.mesh.renderOrder = FIRST_ORDER - depth
      figure.mesh.visible = index !== hidden && depth > -FIGURE_REACH && frustum.intersectsSphere(ball)
      if (!figure.mesh.visible || busy || !figure.spare) return
      const pixels = (FIGURE_HEIGHT * viewport.y) / (2 * Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2) * Math.max(0.1, depth))
      const { levels } = figure.data
      const level = figure.wanted = chooseLevel(pixels, figure.wanted, levels.length)
      if (!levels[level]) fetchLevel(index, level)
      wanted.push({
        figure: index, level: presentLevel(level, levels), bones: figure.pose.slice(),
        hip: figure.hip.toArray(), order: figure.spare,
      })
    })
    return wanted
  }

  function update(t: number, camera: THREE.PerspectiveCamera): void {
    figures.forEach((figure, i) => {
      figure.setTime(t)
      shadows[i]!.position.set(figure.hip.x, 0.01, figure.hip.z)
    })
    sort(camera)
  }

  /** Asks the worker for a new order unless it still works on the last one. */
  function sort(camera: THREE.PerspectiveCamera): void {
    const wanted = look(camera)
    if (busy || !wanted.length) return
    busy = true
    for (const { figure } of wanted) figures[figure]!.spare = null
    send({ figures: wanted, forward: forward.toArray() }, wanted.map((w) => w.order.buffer))
  }

  /** The figure that is not drawn: the one whose eyes are looked through. */
  let hidden = -1
  return {
    figures: figures as readonly Figure[],
    hide(index: number): void { hidden = index },
    setViewport: (width: number, height: number) => viewport.set(width, height),
    update,
    /** Whether the movement of every figure at the frame t is there; asks for it. */
    ready: (t: number) => figures.map((figure) => figure.ready(t)).every(Boolean),
    /** update, and resolves when the visible figures have been sorted for it once. */
    first(t: number, camera: THREE.PerspectiveCamera): Promise<void> {
      return new Promise((resolve, reject) => {
        if (broken) { reject(broken); return } // the worker can fail before anyone waits for it
        settle = { done: () => { settle = null; resolve() }, failed: reject }
        update(t, camera)
        if (!busy) settle.done()
      })
    },
    dispose(): void {
      worker.terminate()
      for (const figure of figures) figure.dispose()
      map.dispose()
      flat.dispose()
      dark.dispose()
    },
  }
}
