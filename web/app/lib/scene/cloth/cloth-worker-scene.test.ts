import { describe, expect, it, vi } from 'vitest'
import { figure } from './cloth-fixture'
import { ClothScene } from './cloth-player'
import { MAX_STEPS, RATE } from './cloth-time'
import { workerHost } from './cloth-worker-host'
import type { FromWorker, ToWorker } from './cloth-worker-host'
import { WorkerClothScene } from './cloth-worker-scene'
import type { WorkerPort } from './cloth-worker-scene'

// 025 T036: the cloth in a worker, with the worker's side run in Node behind a stand-in port. Messages are cloned as a browser clones them
// (structuredClone, with the listed buffers transferred), and arrive later, as a worker's do.

const later = () => new Promise((resolve) => setTimeout(resolve, 0))

function port(create?: () => Promise<never>): WorkerPort & { sent: ToWorker[] } {
  const p: WorkerPort & { sent: ToWorker[] } = {
    sent: [],
    onmessage: null,
    terminate: () => {},
    postMessage(message, transfer = []) {
      p.sent.push(message)
      const copy = structuredClone(message, { transfer })
      setTimeout(() => host(copy), 0)
    },
  }
  const host = workerHost((message: FromWorker, transfer) => {
    const copy = structuredClone(message, { transfer })
    setTimeout(() => p.onmessage?.({ data: copy }), 0)
  }, create)
  return p
}

/** Waits until the worker has answered every step sent. */
async function settle(p: { sent: ToWorker[] }, answered: () => number) {
  for (let k = 0; k < 200 && answered() < p.sent.filter((m) => m.type === 'step').length; k++) await later()
}

describe('the cloth in a worker', () => {
  it('leaves the same state as the cloth in the page\'s thread', async () => {
    const own = port()
    const worker = await WorkerClothScene.create(own), here = await ClothScene.create()
    let answers = 0
    const receive = own.onmessage!
    own.onmessage = (event) => { if (event.data.type === 'stepped') answers++; receive(event) }
    const a = figure(), b = figure()
    const inWorker = worker.add(a.figure), inPage = here.add(b.figure)
    let time = 0
    for (let k = 0; k < 40; k++, time += 1 / RATE) {
      const z = k < 25 ? 3 * time : 3 * (24 / RATE)                      // walks, then stops: the hem swings
      a.figure.root.position.z = z
      b.figure.root.position.z = z
      worker.advance(time)
      here.advance(time)
      await settle(own, () => answers)                                   // one job at a time: each frame's steps arrive before the next
    }
    const offset = (s: readonly { offset: Float32Array }[]) => Array.from(s[0]!.offset)
    const fromWorker = offset(inWorker.state), fromPage = offset(inPage.state)
    expect(Math.max(...fromPage.map(Math.abs))).toBeGreaterThan(0.001)     // the cloth moved
    expect(Math.max(...fromWorker.map((v, i) => Math.abs(v - fromPage[i]!)))).toBeLessThan(1e-6)
    worker.dispose()
    here.dispose()
  })

  it('sends one step job at a time and adds the steps due meanwhile, at most MAX_STEPS', async () => {
    const own = port()
    const worker = await WorkerClothScene.create(own)
    const f = figure()
    worker.add(f.figure)
    worker.advance(0)                                                    // the first frame places the cloth
    const jobs = () => own.sent.filter((m): m is Extract<ToWorker, { type: 'step' }> => m.type === 'step')
    expect(jobs()).toHaveLength(1)
    for (let k = 1; k <= 6; k++) worker.advance(k / RATE)                  // six steps due while the job is out
    expect(jobs()).toHaveLength(1)
    for (let k = 0; k < 20; k++) await later()
    worker.advance(7 / RATE)
    expect(jobs()).toHaveLength(2)
    expect(jobs()[1]!.steps).toBe(MAX_STEPS)
    expect(worker.stepCost()).toBeNull()                                 // the first job only placed the cloth
    for (let k = 0; k < 20; k++) await later()
    expect(worker.stepCost()).toBeGreaterThan(0)                         // ms per player and step of the second
    worker.dispose()
  })

  it('says once when the worker fails after its start', async () => {
    const own = port()
    const worker = await WorkerClothScene.create(own)
    const failures: unknown[] = []
    worker.onFailed = (cause) => failures.push(cause)
    const log = vi.spyOn(console, 'error').mockImplementation(() => {})
    own.onerror!('out of memory')
    own.onerror!('again')
    expect(failures).toHaveLength(1)
    expect(String(failures[0])).toContain('out of memory')
    expect(worker.on).toBe(false)
    log.mockRestore()
  })

  it('rejects when the worker cannot load the engine', async () => {
    await expect(WorkerClothScene.create(port(() => Promise.reject(new Error('no engine'))))).rejects.toThrow(/no engine/)
  })
})
