// The engine side of one player's cloth (025): its garments' soft bodies in a ClothWorld, and what a step leaves of them for the screen.
// At each step the cloth is skinned with the pose, the world steps, and per cloth point the offset of the simulated point from its skinned
// place is taken, smoothed over the cloth mesh (cloth-smooth.ts), kept outside the skinned surface (cloth-guard.ts), and the change of the
// normals it makes is computed. It has no three.js and runs in the page (the report, the tests) and in the cloth worker (US3).
import { clothNormals } from './cloth-binding'
import { keepOutside, surfaceGuard } from './cloth-guard'
import type { SurfaceGuard } from './cloth-guard'
import { neighboursOf, smoothOffsets } from './cloth-smooth'
import type { Neighbours } from './cloth-smooth'
import { simulatedPart, skinPoints } from './cloth-world'
import type { ClothBody, ClothMesh, ClothWorld, SimulatedPart } from './cloth-world'

/** Passes of smoothing the cloth's offset over the cloth mesh (cloth-smooth.ts): a buckle one or two edges wide goes, the swing stays. */
const SMOOTH = 6

/** What the steps leave of one garment, three floats per cloth point: the offset from the skinned place and the change of the normal, at
 *  the last step and at the one before (the screen blends between them). */
export interface GarmentState {
  offset: Float32Array
  previous: Float32Array
  turn: Float32Array
  previousTurn: Float32Array
}

/** Floats of the state of a garment with `count` cloth points (the four arrays of GarmentState, one after the other). */
export const stateFloats = (count: number): number => 12 * count

/** The four arrays of a garment's state as views into `buffer` at `at` (floats). */
export function stateViews(buffer: Float32Array, at: number, count: number): GarmentState {
  const view = (k: number) => buffer.subarray(at + 3 * count * k, at + 3 * count * (k + 1))
  return { offset: view(0), previous: view(1), turn: view(2), previousTurn: view(3) }
}

/** A cloth mesh has cloth to simulate when it has moving points; a garment without them stays bound. */
export const hasCloth = (mesh: ClothMesh): boolean => simulatedPart(mesh).mesh.positions.length > 0

interface Prepared {
  part: SimulatedPart
  neighbours: Neighbours
  /** The points that may move (maximum distance above 0): only they are smoothed, the held ones keep their place. */
  free: Uint32Array
  guard: SurfaceGuard
}

const prepared = new WeakMap<ClothMesh, Prepared>()
function prepare(mesh: ClothMesh): Prepared {
  let p = prepared.get(mesh)
  if (!p) {
    const count = mesh.positions.length / 3
    p = { part: simulatedPart(mesh), neighbours: neighboursOf(mesh.indices, count), guard: surfaceGuard(mesh),
      free: Uint32Array.from({ length: count }, (_, v) => v).filter((v) => mesh.maxDistance[v]! > 0) }
    prepared.set(mesh, p)
  }
  return p
}

interface Garment extends Prepared {
  mesh: ClothMesh
  body: ClothBody | null
  state: GarmentState
  /** The simulated points as the engine gives them, every point skinned with the pose, and scratch. */
  simulated: Float32Array
  skinned: Float32Array
  points: Float32Array
  normals: Float32Array
  skinnedNormals: Float32Array
  scratch: Float32Array
}

export class ClothCore {
  readonly garments: readonly Garment[]
  /** 0, 1, 2, … for skinning every point of a garment. */
  private readonly all: Uint32Array
  private enabled = false

  /** `meshes`: the garments' cloth meshes (those with cloth, hasCloth); `states`: where their state goes (stateViews). */
  constructor(private readonly world: ClothWorld, meshes: readonly ClothMesh[], states: readonly GarmentState[]) {
    this.garments = meshes.map((mesh, k) => {
      const count = mesh.positions.length / 3, floats = () => new Float32Array(3 * count)
      return { ...prepare(mesh), mesh, body: null, state: states[k]!, simulated: new Float32Array(0), skinned: floats(), points: floats(),
        normals: floats(), skinnedNormals: floats(), scratch: floats() }
    })
    this.all = Uint32Array.from({ length: Math.max(0, ...meshes.map((m) => m.positions.length / 3)) }, (_, v) => v)
  }

  get on(): boolean {
    return this.enabled
  }

  /** Makes the soft bodies (placed at the next skin) or removes them. */
  setEnabled(on: boolean): void {
    if (on === this.enabled) return
    if (on) {
      const made: Array<[Garment, ClothBody]> = []
      try {
        for (const g of this.garments) made.push([g, this.world.addCloth(g.part.mesh)])
      } catch (cause) {
        for (const [, body] of made) body.remove()
        throw cause
      }
      for (const [g, body] of made) {
        g.body = body
        g.simulated = new Float32Array(g.part.mesh.positions.length)
      }
    } else {
      for (const g of this.garments) {
        g.body?.remove()
        g.body = null
      }
    }
    this.enabled = on
  }

  /** Points the garments' state elsewhere (the worker hands a new buffer with every step). */
  setStates(states: readonly GarmentState[]): void {
    this.garments.forEach((g, k) => { g.state = states[k]! })
  }

  /** The pose of this step (16 floats per joint, rest space → world): every point is skinned; the bodies follow it when the world steps,
   *  or are placed on it (`place`). */
  skin(matrices: Float32Array, place: boolean): void {
    if (!this.enabled) return
    for (const g of this.garments) {
      skinPoints(g.mesh, matrices, this.all.subarray(0, g.skinned.length / 3), g.skinned)
      g.body?.skin(matrices, place)
    }
  }

  /** After the world stepped, or after placing (`placed`: the state before is the same, there is nothing to blend from). */
  collect(placed: boolean): void {
    if (!this.enabled) return
    for (const g of this.garments) {
      if (!g.body) continue
      const s = g.state
      g.body.points(g.simulated)
      s.previous.set(s.offset)
      s.previousTurn.set(s.turn)
      g.part.map.forEach((v, k) => {
        for (let c = 0; c < 3; c++) s.offset[3 * v + c] = g.simulated[3 * k + c]! - g.skinned[3 * v + c]!
      })
      smoothOffsets(s.offset, g.neighbours, g.free, SMOOTH, g.scratch)
      keepOutside(g.guard, g.mesh.indices, g.skinned, s.offset)
      for (let i = 0; i < g.points.length; i++) g.points[i] = g.skinned[i]! + s.offset[i]!
      clothNormals(g.points, g.mesh.indices, g.normals)
      clothNormals(g.skinned, g.mesh.indices, g.skinnedNormals)
      for (let i = 0; i < s.turn.length; i++) s.turn[i] = g.normals[i]! - g.skinnedNormals[i]!
      if (placed) { s.previous.set(s.offset); s.previousTurn.set(s.turn) }
    }
  }
}
