// The cloth of a page with the engine in a worker (025 US3, T036, research R5). The page keeps the clock, the players' poses and what is
// shown (cloth-player.ts); the steps run in the worker (cloth-worker-host.ts). One step job is out at a time: the page sends the poses of
// the frame and goes on drawing with the state it has; the answer comes a frame or two later and is shown from then on. Steps due while
// a job is out are added to the next one (at most MAX_STEPS, as in the page's thread), so a worker that cannot keep up slows the cloth down
// instead of piling up work.
import { ClothPlayer, ClothScene } from './cloth-player'
import type { ClothFigure, ClothScenes } from './cloth-player'
import { MAX_STEPS, RATE, advance, clothClock } from './cloth-time'
import type { ClothMesh } from './cloth-world'
import type { FromWorker, StepEntry, ToWorker } from './cloth-worker-host'

/** What the page needs of a worker (a Worker, or a stand-in in the tests). */
export interface WorkerPort {
  postMessage: (message: ToWorker, transfer?: Transferable[]) => void
  onmessage: ((event: { data: FromWorker }) => void) | null
  onerror?: ((event: unknown) => void) | null
  terminate: () => void
}

/** Step jobs per published measurement of the worker's cost. */
const JOBS = 60

export class WorkerClothScene implements ClothScenes {
  private readonly players = new Map<number, ClothPlayer>()
  private readonly ids = new Map<ClothPlayer, number>()
  private readonly meshIds = new WeakMap<ClothMesh, number>()
  /** Per player the state buffer it gave up at the last answer: it goes back to the worker with the next step. */
  private readonly spare = new Map<number, Float32Array>()
  private readonly clock = clothClock()
  private nextPlayer = 1
  private nextMesh = 1
  private enabled = true
  private busy = false
  private due = { steps: 0, reset: false }
  /** The worker's time per step job and the steps and players in them, summed until published. */
  private spent = { ms: 0, steps: 0, players: 0, jobs: 0 }
  private sentSteps = 0

  private constructor(private readonly port: WorkerPort) {
    port.onmessage = (event) => this.receive(event.data)
  }

  /** The scene once the worker has loaded the engine; rejects when it cannot. */
  static create(port: WorkerPort): Promise<WorkerClothScene> {
    return new Promise((resolve, reject) => {
      const fail = (cause: unknown) => { port.terminate(); reject(cause) }
      port.onerror = fail
      port.onmessage = (event) => {
        if (event.data.type === 'ready') { port.onerror = null; resolve(new WorkerClothScene(port)) }
        else if (event.data.type === 'failed') fail(new Error(`the cloth worker could not start: ${event.data.message}`))
      }
    })
  }

  private meshId(mesh: ClothMesh): number {
    let id = this.meshIds.get(mesh)
    if (id === undefined) {
      id = this.nextMesh++
      this.meshIds.set(mesh, id)
      this.port.postMessage({ type: 'mesh', id, mesh }) // copied once per mesh; the presets' players share theirs
    }
    return id
  }

  add(figure: ClothFigure): ClothPlayer {
    const id = this.nextPlayer++
    const player = new ClothPlayer(figure, { setEnabled: (on) => this.port.postMessage({ type: 'enable', player: id, on }) })
    this.port.postMessage({ type: 'add', player: id, meshes: player.garments.map((g) => this.meshId(g.mesh)) })
    this.players.set(id, player)
    this.ids.set(player, id)
    player.setEnabled(this.enabled)
    return player
  }

  remove(player: ClothPlayer): void {
    const id = this.ids.get(player)
    player.dispose()
    if (id === undefined) return
    this.port.postMessage({ type: 'remove', player: id })
    this.players.delete(id)
    this.ids.delete(player)
    this.spare.delete(id)
  }

  setEnabled(on: boolean): void {
    this.enabled = on
    for (const p of this.players.values()) p.setEnabled(on)
    if (on) this.clock.pendingReset = true
  }

  get on(): boolean {
    return this.enabled
  }

  advance(time: number, playing = true): number {
    const began = performance.now()
    const { steps, reset } = advance(this.clock, time, playing)
    this.due = { steps: Math.min(MAX_STEPS, this.due.steps + steps), reset: this.due.reset || reset }
    if (!this.busy) this.send()
    const alpha = this.clock.carry * RATE // the part of a step since the last one
    for (const p of this.players.values()) p.read(alpha)
    return performance.now() - began
  }

  /** The poses of this frame to the worker, for the steps due. */
  private send(): void {
    const { steps, reset } = this.due, entries: StepEntry[] = [], transfer: Transferable[] = []
    for (const [id, p] of this.players) {
      if (!p.on) continue
      const place = p.takeReset() || reset
      if (steps === 0 && !place) continue
      const matrices = p.pose().slice(), buffer = this.spare.get(id) ?? null
      this.spare.delete(id)
      entries.push({ player: id, matrices, place, buffer })
      transfer.push(matrices.buffer)
      if (buffer) transfer.push(buffer.buffer)
    }
    this.due = { steps: 0, reset: false }
    if (!entries.length) return
    this.port.postMessage({ type: 'step', steps, players: entries }, transfer)
    this.busy = true
    this.sentSteps = steps
  }

  private receive(message: FromWorker): void {
    if (message.type === 'stepped') {
      for (const { player, buffer } of message.players) {
        const p = this.players.get(player)
        if (p?.on) this.spare.set(player, p.swapBuffer(buffer))
      }
      this.busy = false
      this.measure(message.ms, message.players.length)
    } else if (message.type === 'error') {
      console.error(`the cloth of a player could not be made; its kit stays bound: ${message.message}`)
      this.players.get(message.player)?.setEnabled(false)
    } else if (message.type === 'failed') {
      console.error(`the cloth worker failed; the kit stays as it is: ${message.message}`)
    }
  }

  /** The worker's cost, published on the page every JOBS step jobs (tools/viewer_shot.py reads it): ms per step and per player and step. */
  private measure(ms: number, players: number): void {
    const s = this.spent
    s.ms += ms; s.steps += Math.max(1, this.sentSteps); s.players += players * Math.max(1, this.sentSteps); s.jobs++
    if (s.jobs < JOBS || typeof document === 'undefined') return
    document.documentElement.dataset.clothStepMs = (s.ms / s.steps).toFixed(2)
    document.documentElement.dataset.clothPlayerMs = s.players ? (s.ms / s.players).toFixed(2) : ''
    this.spent = { ms: 0, steps: 0, players: 0, jobs: 0 }
  }

  dispose(): void {
    for (const p of this.players.values()) p.dispose()
    this.players.clear()
    this.port.terminate()
    if (typeof document !== 'undefined') { delete document.documentElement.dataset.clothStepMs; delete document.documentElement.dataset.clothPlayerMs }
  }
}

/** The cloth of a viewer page: in a worker where the browser has them, otherwise (or when the worker cannot start) in the page's thread. */
export async function createPageCloth(): Promise<ClothScenes> {
  if (typeof Worker === 'undefined') return ClothScene.create()
  try {
    const worker = new Worker(new URL('./cloth-worker.ts', import.meta.url), { type: 'module' })
    return await WorkerClothScene.create(worker as unknown as WorkerPort)
  } catch (cause) {
    console.error('the cloth worker could not start; the cloth runs in the page', cause)
    return ClothScene.create()
  }
}
