// One page's cloth (025 T022): the players' garments stepped together at a fixed rate with the scene time (cloth-time.ts). Per frame,
// after every pose is set, each player's skinning matrices go to the engine side (cloth-core.ts), which steps the cloth and leaves per
// cloth point its offset from the skinned place and the change of its normal; here they go to the garment's point texture
// (cloth-material.ts) and to the CPU path of the garment check and the report. ClothScene runs the engine side in the page's thread (the
// report, the tests); the match viewer runs it in a worker (cloth-worker-scene.ts, US3).
import * as THREE from 'three'
import type { Binding } from './cloth-binding'
import { ClothCore, hasCloth, stateFloats, stateViews } from './cloth-core'
import type { GarmentState } from './cloth-core'
import type { ClothUniforms } from './cloth-material'
import { PointTexture } from './cloth-material'
import { PAGE_STEP_MS, smoothed } from './cloth-budget'
import { RATE, advance, clothClock } from './cloth-time'
import { ClothWorld } from './cloth-world'
import type { ClothMesh } from './cloth-world'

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

/** The cloth of a page as the driver uses it (cloth-driver.ts): in the page's thread (ClothScene) or in a worker. */
export interface ClothScenes {
  add: (figure: ClothFigure) => ClothPlayer
  remove: (player: ClothPlayer) => void
  setEnabled: (on: boolean) => void
  readonly on: boolean
  /** Brings the cloth to the scene time (s) once every pose of the frame is set; returns the time it took on this thread (ms). */
  advance: (time: number, playing?: boolean) => number
  /** The cost measured, smoothed: ms per simulated player and step (null before the first step); and the ms a step may take. */
  stepCost: () => number | null
  readonly stepBudget: number
  /** Called once when the cloth fails after its start and every kit goes back to the body. */
  onFailed?: (cause: unknown) => void
  dispose: () => void
}

/** The garments of a figure that have cloth to simulate; the others stay bound. */
export const clothGarments = (figure: ClothFigure): ClothGarment[] =>
  [figure.shirt, figure.shorts].filter((g): g is ClothGarment => g !== null && hasCloth(g.mesh))

const inverse = new THREE.Matrix4(), product = new THREE.Matrix4(), vertex = new THREE.Vector3()

/** The screen side of a player's cloth: the pose that goes to the engine, the state that comes back, and what is shown of it. */
export class ClothPlayer {
  readonly garments: readonly ClothGarment[]
  /** The state of the garments (cloth-core.ts), all in one buffer: the worker hands a new one with every step. */
  private buffer: Float32Array
  private states: GarmentState[]
  /** Per garment: the offset and the change of the normals shown in this image, and its point texture. */
  private readonly display: Array<{ offset: Float32Array, turn: Float32Array, texture: PointTexture }>
  private readonly matrices: Float32Array
  private pendingReset = true
  private enabled = false
  private failed = false
  private retryable = false
  private activation = 0
  /** How much of the cloth's offset is shown (0 bound … 1 simulated): the blend of the level of detail (cloth-lod.ts). */
  private level = 1
  private displayedFrames = 0
  private shownFrames = 0
  /** Where the page took the figure's motion over the ground out (the compare page keeps the player in the middle): the cloth moves with
   *  it added, so it still feels the player stop and turn; the offsets do not depend on it. */
  readonly carry = new THREE.Vector3()

  /** `engine`: makes or removes the player's cloth bodies (throws when they cannot be made). */
  constructor(readonly figure: ClothFigure, private readonly engine: { setEnabled: (on: boolean) => void }) {
    this.garments = clothGarments(figure)
    this.buffer = new Float32Array(this.floats)
    this.states = this.views(this.buffer)
    this.display = this.garments.map((g) => {
      const count = g.mesh.positions.length / 3, texture = new PointTexture(count)
      g.uniforms.clothPoints.value = texture.texture
      g.uniforms.clothRows.value = texture.rows
      return { offset: new Float32Array(3 * count), turn: new Float32Array(3 * count), texture }
    })
    this.matrices = new Float32Array(16 * figure.shirt.skeleton.bones.length)
  }

  /** Floats of the player's state buffer. */
  get floats(): number {
    return this.garments.reduce((n, g) => n + stateFloats(g.mesh.positions.length / 3), 0)
  }

  /** The garments' states as views into a buffer of `floats` floats. */
  views(buffer: Float32Array): GarmentState[] {
    let at = 0
    return this.garments.map((g) => {
      const count = g.mesh.positions.length / 3, view = stateViews(buffer, at, count)
      at += stateFloats(count)
      return view
    })
  }

  /** The garments' states (the in-thread engine writes into them). */
  get state(): readonly GarmentState[] {
    return this.states
  }

  /** Takes a new state buffer (from the worker) and returns the one it replaces. */
  swapBuffer(buffer: Float32Array): Float32Array {
    const old = this.buffer
    this.buffer = buffer
    this.states = this.views(buffer)
    return old
  }

  /** Cloth on or off for this player. On: the bodies are made and placed on the skinned kit at the next frame; off: the bound kit at once. */
  setEnabled(on: boolean): void {
    if (on && this.failed) return
    if (on === this.enabled) return
    this.engine.setEnabled(on)
    this.enabled = on
    this.activation++
    if (on) {
      this.buffer.fill(0) // nothing of an earlier time on until the first step
      this.pendingReset = true
    } else {
      for (const g of this.garments) g.uniforms.clothLevel.value = 0
    }
  }

  get on(): boolean {
    return this.enabled
  }

  /** Changes whenever a worker result from the player's current activation or timeline becomes obsolete. */
  get generation(): number {
    return this.activation
  }

  /** Keeps a failed player's bound kit visible until an explicit retry or the player is removed. */
  fail(retryable: boolean): void {
    this.activation++
    this.failed = true
    this.retryable = retryable
    if (this.enabled) {
      try { this.engine.setEnabled(false) } catch { /* the bound kit is still safe to show */ }
    }
    this.enabled = false
    this.pendingReset = false
    for (const g of this.garments) g.uniforms.clothLevel.value = 0
  }

  /** Clears a retryable worker allocation failure, called only when the cloth switch is explicitly turned back on. */
  retry(): void {
    if (!this.failed || !this.retryable) return
    this.failed = false
    this.retryable = false
    this.activation++
  }

  /** The share of the cloth's offset that is shown (cloth-lod.ts). */
  setLevel(level: number): void {
    this.level = Math.min(1, Math.max(0, level))
  }

  /** Places the cloth on the skinned kit at the next frame (the player entered, was filled in or jumped). */
  reset(): void {
    this.activation++
    this.pendingReset = true
    this.buffer.fill(0)
  }

  /** Whether the cloth is to be placed on the skinned kit at this frame; clears the request. */
  takeReset(): boolean {
    const reset = this.pendingReset
    this.pendingReset = false
    return reset
  }

  /** Skinning matrices of the cloth (rest space → world, 16 floats per bone) from the posed figure. */
  pose(): Float32Array {
    this.figure.root.updateMatrixWorld(true)
    const { bones, boneInverses } = this.figure.shirt.skeleton
    bones.forEach((bone, j) => {
      product.multiplyMatrices(bone.matrixWorld, boneInverses[j]!)
      product.elements[12]! += this.carry.x; product.elements[13]! += this.carry.y; product.elements[14]! += this.carry.z
      this.matrices.set(product.elements, 16 * j)
    })
    return this.matrices
  }

  /**
   * The state to the textures. The world steps at a fixed rate, the page draws at its own (at a quarter speed only every eighth image has
   * a step), so each image shows its own skinned kit plus the cloth's offset from its skinned place, between the last two steps at `alpha`
   * (0…1, the part of a step since the last one). Showing the simulated points themselves had left the free cloth standing between steps
   * while the body moved on, and made it flicker. The change of the normals is taken at the steps and blended the same way: computing it
   * for every image cost more than the step itself (6 ms per image for 20 players).
   */
  read(alpha = 1): void {
    if (!this.enabled) return
    this.shownFrames++
    const t = Math.min(1, Math.max(0, alpha))
    this.garments.forEach((g, k) => {
      const s = this.states[k]!, shown = this.display[k]!
      for (let i = 0; i < shown.offset.length; i++) {
        shown.offset[i] = s.previous[i]! + t * (s.offset[i]! - s.previous[i]!)
        shown.turn[i] = s.previousTurn[i]! + t * (s.turn[i]! - s.previousTurn[i]!)
      }
      shown.texture.write(shown.offset, shown.turn)
      g.uniforms.clothToLocal.value.copy(inverse.copy(g.render.matrixWorld).invert())
      g.uniforms.clothLevel.value = this.level
    })
    if (this.garments.length) this.displayedFrames++
  }

  /** Share of the shown frames in which the cloth was simulated. */
  simulatedShare(): number {
    return this.shownFrames ? this.displayedFrames / this.shownFrames : 0
  }

  /** The shown positions (world) of some vertices of a garment of this player, as the shader places them: skinned plus the cloth's offset
   *  at its binding. False when the garment has no cloth. */
  shown(mesh: THREE.SkinnedMesh, vertices: ArrayLike<number>, out: Float32Array): boolean {
    const k = this.garments.findIndex((g) => g.render === mesh)
    if (k < 0 || !this.enabled) return false
    const { corners, bary } = this.garments[k]!.binding, offset = this.display[k]!.offset
    for (let i = 0; i < vertices.length; i++) {
      const v = vertices[i]!
      mesh.getVertexPosition(v, vertex).applyMatrix4(mesh.matrixWorld)
      for (let c = 0; c < 3; c++) {
        let d = 0
        for (let j = 0; j < 3; j++) d += bary[3 * v + j]! * offset[3 * corners[3 * v + j]! + c]!
        out[3 * i + c] = vertex.getComponent(c) + this.level * d
      }
    }
    return true
  }

  dispose(): void {
    this.setEnabled(false)
    for (const s of this.display) s.texture.dispose()
  }
}

/** The cloth of a page with the engine in the page's thread: its world, its players and the clock that turns the scene time into steps. */
export class ClothScene implements ClothScenes {
  private readonly players = new Map<ClothPlayer, ClothCore>()
  private readonly clock = clothClock()
  private enabled = true
  private cost: number | null = null
  readonly stepBudget = PAGE_STEP_MS

  private constructor(private readonly world: ClothWorld) {}

  static async create(): Promise<ClothScene> {
    return new ClothScene(await ClothWorld.create())
  }

  add(figure: ClothFigure): ClothPlayer {
    let core: ClothCore | null = null
    const player = new ClothPlayer(figure, { setEnabled: (on) => core!.setEnabled(on) })
    core = new ClothCore(this.world, player.garments.map((g) => g.mesh), player.state)
    this.players.set(player, core)
    player.setEnabled(this.enabled)
    return player
  }

  remove(player: ClothPlayer): void {
    player.dispose()
    this.players.delete(player)
  }

  /** The cloth switch for every player; switching on places the cloth on the skinned kit at the next frame. */
  setEnabled(on: boolean): void {
    this.enabled = on
    for (const p of this.players.keys()) p.setEnabled(on)
    if (on) this.clock.pendingReset = true
  }

  get on(): boolean {
    return this.enabled
  }

  advance(time: number, playing = true): number {
    const began = performance.now()
    const { steps, reset } = advance(this.clock, time, playing)
    const moving: Array<[ClothCore, boolean]> = []
    for (const [p, core] of this.players) {
      if (!p.on) continue
      const place = p.takeReset() || reset
      if (steps === 0 && !place) continue
      core.skin(p.pose(), place)
      moving.push([core, place])
    }
    for (let s = 0; s < steps; s++) {
      this.world.step(1 / RATE)
      for (const [core, placed] of moving) core.collect(placed)
    }
    if (steps === 0) for (const [core] of moving) core.collect(true)
    else if (moving.length) this.cost = smoothed(this.cost, (performance.now() - began) / (steps * moving.length))
    const alpha = this.clock.carry * RATE // the part of a step since the last one
    for (const p of this.players.keys()) p.read(alpha)
    return performance.now() - began
  }

  stepCost(): number | null {
    return this.cost
  }

  /** Cloth bodies in the world. */
  bodies(): number {
    return this.world.bodies()
  }

  dispose(): void {
    for (const p of this.players.keys()) p.dispose()
    this.players.clear()
    this.world.dispose()
  }
}
