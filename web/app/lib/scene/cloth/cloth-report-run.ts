// The cloth report over a scene (025 US1, contracts/cloth-report.md): every frame, every player with a pose, the kit as shown against the
// bound (skinned) kit, per region. `window.__clothReport` with `check=1`; tools/viewer_shot.py --cloth-report runs it with cloth off and on.
// Figures are built as the scene builds them (as figure-check.ts does) and posed frame by frame by the same runner (figure-frames.ts).
import * as THREE from 'three'
import type { AvatarFactory, Looks } from '~/composables/useSceneAssets'
import type { Track } from '../track'
import { runFrames } from '../figure-frames'
import { REGION, REGION_NAMES, motionEvents, percentile, regionReport, regionsOf, stretchDelta } from './cloth-report'
import type { RegionName, RegionReport } from './cloth-report'

/** Points and edges measured per region of a garment (an even sample: the report needs the distribution, not every vertex). */
const SAMPLE_POINTS = 200
const SAMPLE_EDGES = 300
/** Stretch over the bound kit's beyond this counts against the limit (spec FR-005: 5 percentage points). */
const STRETCH_LIMIT = 0.05
const GARMENTS = { Garment_shirt: 'shirt', Garment_shirtLong: 'shirtLong', Garment_shorts: 'shorts' } as const

/** Reads the shown positions (world) of some vertices of a garment into `out` (three floats per listed vertex). */
export type ShownReader = (mesh: THREE.SkinnedMesh, vertices: ArrayLike<number>, out: Float32Array) => void

/** What the cloth adds to a figure: where its garments are shown. Without one (cloth off), the kit is shown bound. */
export interface ClothView {
  /** Prepares a figure; returns how to read its shown garment positions, or null when it shows the bound kit. */
  attach: (root: THREE.Object3D) => ShownReader | null
  /** Every figure of the frame is posed for the scene time (s), `posed` are those with a pose: advances their cloth together; returns
   *  the time it took (ms). */
  advance: (time: number, posed: readonly THREE.Object3D[]) => number
  /** Share of the figure's frames in which its cloth was simulated (rather than bound). */
  simulated: (root: THREE.Object3D) => number
  /** Maximum distance of the listed vertices of a garment (m), null when unknown. */
  maxDistance: (mesh: THREE.SkinnedMesh, vertices: Int32Array) => Float32Array | null
}

interface Part {
  region: RegionName
  vertices: Int32Array
  edges: Int32Array
  rest: Float32Array
  bound: Float32Array
  shown: Float32Array
  max: Float32Array | null
  /** Per scene frame; holes mark frames for which this player had no loaded pose. */
  series: Array<number | undefined>
  distances: number[]
  stretch: number[]
}

interface Figure {
  id: string
  preset: string | null
  root: THREE.Object3D
  dispose: () => void
  parts: Array<{ mesh: THREE.SkinnedMesh, read: ShownReader | null, list: Part[] }>
  path: Array<{ x: number, z: number } | undefined>
}

export interface PlayerClothReport {
  id: string
  preset: string | null
  simulated: number
  /** Frames actually measured by the cloth report. */
  frames: number
  /** Pose data was incomplete or this player had no measurable frame. */
  incomplete: boolean
  regions: Partial<Record<RegionName, RegionReport>>
}

export interface ClothReportResult {
  frames: number
  failedChunks: number[]
  players: PlayerClothReport[]
  limits: { beyondMaxDistance: number, stretchOverLimit: number, missingGarments: number }
  cost: { stepMs: { p50: number, p95: number }, perPlayerMs: number }
  seconds: number
}

const p = new THREE.Vector3()

/** An even sample of at most `count` of the given indices. */
function sample(indices: number[], count: number): Int32Array {
  if (indices.length <= count) return Int32Array.from(indices)
  return Int32Array.from({ length: count }, (_, k) => indices[Math.floor((k * indices.length) / count)]!)
}

function restPositions(mesh: THREE.SkinnedMesh): Float32Array {
  const a = mesh.geometry.getAttribute('position'), out = new Float32Array(a.count * 3)
  for (let i = 0; i < a.count; i++) {
    p.fromBufferAttribute(a, i).applyMatrix4(mesh.bindMatrix)
    out[3 * i] = p.x; out[3 * i + 1] = p.y; out[3 * i + 2] = p.z
  }
  return out
}

/** The measured parts of a garment: per region, sampled vertices and the triangle edges between them (local indices). */
function partsOf(mesh: THREE.SkinnedMesh, garment: 'shirt' | 'shirtLong' | 'shorts', view: ClothView): Part[] {
  const rest = restPositions(mesh), regions = regionsOf(garment, rest)
  const index = mesh.geometry.index?.array ?? Uint32Array.from({ length: rest.length / 3 }, (_, i) => i)
  return REGION_NAMES.flatMap((region): Part[] => {
    const code = REGION[region], all: number[] = []
    regions.forEach((r, v) => { if (r === code) all.push(v) })
    if (!all.length) return []
    const vertices = sample(all, SAMPLE_POINTS), local = new Map<number, number>()
    // edges of triangles wholly in the region, sampled; their ends are added to the measured vertices
    const pairs: number[] = []
    for (let t = 0; t < index.length; t += 3) {
      const tri = [index[t]!, index[t + 1]!, index[t + 2]!]
      if (tri.every((v) => regions[v] === code)) pairs.push(tri[0]!, tri[1]!)
    }
    const picked = sample(Array.from({ length: pairs.length / 2 }, (_, e) => e), SAMPLE_EDGES)
    const ends = new Set<number>(vertices)
    for (const e of picked) { ends.add(pairs[2 * e]!); ends.add(pairs[2 * e + 1]!) }
    const all2 = Int32Array.from([...ends]); all2.forEach((v, k) => local.set(v, k))
    const edges = Int32Array.from([...picked].flatMap((e) => [local.get(pairs[2 * e]!)!, local.get(pairs[2 * e + 1]!)!]))
    const restPart = new Float32Array(all2.length * 3)
    all2.forEach((v, k) => restPart.set(rest.subarray(3 * v, 3 * v + 3), 3 * k))
    return [{ region, vertices: all2, edges, rest: restPart, bound: new Float32Array(restPart.length), shown: new Float32Array(restPart.length),
      max: view.maxDistance(mesh, all2), series: [], distances: [], stretch: [] }]
  })
}

/** Measures one figure in its current pose and cloth state; returns the counts against the limits. */
function measure(figure: Figure, limits: ClothReportResult['limits'], frameIndex: number): void {
  for (const { mesh, read, list } of figure.parts) {
    if (!mesh.visible) limits.missingGarments++
    for (const part of list) {
      part.vertices.forEach((v, k) => {
        mesh.getVertexPosition(v, p).applyMatrix4(mesh.matrixWorld)
        part.bound[3 * k] = p.x; part.bound[3 * k + 1] = p.y; part.bound[3 * k + 2] = p.z
      })
      if (read) read(mesh, part.vertices, part.shown); else part.shown.set(part.bound)
      const frame: number[] = []
      for (let k = 0; k < part.vertices.length; k++) {
        const d = Math.hypot(part.shown[3 * k]! - part.bound[3 * k]!, part.shown[3 * k + 1]! - part.bound[3 * k + 1]!, part.shown[3 * k + 2]! - part.bound[3 * k + 2]!)
        frame.push(d)
        part.distances.push(d)
        if (part.max && d > part.max[k]! + 0.006) limits.beyondMaxDistance++
      }
      part.series[frameIndex] = percentile(frame, 0.95)
      const stretch = stretchDelta(part.rest, part.bound, part.shown, part.edges)
      part.stretch.push(...stretch)
      limits.stretchOverLimit += stretch.filter((s) => s > STRETCH_LIMIT).length
    }
  }
}

/** The bound kit: what the viewer shows with cloth off. */
export const BOUND_VIEW: ClothView = { attach: () => null, advance: () => 0, simulated: () => 0, maxDistance: () => null }

/**
 * Runs the report over the scene, every frame. `factory` and `looks` are the page's (useSceneAssets), so each figure is built as the viewer
 * builds it; the figures are disposed afterwards. `view` is the cloth (BOUND_VIEW for cloth off).
 */
export async function clothReport(track: Track, looks: Looks, factory: AvatarFactory, view: ClothView = BOUND_VIEW): Promise<ClothReportResult> {
  const began = performance.now(), fps = track.meta.fps
  const figures: Figure[] = [], subjects: Array<{ entity: number, slot: number, setPose: (P: readonly THREE.Vector3[], J: Record<string, number>) => void }> = []
  const limits = { beyondMaxDistance: 0, stretchOverLimit: 0, missingGarments: 0 }
  const steps: number[] = []
  try {
    for (const [i, entity] of track.entities.entries()) {
      const slot = track.playerSlots.get(i)
      if (entity.kind !== 'player' || slot === undefined) continue
      const avatar = looks.avatarFor(entity, factory)
      avatar.root.updateMatrixWorld(true)
      const read = view.attach(avatar.root)
      const parts: Figure['parts'] = []
      avatar.root.traverse((o: THREE.Object3D) => {
        const garment = GARMENTS[o.name as keyof typeof GARMENTS]
        if (garment && (o as THREE.SkinnedMesh).isSkinnedMesh && o.visible) parts.push({ mesh: o as THREE.SkinnedMesh, read, list: partsOf(o as THREE.SkinnedMesh, garment, view) })
      })
      figures.push({ id: entity.id, preset: (avatar.root.userData.preset as string | undefined) ?? null, root: avatar.root, dispose: avatar.dispose, parts, path: [] })
      subjects.push({ entity: i, slot, setPose: avatar.setPose })
    }
    const joints = track.joints.map(() => new THREE.Vector3()), ground = new THREE.Vector3()
    const posed: number[] = []
    const run = await runFrames(track, subjects, 1, joints, ground, (k, f) => {
      const figure = figures[k]!
      figure.root.updateMatrixWorld(true)
      figure.path[f] = { x: ground.x, z: ground.z }
      posed.push(k)
    }, () => new Promise((resolve) => setTimeout(resolve)), (f) => {
      // all figures of the frame are posed: the cloth steps them together, then each is measured
      steps.push(view.advance(f / fps, posed.map((k) => figures[k]!.root)))
      for (const k of posed) measure(figures[k]!, limits, f)
      posed.length = 0
    })
    const players = figures.map((figure, index): PlayerClothReport => {
      const frames = run.figures[index]!
      const path = figure.path
      const events = motionEvents(path, fps), regions: PlayerClothReport['regions'] = {}
      for (const name of REGION_NAMES) {
        const list = figure.parts.flatMap((g) => g.list.filter((part) => part.region === name))
        if (!list.length) continue
        const series = Array.from({ length: track.frames }, (_, f) => {
          const observed = list.flatMap((part) => part.series[f] === undefined ? [] : [part.series[f]!])
          return observed.length ? Math.max(...observed) : undefined
        })
        regions[name] = regionReport(series, list.flatMap((part) => part.distances), list.flatMap((part) => part.stretch), events, fps)
      }
      return { id: figure.id, preset: figure.preset, simulated: view.simulated(figure.root), frames: frames.checked,
        incomplete: frames.fitUncertain || frames.unloaded > 0 || frames.checked === 0, regions }
    })
    const simulated = Math.max(1e-9, players.reduce((s, pl) => s + pl.simulated, 0))
    return {
      frames: track.frames, failedChunks: run.failedChunks, players, limits,
      cost: { stepMs: { p50: percentile(steps, 0.5), p95: percentile(steps, 0.95) }, perPlayerMs: percentile(steps, 0.5) / simulated },
      seconds: (performance.now() - began) / 1000,
    }
  } finally {
    for (const figure of figures) figure.dispose()
  }
}

export interface ClothCheckedReport extends ClothReportResult {
  /** The garment check (figure-check.ts) at its own step, merged per player. */
  checkStep: number
  checks: Record<string, { frames: number, incomplete: boolean, shortsInShirt: { frames: number, deepest: number } | null,
    bodyThrough: { frames: number, deepest: number, garments: Record<string, number> } }>
}

/** A fresh cloth view for one run (`cloth` off: the bound kit). */
async function viewFor(cloth: boolean): Promise<ClothView & { dispose?: () => void }> {
  if (!cloth) return BOUND_VIEW
  const { clothView } = await import('./cloth-view')
  return clothView()
}

/** The cloth report plus the garment check, per player (contracts/cloth-report.md); `cloth`: run with the cloth on (the figures carry it). */
export async function clothReportChecked(track: Track, looks: Looks, factory: AvatarFactory, cloth = false, checkStep = 5): Promise<ClothCheckedReport> {
  const { figureCheck } = await import('../figure-check')
  const reportView = await viewFor(cloth)
  let report: ClothReportResult
  try { report = await clothReport(track, looks, factory, reportView) } finally { reportView.dispose?.() }
  const checkView = await viewFor(cloth)
  let check: Awaited<ReturnType<typeof figureCheck>>
  try { check = await figureCheck(track, looks, factory, checkStep, cloth ? checkView : undefined) } finally { checkView.dispose?.() }
  const checks: ClothCheckedReport['checks'] = {}
  for (const f of check.figures) {
    checks[f.id] = {
      frames: f.frames,
      incomplete: !!f.incomplete || f.frames === 0,
      shortsInShirt: f.shortsInShirt ? { frames: f.shortsInShirt.violations, deepest: f.shortsInShirt.worst?.depth ?? 0 } : null,
      bodyThrough: { frames: f.violations, deepest: f.worst?.depth ?? 0, garments: { ...f.byGarment } },
    }
  }
  return { ...report, failedChunks: [...new Set([...report.failedChunks, ...check.failedChunks])].sort((a, b) => a - b), checkStep, checks }
}
