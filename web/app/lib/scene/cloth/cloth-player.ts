// One page's cloth (025 T022): the players' garments in one Jolt world, stepped together at a fixed rate with the scene time
// (cloth-time.ts). Per frame, after every pose is set: each player's skinning matrices go to its cloth bodies (placed exactly on the skinned
// place on a reset), the world steps, and how far each cloth point has moved from its skinned place, with the change of its normal, goes
// to the garment's point texture (cloth-material.ts) and to the CPU path of the garment check and the report.
import * as THREE from 'three'
import { clothNormals } from './cloth-binding'
import { keepOutside, surfaceGuard } from './cloth-guard'
import type { SurfaceGuard } from './cloth-guard'
import type { Binding } from './cloth-binding'
import type { ClothUniforms } from './cloth-material'
import { PointTexture } from './cloth-material'
import { RATE, advance, clothClock } from './cloth-time'
import { neighboursOf, smoothOffsets } from './cloth-smooth'
import type { Neighbours } from './cloth-smooth'
import { ClothWorld, simulatedPart, skinPoints } from './cloth-world'
import type { ClothBody, ClothMesh, SimulatedPart } from './cloth-world'

/** A worn garment with its cloth (cloth-figure.ts). */
export interface ClothGarment {
  /** The render garment, its geometry carrying the binding. */
  render: THREE.SkinnedMesh
  /** The garment's cloth mesh in the rest space, and the skeleton that moves it (the figure's bones). */
  mesh: ClothMesh
  skeleton: THREE.Skeleton
  binding: Binding
  uniforms: ClothUniforms
}

/** A figure's cloth: the worn shirt (or long shirt) and the shorts. */
export interface ClothFigure {
  root: THREE.Object3D
  shirt: ClothGarment
  shorts: ClothGarment | null
}

/** The cloth state of one garment of a player (world space, three floats per cloth point). */
interface Live {
  garment: ClothGarment
  body: ClothBody | null
  part: SimulatedPart
  /** The simulated points as the engine gives them. */
  simulated: Float32Array
  /** Every point skinned with this frame's pose. */
  skinned: Float32Array
  /** How far the simulated points were from their skinned place at the last step and at the one before, smoothed (cloth-smooth.ts). */
  offset: Float32Array
  previous: Float32Array
  /** The offset shown in this image (between `previous` and `offset`). */
  shown: Float32Array
  /** How far the normals of the cloth were from the skinned normals at the last step and at the one before, and in this image. */
  turn: Float32Array
  previousTurn: Float32Array
  shownTurn: Float32Array
  /** Scratch: the cloth's points at a step and the normals there. */
  points: Float32Array
  normals: Float32Array
  skinnedNormals: Float32Array
  neighbours: Neighbours
  /** The points that may move (maximum distance above 0): only they are smoothed, the held ones keep their place. */
  free: Uint32Array
  guard: SurfaceGuard
  scratch: Float32Array
  texture: PointTexture
}

/** Passes of smoothing the cloth's offset over the cloth mesh (cloth-smooth.ts): a buckle one or two edges wide goes, the swing stays. */
const SMOOTH = 6

const guards = new WeakMap<ClothMesh, SurfaceGuard>()
const guardOf = (mesh: ClothMesh) => guards.get(mesh) ?? guards.set(mesh, surfaceGuard(mesh)).get(mesh)!

const inverse = new THREE.Matrix4(), product = new THREE.Matrix4(), vertex = new THREE.Vector3()

export class ClothPlayer {
  private readonly live: Live[]
  private readonly matrices: Float32Array
  /** 0, 1, 2, … for skinning every point of a garment. */
  private readonly all: Uint32Array
  /** The bodies were skinned and stepped (or placed) this frame: read their points. */
  private collect = false
  private placed = false
  private pendingReset = true
  private enabled = false
  /** How much of the cloth's offset is shown (0 bound … 1 simulated): the blend of the level of detail (cloth-lod.ts). */
  private level = 1
  private displayedFrames = 0
  private shownFrames = 0
  /** Where the page took the figure's motion over the ground out (the compare page keeps the player in the middle): the cloth moves with
   *  it added, so it still feels the player stop and turn; the offsets do not depend on it. */
  readonly carry = new THREE.Vector3()

  constructor(private readonly world: ClothWorld, readonly figure: ClothFigure) {
    this.live = [figure.shirt, figure.shorts].filter((g): g is ClothGarment => g !== null).map((garment) => {
      const count = garment.mesh.positions.length / 3, floats = () => new Float32Array(3 * count)
      return { garment, body: null, part: simulatedPart(garment.mesh), simulated: new Float32Array(0), skinned: floats(), offset: floats(),
        previous: floats(), shown: floats(), turn: floats(), previousTurn: floats(), shownTurn: floats(), points: floats(), normals: floats(), skinnedNormals: floats(),
        neighbours: neighboursOf(garment.mesh.indices, count), free: Uint32Array.from({ length: count }, (_, v) => v).filter((v) => garment.mesh.maxDistance[v]! > 0),
        guard: guardOf(garment.mesh), scratch: floats(), texture: new PointTexture(count) }
    }).filter((l) => l.part.mesh.positions.length > 0)
    this.all = Uint32Array.from({ length: Math.max(0, ...this.live.map((l) => l.skinned.length / 3)) }, (_, v) => v)
    this.matrices = new Float32Array(16 * figure.shirt.skeleton.bones.length)
    for (const l of this.live) {
      l.garment.uniforms.clothPoints.value = l.texture.texture
      l.garment.uniforms.clothRows.value = l.texture.rows
    }
  }

  /** Cloth on or off for this player. On: the bodies are made and placed on the skinned kit at the next frame; off: the bound kit at once. */
  setEnabled(on: boolean): void {
    if (on === this.enabled) return
    if (on) {
      const made: Array<[Live, ClothBody]> = []
      try {
        for (const l of this.live) made.push([l, this.world.addCloth(l.part.mesh)])
      } catch (cause) {
        for (const [, body] of made) body.remove()
        throw cause
      }
      for (const [l, body] of made) {
        l.body = body
        l.simulated = new Float32Array(l.part.mesh.positions.length)
      }
      this.enabled = true
      this.pendingReset = true
    } else {
      this.enabled = false
      for (const l of this.live) {
        l.body?.remove()
        l.body = null
        l.garment.uniforms.clothLevel.value = 0
      }
    }
  }

  get on(): boolean {
    return this.enabled
  }

  /** The share of the cloth's offset that is shown (cloth-lod.ts). */
  setLevel(level: number): void {
    this.level = Math.min(1, Math.max(0, level))
  }

  /** Places the cloth on the skinned kit at the next frame (the player entered, was filled in or jumped). */
  reset(): void {
    this.pendingReset = true
  }

  /** Skinning matrices of the cloth (rest space → world) from the posed figure. */
  private updateMatrices(): void {
    this.figure.root.updateMatrixWorld(true)
    const { bones, boneInverses } = this.figure.shirt.skeleton
    bones.forEach((bone, j) => {
      product.multiplyMatrices(bone.matrixWorld, boneInverses[j]!)
      product.elements[12]! += this.carry.x; product.elements[13]! += this.carry.y; product.elements[14]! += this.carry.z
      this.matrices.set(product.elements, 16 * j)
    })
  }

  /** Before the world steps: this frame's pose; the bodies follow it when the world steps this frame (`stepping`) or when they are placed
   *  on it (`hard`, as after a seek, or a reset of this player). */
  skin(hard: boolean, stepping: boolean): void {
    this.collect = false
    if (!this.enabled) return
    const place = hard || this.pendingReset
    if (!stepping && !place) return
    this.updateMatrices()
    for (const l of this.live) {
      skinPoints(l.garment.mesh, this.matrices, this.all.subarray(0, l.skinned.length / 3), l.skinned)
      l.body?.skin(this.matrices, place)
    }
    this.pendingReset = false
    this.collect = place || stepping
    this.placed = place
  }

  /**
   * After the world stepped: the offsets to the textures. The world steps at a fixed rate, the page draws at its own (at a quarter speed
   * only every eighth image has a step), so each image shows its own skinned kit plus the cloth's offset from its skinned place, between the
   * last two steps at `alpha` (0…1, the part of a step since the last one). Showing the simulated points themselves had left the free cloth
   * standing between steps while the body moved on, and made it flicker. The change of the normals is taken at the steps and blended the
   * same way: computing it for every image cost more than the step itself (6 ms per image for 20 players).
   */
  read(alpha = 1, collectSample = false): void {
    if (!this.enabled) return
    if (collectSample) {
      if (!this.collect) return
      for (const l of this.live) {
        if (!l.body) continue
        l.body.points(l.simulated)
        l.previous.set(l.offset)
        l.part.map.forEach((v, k) => {
          for (let c = 0; c < 3; c++) l.offset[3 * v + c] = l.simulated[3 * k + c]! - l.skinned[3 * v + c]!
        })
        smoothOffsets(l.offset, l.neighbours, l.free, SMOOTH, l.scratch)
        keepOutside(l.guard, l.garment.mesh.indices, l.skinned, l.offset)
        l.previousTurn.set(l.turn)
        for (let i = 0; i < l.points.length; i++) l.points[i] = l.skinned[i]! + l.offset[i]!
        clothNormals(l.points, l.garment.mesh.indices, l.normals)
        clothNormals(l.skinned, l.garment.mesh.indices, l.skinnedNormals)
        for (let i = 0; i < l.turn.length; i++) l.turn[i] = l.normals[i]! - l.skinnedNormals[i]!
        if (this.placed) { l.previous.set(l.offset); l.previousTurn.set(l.turn) }
      }
      return
    }
    this.shownFrames++
    const t = Math.min(1, Math.max(0, alpha))
    for (const l of this.live) {
      if (!l.body) continue
      for (let i = 0; i < l.shown.length; i++) {
        l.shown[i] = l.previous[i]! + t * (l.offset[i]! - l.previous[i]!)
        l.shownTurn[i] = l.previousTurn[i]! + t * (l.turn[i]! - l.previousTurn[i]!)
      }
      l.texture.write(l.shown, l.shownTurn)
      l.garment.uniforms.clothToLocal.value.copy(inverse.copy(l.garment.render.matrixWorld).invert())
      l.garment.uniforms.clothLevel.value = this.level
    }
    this.collect = false
    if (this.live.some((l) => l.body)) this.displayedFrames++
  }

  /** Share of the shown frames in which the cloth was simulated. */
  simulatedShare(): number {
    return this.shownFrames ? this.displayedFrames / this.shownFrames : 0
  }

  /** The shown positions (world) of some vertices of a garment of this player, as the shader places them: skinned plus the cloth's offset
   *  at its binding. False when the garment has no cloth. */
  shown(mesh: THREE.SkinnedMesh, vertices: ArrayLike<number>, out: Float32Array): boolean {
    const own = this.live.find((l) => l.garment.render === mesh)
    if (!own || !own.body) return false
    const { corners, bary } = own.garment.binding
    for (let k = 0; k < vertices.length; k++) {
      const v = vertices[k]!
      mesh.getVertexPosition(v, vertex).applyMatrix4(mesh.matrixWorld)
      for (let c = 0; c < 3; c++) {
        let d = 0
        for (let j = 0; j < 3; j++) d += bary[3 * v + j]! * own.shown[3 * corners[3 * v + j]! + c]!
        out[3 * k + c] = vertex.getComponent(c) + this.level * d
      }
    }
    return true
  }

  dispose(): void {
    this.setEnabled(false)
    for (const l of this.live) l.texture.dispose()
  }
}

/** The cloth of a page: its world, its players and the clock that turns the scene time into steps. */
export class ClothScene {
  private readonly players = new Set<ClothPlayer>()
  private readonly clock = clothClock()
  private enabled = true

  private constructor(private readonly world: ClothWorld) {}

  static async create(): Promise<ClothScene> {
    return new ClothScene(await ClothWorld.create())
  }

  add(figure: ClothFigure): ClothPlayer {
    const player = new ClothPlayer(this.world, figure)
    player.setEnabled(this.enabled)
    this.players.add(player)
    return player
  }

  remove(player: ClothPlayer): void {
    player.dispose()
    this.players.delete(player)
  }

  /** The cloth switch for every player; switching on places the cloth on the skinned kit at the next frame. */
  setEnabled(on: boolean): void {
    this.enabled = on
    for (const p of this.players) p.setEnabled(on)
    if (on) this.clock.pendingReset = true
  }

  get on(): boolean {
    return this.enabled
  }

  /** Brings the cloth to the scene time (s) once every pose of the frame is set; returns the time it took (ms). */
  advance(time: number, playing = true): number {
    const began = performance.now()
    const { steps, reset } = advance(this.clock, time, playing)
    for (const p of this.players) p.skin(reset, steps > 0)
    for (let s = 0; s < steps; s++) {
      this.world.step(1 / RATE)
      for (const p of this.players) p.read(1, true)
    }
    if (steps === 0) for (const p of this.players) p.read(1, true)
    const alpha = this.clock.carry * RATE // the part of a step since the last one
    for (const p of this.players) p.read(alpha)
    return performance.now() - began
  }

  /** Cloth bodies in the world. */
  bodies(): number {
    return this.world.bodies()
  }

  dispose(): void {
    for (const p of this.players) p.dispose()
    this.players.clear()
    this.world.dispose()
  }
}
