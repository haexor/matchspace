// The cloth of a page with the engine in a worker (025 US3, T036, research R5). The page keeps the clock, the players' poses and what is
// shown (cloth-player.ts); the steps run in the worker (cloth-worker-host.ts). One step job is out at a time: the page sends the poses of
// the frame and goes on drawing with the state it has; the answer comes a frame or two later and is shown from then on. Steps due while
// a job is out are added to the next one (at most MAX_STEPS, as in the page's thread), so a worker that cannot keep up slows the cloth down
// instead of piling up work; the driver keeps it from that by simulating only as many players as the measured cost fits (cloth-budget.ts).
import { WORKER_STEP_MS, smoothed } from './cloth-budget'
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
  private failed = false
  private busy = false
  /** Player generation captured by the outstanding job; old activations must not replace the displayed state. */
  private inFlight = new Map<number, number>()
  private due = { steps: 0, reset: false }
  /** Interpolation progress for the latest received state; unlike the page clock, this never wraps before a new buffer arrives. */
  private interpolation = 1
  /** The worker's time per step job and the steps and players in them, and the steps due and dropped, summed until published. */
  private spent = { ms: 0, steps: 0, players: 0, jobs: 0, due: 0, dropped: 0 }
  private cost: number | null = null
  readonly stepBudget = WORKER_STEP_MS
  onFailed?: (cause: unknown) => void
  private sentSteps = 0

  private constructor(private readonly port: WorkerPort) {
    port.onmessage = (event) => this.receive(event.data)
    port.onerror = (event) => this.failScene(`the cloth worker stopped: ${String(event)}`)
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
    if (this.failed) return
    this.enabled = on
    for (const p of this.players.values()) p.setEnabled(on)
    if (on) this.clock.pendingReset = true
  }

  get on(): boolean {
    return this.enabled
  }

  advance(time: number, playing = true): number {
    const began = performance.now()
    const previous = this.clock.last
    const { steps, reset } = advance(this.clock, time, playing)
    if (reset) {
      for (const p of this.players.values()) p.reset()
      this.interpolation = 0
      this.due = { steps: 0, reset: true }
    } else {
      this.spent.due += steps
      this.spent.dropped += Math.max(0, this.due.steps + steps - MAX_STEPS)
      this.due = { steps: Math.min(MAX_STEPS, this.due.steps + steps), reset: this.due.reset }
      if (previous !== null && time >= previous) this.interpolation = Math.min(1, this.interpolation + (time - previous) * RATE)
    }
    if (!this.failed && !this.busy) this.send()
    for (const p of this.players.values()) p.read(this.interpolation)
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
    this.busy = true
    this.sentSteps = steps
    this.inFlight = new Map(entries.map(({ player }) => [player, this.players.get(player)!.generation]))
    try {
      this.port.postMessage({ type: 'step', steps, players: entries }, transfer)
    } catch (cause) {
      this.failScene(`the cloth worker could not accept a step: ${String(cause)}`)
    }
  }

  private receive(message: FromWorker): void {
    if (message.type === 'stepped') {
      for (const { player, buffer } of message.players) {
        const p = this.players.get(player)
        if (!p) continue
        if (p.on && this.inFlight.get(player) === p.generation) this.spare.set(player, p.swapBuffer(buffer))
        else this.spare.set(player, buffer)
      }
      this.busy = false
      this.inFlight.clear()
      this.interpolation = this.clock.carry * RATE
      this.measure(message.ms, message.players.length)
    } else if (message.type === 'error') {
      console.error(`the cloth of a player could not be made; its kit stays bound: ${message.message}`)
      this.players.get(message.player)?.fail(true)
    } else if (message.type === 'failed') {
      this.failScene(`the cloth worker failed; the kit stays bound: ${message.message}`)
    }
  }

  /** A step may have partly advanced the world, so this scene cannot safely resume in the same worker. */
  private failScene(reason: string): void {
    if (this.failed) return
    console.error(reason)
    this.failed = true
    this.enabled = false
    this.busy = false
    this.inFlight.clear()
    this.due = { steps: 0, reset: false }
    this.spare.clear()
    this.port.terminate()
    for (const p of this.players.values()) p.fail(false)
    this.onFailed?.(new Error(reason))
  }

  stepCost(): number | null {
    return this.cost
  }

  /**
   * The worker's cost: smoothed for the driver after every job with steps, and published on the page every JOBS step jobs
   * (for measuring in a browser): ms per step, ms per player and step, and the share of the steps due that were dropped (%).
   */
  private measure(ms: number, players: number): void {
    const s = this.spent
    if (this.sentSteps > 0 && players > 0) this.cost = smoothed(this.cost, ms / (this.sentSteps * players))
    s.ms += ms; s.steps += Math.max(1, this.sentSteps); s.players += players * Math.max(1, this.sentSteps); s.jobs++
    if (s.jobs < JOBS || typeof document === 'undefined') return
    const html = document.documentElement.dataset
    html.clothStepMs = (s.ms / s.steps).toFixed(2)
    html.clothPlayerMs = s.players ? (s.ms / s.players).toFixed(2) : ''
    html.clothDropped = s.due ? (100 * s.dropped / s.due).toFixed(1) : '0'
    this.spent = { ms: 0, steps: 0, players: 0, jobs: 0, due: 0, dropped: 0 }
  }

  dispose(): void {
    for (const p of this.players.values()) p.dispose()
    this.players.clear()
    this.port.terminate()
    if (typeof document === 'undefined') return
    const html = document.documentElement.dataset
    delete html.clothStepMs; delete html.clothPlayerMs; delete html.clothDropped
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
