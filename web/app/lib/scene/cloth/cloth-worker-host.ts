// The cloth worker's side of the messages (025 US3, research R5): the players' cloth (cloth-core.ts) in a ClothWorld of the worker.
// The page sends the cloth meshes once, the players, their switch, and for each step the players' skinning matrices; the worker answers
// each step with every stepped player's state (offsets and the change of the normals at the last two steps) in a buffer it hands over
// (transferred, not copied), and the page hands its old buffer back with the next step. Kept apart from the worker's entry so that Node
// tests can run it.
import { ClothCore, stateViews } from './cloth-core'
import type { GarmentState } from './cloth-core'
import { RATE } from './cloth-time'
import { ClothWorld } from './cloth-world'
import type { ClothMesh } from './cloth-world'

export interface StepEntry {
  player: number
  /** Skinning matrices of this step (16 floats per bone, rest space → world). */
  matrices: Float32Array
  /** Place the cloth on the skinned kit (a reset) instead of letting it follow. */
  place: boolean
  /** A buffer of the player's to write the state into (handed back by the page), or null. */
  buffer: Float32Array | null
}

export type ToWorker =
  | { type: 'mesh', id: number, mesh: ClothMesh }
  | { type: 'add', player: number, meshes: number[] }
  | { type: 'enable', player: number, on: boolean }
  | { type: 'remove', player: number }
  | { type: 'step', steps: number, players: StepEntry[] }

export type FromWorker =
  | { type: 'ready' }
  | { type: 'failed', message: string }
  /** `ms`: the time the step job took in the worker. */
  | { type: 'stepped', players: Array<{ player: number, buffer: Float32Array }>, ms: number }
  | { type: 'error', player: number, message: string }

interface Player {
  core: ClothCore
  /** The state as the core keeps it between steps; copied out into the buffer that goes to the page. */
  own: Float32Array
}

const sizeOf = (meshes: readonly ClothMesh[]) => meshes.reduce((n, m) => n + 12 * (m.positions.length / 3), 0)

function views(buffer: Float32Array, meshes: readonly ClothMesh[]): GarmentState[] {
  let at = 0
  return meshes.map((m) => {
    const count = m.positions.length / 3, view = stateViews(buffer, at, count)
    at += 12 * count
    return view
  })
}

/** The handler of the page's messages; `post` sends an answer with the buffers to transfer. */
export function workerHost(post: (message: FromWorker, transfer: Transferable[]) => void, create: () => Promise<ClothWorld> = ClothWorld.create): (message: ToWorker) => void {
  const meshes = new Map<number, ClothMesh>(), players = new Map<number, Player>()
  const message = (cause: unknown) => (cause instanceof Error ? cause.message : String(cause))
  let world: ClothWorld | null = null
  // every message waits for the world and runs in the order sent; without a world (the engine did not load) they do nothing
  let chain: Promise<unknown> = create().then((made) => { world = made; post({ type: 'ready' }, []) },
    (cause) => post({ type: 'failed', message: message(cause) }, []))
  const run = (m: ToWorker) => {
    const w = world
    if (!w) return
    if (m.type === 'mesh') meshes.set(m.id, m.mesh)
    else if (m.type === 'add') {
      const list = m.meshes.map((id) => meshes.get(id)!), own = new Float32Array(sizeOf(list))
      players.set(m.player, { core: new ClothCore(w, list, views(own, list)), own })
    } else if (m.type === 'enable') {
      const p = players.get(m.player)
      if (!p) return
      try {
        p.core.setEnabled(m.on)
        if (m.on) p.own.fill(0)
      } catch (cause) {
        post({ type: 'error', player: m.player, message: message(cause) }, [])
      }
    } else if (m.type === 'remove') {
      players.get(m.player)?.core.setEnabled(false)
      players.delete(m.player)
    } else {
      const began = performance.now(), moving: Array<[Player, StepEntry]> = []
      for (const entry of m.players) {
        const p = players.get(entry.player)
        if (!p?.core.on) continue
        p.core.skin(entry.matrices, entry.place)
        moving.push([p, entry])
      }
      for (let s = 0; s < m.steps; s++) {
        w.step(1 / RATE)
        for (const [p, entry] of moving) p.core.collect(entry.place)
      }
      if (m.steps === 0) for (const [p] of moving) p.core.collect(true)
      const out = moving.map(([p, entry]) => {
        const buffer = entry.buffer?.length === p.own.length ? entry.buffer : new Float32Array(p.own.length)
        buffer.set(p.own)
        return { player: entry.player, buffer }
      })
      post({ type: 'stepped', players: out, ms: performance.now() - began }, out.map((o) => o.buffer.buffer))
    }
  }
  return (m) => {
    chain = chain.then(() => {
      try { run(m) } catch (cause) { post({ type: 'failed', message: message(cause) }, []) }
    })
  }
}
