// Cloth engine (025 research R1): a thin wrapper of Jolt Physics soft bodies (JoltPhysics.js, MIT). Each cloth point carries a skinned
// constraint, as in game cloth: it follows its bones' skinned place and may move away from it by at most its maximum distance, and a back
// stop keeps it from going behind that place, towards the body (cloth-guard.ts keeps it outside the skinned garment as a whole). Body
// capsules were tried and dropped: rigid on their bones, they fought the skinned fabric at the joints and threw it decimetres off its
// place. The soft body itself stays at the origin (mUpdatePosition off) and the skinning matrices are in world space, so the fabric
// trails when the whole player moves or stops.
import type JoltModule from 'jolt-physics/wasm'

type Jolt = typeof JoltModule

/** A garment's cloth mesh in its rest (bind) space: three floats per point, four joints and weights per point, m per point. */
export interface ClothMesh {
  positions: Float32Array
  indices: Uint32Array
  joints: Uint16Array
  weights: Float32Array
  maxDistance: Float32Array
}

/** The part of a cloth mesh that is simulated: its moving points and the held points next to them (025 research R2). The held points
 *  further away are skinned outside the engine (skinPoints): the solver's cost grows with every point it carries. */
export interface SimulatedPart {
  mesh: ClothMesh
  /** Index in the whole mesh of each point of the part. */
  map: Uint32Array
  /** Points of the whole mesh outside the part. */
  held: Uint32Array
}

const parts = new WeakMap<ClothMesh, SimulatedPart>()

/** The simulated part of a cloth mesh (cached per mesh): the triangles with a moving point. */
export function simulatedPart(mesh: ClothMesh): SimulatedPart {
  const cached = parts.get(mesh)
  if (cached) return cached
  const count = mesh.positions.length / 3, local = new Int32Array(count).fill(-1), map: number[] = [], tris: number[] = []
  for (let f = 0; f < mesh.indices.length; f += 3) {
    const t = [mesh.indices[f]!, mesh.indices[f + 1]!, mesh.indices[f + 2]!]
    if (!t.some((v) => mesh.maxDistance[v]! > 0)) continue
    for (const v of t) {
      if (local[v]! < 0) { local[v] = map.length; map.push(v) }
      tris.push(local[v]!)
    }
  }
  const n = map.length, sub: ClothMesh = {
    positions: new Float32Array(3 * n), indices: Uint32Array.from(tris), joints: new Uint16Array(4 * n), weights: new Float32Array(4 * n),
    maxDistance: new Float32Array(n),
  }
  map.forEach((v, k) => {
    sub.positions.set(mesh.positions.subarray(3 * v, 3 * v + 3), 3 * k)
    sub.joints.set(mesh.joints.subarray(4 * v, 4 * v + 4), 4 * k)
    sub.weights.set(mesh.weights.subarray(4 * v, 4 * v + 4), 4 * k)
    sub.maxDistance[k] = mesh.maxDistance[v]!
  })
  const out = { mesh: sub, map: Uint32Array.from(map), held: Uint32Array.from({ length: count }, (_, v) => v).filter((v) => local[v]! < 0) }
  parts.set(mesh, out)
  return out
}

/** Linear blend skinning of the listed points of a cloth mesh with the joint matrices (16 floats each, rest space → world) into `out`. */
export function skinPoints(mesh: ClothMesh, matrices: ArrayLike<number>, points: ArrayLike<number>, out: Float32Array): void {
  for (let k = 0; k < points.length; k++) {
    const v = points[k]!, x = mesh.positions[3 * v]!, y = mesh.positions[3 * v + 1]!, z = mesh.positions[3 * v + 2]!
    let ox = 0, oy = 0, oz = 0
    for (let j = 0; j < 4; j++) {
      const w = mesh.weights[4 * v + j]!
      if (!w) continue
      const m = 16 * mesh.joints[4 * v + j]!
      ox += w * (matrices[m]! * x + matrices[m + 4]! * y + matrices[m + 8]! * z + matrices[m + 12]!)
      oy += w * (matrices[m + 1]! * x + matrices[m + 5]! * y + matrices[m + 9]! * z + matrices[m + 13]!)
      oz += w * (matrices[m + 2]! * x + matrices[m + 6]! * y + matrices[m + 10]! * z + matrices[m + 14]!)
    }
    out[3 * v] = ox; out[3 * v + 1] = oy; out[3 * v + 2] = oz
  }
}

export interface ClothOptions {
  /** Solver iterations per step. */
  iterations: number
  /** m: how far a point may go behind its skinned place (towards the body), and the radius of the back-stop sphere. */
  backStop: number
  backStopRadius: number
  /** Bend compliance of the fabric (higher: softer). */
  bendCompliance: number
  /** Stretch compliance of the edges (0: inextensible). */
  compliance: number
  /** Share of gravity on the fabric, and the damping of its motion (1/s). */
  gravity: number
  damping: number
}

// Measured on the shirt of the youth figure: at 5 iterations the solver did not converge (the hem sagged 1.5 cm at rest, edges 20 % off
// their length); at 20 it holds. Inextensible edges with a stiff bend left a tube of fabric no room to swing (3 mm after a stop from 4 m/s);
// a little give in the edges lets the hem swing 2 cm and settle, with 6.5 mm of sag at rest. Only the part with moving points is
// simulated (simulatedPart): on the templates of 2026-12-05 about 1000 points per player (shirt 710, shorts 288), 1.5 ms per player and
// step (Node and Chrome alike), which is why the viewer steps the cloth in a worker for at most 12 players (US3).
export const CLOTH_DEFAULTS: ClothOptions = { iterations: 20, backStop: 0, backStopRadius: 0.3, bendCompliance: 1e-3, compliance: 1e-5, gravity: 1, damping: 0.1 }

const LAYER = 0

/** m: how far a point may end up beyond its maximum distance. Jolt clamps to the maximum distance in each iteration and then applies the
 *  edge and long-range constraints, which push a point a few millimetres back out where the skinned shape itself is stretched (at a
 *  bending joint): 2-5 mm measured on a swinging tube (cloth-world.test.ts), at any edge compliance. */
export const MAX_DISTANCE_SLACK = 0.006

let module: Promise<Jolt> | null = null

/** The engine, loaded once per page (every world of the page shares the module). */
function loadJolt(): Promise<Jolt> {
  module ??= (async () => {
    const init = (await import('jolt-physics/wasm')).default as unknown as (options?: object) => Promise<Jolt>
    if (typeof (globalThis as { process?: { versions?: { node?: string } } }).process?.versions?.node === 'string') return init() // Node (tests): the module finds its file
    const wasm = (await import('jolt-physics/jolt-physics.wasm.wasm?url')).default as string
    return init({ locateFile: () => wasm })
  })()
  module.catch(() => { module = null }) // a failed load may be tried again
  return module
}

/** One cloth: its soft body and the joint matrices it is skinned with. */
export class ClothBody {
  private readonly joints: JoltModule.ArrayMat44
  private readonly stride: number
  private readonly offset: number
  private readonly base: number

  constructor(private readonly world: ClothWorld, private readonly jolt: Jolt, private readonly body: JoltModule.Body,
    private readonly count: number, jointCount: number) {
    this.joints = new jolt.ArrayMat44()
    for (let j = 0; j < jointCount; j++) {
      const identity = jolt.Mat44.prototype.sIdentity()
      try { this.joints.push_back(identity) } finally { jolt.destroy(identity) }
    }
    const vertices = this.motion().GetVertices()
    this.base = jolt.getPointer(vertices.at(0))
    this.stride = count > 1 ? jolt.getPointer(vertices.at(1)) - this.base : 0
    this.offset = jolt.getPointer(vertices.at(0).mPosition) - this.base
  }

  private motion(): JoltModule.SoftBodyMotionProperties {
    return this.jolt.castObject(this.body.GetMotionProperties(), this.jolt.SoftBodyMotionProperties)
  }

  /** Sets the skinning matrices (16 floats each, column-major, rest space → world) and skins the points; `hard` places every point on its
   *  skinned place with no motion (a reset). */
  skin(matrices: Float32Array, hard: boolean): void {
    const heap = this.jolt.HEAPF32, at = this.jolt.getPointer(this.joints.data()) / 4
    heap.set(matrices.subarray(0, this.joints.size() * 16), at)
    this.motion().SkinVertices(this.world.identity, this.joints.data(), this.joints.size(), hard, this.world.temp)
  }

  /** The current points (world, three floats per point) into `out`. */
  points(out: Float32Array): Float32Array {
    const heap = this.jolt.HEAPF32
    for (let v = 0; v < this.count; v++) {
      const at = (this.base + v * this.stride + this.offset) / 4
      out[3 * v] = heap[at]!; out[3 * v + 1] = heap[at + 1]!; out[3 * v + 2] = heap[at + 2]!
    }
    return out
  }

  remove(): void {
    // the shared settings are reference counted: the body holds them and Jolt frees them with it (destroying them here as well freed them
    // twice and crashed the next page of the report)
    this.world.removeBody(this.body)
    this.jolt.destroy(this.joints)
  }
}

/** The physics system all cloths of a page share. */
export class ClothWorld {
  readonly identity: JoltModule.RMat44
  readonly temp: JoltModule.TempAllocator
  private readonly system: JoltModule.PhysicsSystem
  private readonly bodyInterface: JoltModule.BodyInterface
  private readonly position: JoltModule.RVec3
  private readonly rotation: JoltModule.Quat
  private count = 0

  private constructor(private readonly jolt: Jolt, private readonly joltInterface: JoltModule.JoltInterface) {
    this.system = joltInterface.GetPhysicsSystem()
    this.bodyInterface = this.system.GetBodyInterface()
    this.temp = joltInterface.GetTempAllocator()
    this.identity = jolt.RMat44.prototype.sIdentity()
    this.position = new jolt.RVec3(0, 0, 0)
    this.rotation = new jolt.Quat(0, 0, 0, 1)
  }

  static async create(): Promise<ClothWorld> {
    const jolt = await loadJolt()
    const pairs = new jolt.ObjectLayerPairFilterTable(1)
    pairs.EnableCollision(LAYER, LAYER)
    const layers = new jolt.BroadPhaseLayerInterfaceTable(1, 1)
    layers.MapObjectToBroadPhaseLayer(LAYER, new jolt.BroadPhaseLayer(0))
    const settings = new jolt.JoltSettings()
    settings.mObjectLayerPairFilter = pairs
    settings.mBroadPhaseLayerInterface = layers
    settings.mObjectVsBroadPhaseLayerFilter = new jolt.ObjectVsBroadPhaseLayerFilterTable(layers, 1, pairs, 1)
    const world = new ClothWorld(jolt, new jolt.JoltInterface(settings))
    jolt.destroy(settings)
    return world
  }

  /** Adds a cloth; the points start at their rest places until the first skin. */
  addCloth(mesh: ClothMesh, options: ClothOptions = CLOTH_DEFAULTS): ClothBody {
    const jolt = this.jolt, count = mesh.positions.length / 3
    const settings = new jolt.SoftBodySharedSettings()
    const vertex = new jolt.SoftBodySharedSettingsVertex()
    let settingsTransferred = false
    let body: JoltModule.Body | null = null
    let added = false
    let jointCount = 1
    try {
      for (let v = 0; v < count; v++) {
        const position = new jolt.Float3(mesh.positions[3 * v]!, mesh.positions[3 * v + 1]!, mesh.positions[3 * v + 2]!)
        try {
          vertex.mPosition = position
          vertex.mInvMass = mesh.maxDistance[v]! > 0 ? 1 : 0
          settings.mVertices.push_back(vertex)
        } finally { jolt.destroy(position) }
        for (let k = 0; k < 4; k++) jointCount = Math.max(jointCount, mesh.joints[4 * v + k]! + 1)
      }
      for (let f = 0; f < mesh.indices.length; f += 3) {
        const face = new jolt.SoftBodySharedSettingsFace(mesh.indices[f]!, mesh.indices[f + 1]!, mesh.indices[f + 2]!, 0)
        try { settings.AddFace(face) } finally { jolt.destroy(face) }
      }
      const attributes = new jolt.SoftBodySharedSettingsVertexAttributes()
      try {
        attributes.mCompliance = options.compliance
        attributes.mShearCompliance = options.compliance
        attributes.mBendCompliance = options.bendCompliance
        attributes.mLRAType = jolt.SoftBodySharedSettings_ELRAType_EuclideanDistance
        attributes.mLRAMaxDistanceMultiplier = 1.05
        settings.CreateConstraints(attributes, 1, jolt.SoftBodySharedSettings_EBendType_Distance)
      } finally { jolt.destroy(attributes) }
      settings.mInvBindMatrices.resize(jointCount)
      for (let j = 0; j < jointCount; j++) {
        const bind = settings.mInvBindMatrices.at(j)
        bind.mJointIndex = j
        const identity = jolt.Mat44.prototype.sIdentity()
        try { bind.mInvBind = identity } finally { jolt.destroy(identity) }
      }
      settings.mSkinnedConstraints.resize(count)
      for (let v = 0; v < count; v++) {
        const c = settings.mSkinnedConstraints.at(v)
        c.mVertex = v
        for (let k = 0; k < 4; k++) {
          const w = c.get_mWeights(k)
          w.mInvBindIndex = mesh.joints[4 * v + k]!
          w.mWeight = mesh.weights[4 * v + k]!
        }
        c.mMaxDistance = mesh.maxDistance[v]!
        c.mBackStopDistance = options.backStop
        c.mBackStopRadius = options.backStopRadius
      }
      settings.CalculateSkinnedConstraintNormals()
      settings.Optimize()
      const creation = new jolt.SoftBodyCreationSettings(settings, this.position, this.rotation, LAYER)
      try {
        creation.mNumIterations = options.iterations
        creation.mGravityFactor = options.gravity
        creation.mLinearDamping = options.damping
        creation.mUpdatePosition = false
        creation.mAllowSleeping = false // skinning does not wake a body: a player standing still for a while left the cloth behind
        creation.mVertexRadius = 0.003
        body = this.bodyInterface.CreateSoftBody(creation)
      } finally { jolt.destroy(creation) }
      this.bodyInterface.AddBody(body.GetID(), jolt.EActivation_Activate)
      added = true
      this.count += 1
      try {
        const cloth = new ClothBody(this, jolt, body, count, jointCount)
        settingsTransferred = true
        added = false
        return cloth
      } catch (cause) {
        this.bodyInterface.RemoveBody(body.GetID())
        this.bodyInterface.DestroyBody(body.GetID())
        this.count -= 1
        added = false
        throw cause
      }
    } finally {
      jolt.destroy(vertex)
      if (added && body) {
        this.bodyInterface.RemoveBody(body.GetID())
        this.bodyInterface.DestroyBody(body.GetID())
        this.count -= 1
      }
      if (!settingsTransferred) jolt.destroy(settings)
    }
  }

  /** One step of all cloths (s). */
  step(dt: number): void {
    this.joltInterface.Step(dt, 1)
  }

  /** Cloth bodies in the system. */
  bodies(): number {
    return this.count
  }

  removeBody(body: JoltModule.Body): void {
    this.bodyInterface.RemoveBody(body.GetID())
    this.bodyInterface.DestroyBody(body.GetID())
    this.count--
  }

  dispose(): void {
    this.jolt.destroy(this.joltInterface)
    this.jolt.destroy(this.identity)
    this.jolt.destroy(this.position)
    this.jolt.destroy(this.rotation)
  }
}
