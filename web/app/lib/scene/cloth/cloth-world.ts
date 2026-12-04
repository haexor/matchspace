// Cloth engine (025 research R1): a thin wrapper of Jolt Physics soft bodies (JoltPhysics.js, MIT). Each cloth point carries a skinned
// constraint, as in game cloth: it follows its bones' skinned place and may move away from it by at most its maximum distance, and a back
// stop keeps it from going into the body under it. Kinematic capsules on the bones push the fabric out. The soft body itself stays at the
// origin (mUpdatePosition off) and the skinning matrices are in world space, so the fabric trails when the whole player moves or stops.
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

/** A body volume: a capsule on joint `joint` from `from` to `to` (rest space, m). */
export interface ClothCapsule {
  joint: number
  from: [number, number, number]
  to: [number, number, number]
  radius: number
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
}

export const CLOTH_DEFAULTS: ClothOptions = { iterations: 5, backStop: 0.005, backStopRadius: 0.05, bendCompliance: 1e-4, compliance: 0 }

const LAYER = 0

/** m: how far a point may end up beyond its maximum distance. Jolt clamps to the maximum distance in each iteration and then applies the
 *  edge and long-range constraints, which push a point a few millimetres back out where the skinned shape itself is stretched (at a
 *  bending joint): 2-5 mm measured on a swinging tube (cloth-world.test.ts), at any edge compliance. */
export const MAX_DISTANCE_SLACK = 0.006

async function loadJolt(): Promise<Jolt> {
  const init = (await import('jolt-physics/wasm')).default as unknown as (options?: object) => Promise<Jolt>
  if (typeof window === 'undefined') return init()
  const wasm = (await import('jolt-physics/jolt-physics.wasm.wasm?url')).default as string
  return init({ locateFile: () => wasm })
}

/** One cloth: its soft body, its capsules and the joint matrices it is skinned with. */
export class ClothBody {
  private readonly joints: JoltModule.ArrayMat44
  private readonly capsuleBodies: JoltModule.Body[]
  private readonly stride: number
  private readonly offset: number
  private readonly base: number

  constructor(private readonly world: ClothWorld, private readonly jolt: Jolt, private readonly body: JoltModule.Body,
    private readonly sharedSettings: JoltModule.SoftBodySharedSettings, private readonly count: number, jointCount: number,
    private readonly capsules: ClothCapsule[], capsuleBodies: JoltModule.Body[]) {
    this.joints = new jolt.ArrayMat44()
    for (let j = 0; j < jointCount; j++) {
      const identity = jolt.Mat44.prototype.sIdentity()
      try { this.joints.push_back(identity) } finally { jolt.destroy(identity) }
    }
    this.capsuleBodies = capsuleBodies
    const vertices = this.motion().GetVertices()
    this.base = jolt.getPointer(vertices.at(0))
    this.stride = count > 1 ? jolt.getPointer(vertices.at(1)) - this.base : 0
    this.offset = jolt.getPointer(vertices.at(0).mPosition) - this.base
  }

  private motion(): JoltModule.SoftBodyMotionProperties {
    return this.jolt.castObject(this.body.GetMotionProperties(), this.jolt.SoftBodyMotionProperties)
  }

  /** Sets the skinning matrices (16 floats each, column-major, rest space → world) and skins the points; `hard` places every point on its
   *  skinned place with no motion (a reset). The capsules follow their joints. */
  skin(matrices: Float32Array, hard: boolean, dt = 1 / 30): void {
    const heap = this.jolt.HEAPF32, at = this.jolt.getPointer(this.joints.data()) / 4
    heap.set(matrices.subarray(0, this.joints.size() * 16), at)
    this.motion().SkinVertices(this.world.identity, this.joints.data(), this.joints.size(), hard, this.world.temp)
    this.capsules.forEach((c, k) => this.world.placeCapsule(this.capsuleBodies[k]!, c, matrices, hard, dt))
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
    for (const b of [this.body, ...this.capsuleBodies]) this.world.removeBody(b)
    // Keep the shared settings alive for the body's full lifetime (Jolt 1.1.2 keeps a borrowed reference here).
    this.jolt.destroy(this.sharedSettings)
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

  /** Adds a cloth with its capsules; the points start at their rest places until the first skin. */
  addCloth(mesh: ClothMesh, capsules: ClothCapsule[], options: ClothOptions = CLOTH_DEFAULTS): ClothBody {
    const jolt = this.jolt, count = mesh.positions.length / 3
    const settings = new jolt.SoftBodySharedSettings()
    const vertex = new jolt.SoftBodySharedSettingsVertex()
    let settingsTransferred = false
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
      let body: JoltModule.Body
      try {
        creation.mNumIterations = options.iterations
        creation.mUpdatePosition = false
        creation.mVertexRadius = 0.003
        body = this.bodyInterface.CreateSoftBody(creation)
      } finally { jolt.destroy(creation) }
      this.bodyInterface.AddBody(body.GetID(), jolt.EActivation_Activate)
      const capsuleBodies = capsules.map((c) => this.addCapsule(c))
      this.count += 1 + capsuleBodies.length
      const cloth = new ClothBody(this, jolt, body, settings, count, jointCount, capsules, capsuleBodies)
      settingsTransferred = true
      return cloth
    } finally {
      jolt.destroy(vertex)
      if (!settingsTransferred) jolt.destroy(settings)
    }
  }

  private addCapsule(c: ClothCapsule): JoltModule.Body {
    const jolt = this.jolt, half = Math.max(1e-3, Math.hypot(c.to[0] - c.from[0], c.to[1] - c.from[1], c.to[2] - c.from[2]) / 2)
    const shape = new jolt.CapsuleShape(half, c.radius)
    const creation = new jolt.BodyCreationSettings(shape, this.position, this.rotation, jolt.EMotionType_Kinematic, LAYER)
    try {
      const body = this.bodyInterface.CreateBody(creation)
      this.bodyInterface.AddBody(body.GetID(), jolt.EActivation_Activate)
      return body
    } finally {
      jolt.destroy(creation)
      jolt.destroy(shape)
    }
  }

  /** Moves a capsule to where its joint carries it (Jolt capsules lie along y around their centre). */
  placeCapsule(body: JoltModule.Body, c: ClothCapsule, matrices: Float32Array, hard: boolean, dt: number): void {
    const m = matrices.subarray(16 * c.joint, 16 * c.joint + 16)
    const at = (p: readonly number[]) => [0, 1, 2].map((i) => m[i]! * p[0]! + m[4 + i]! * p[1]! + m[8 + i]! * p[2]! + m[12 + i]!)
    const a = at(c.from), b = at(c.to)
    const d = [b[0]! - a[0]!, b[1]! - a[1]!, b[2]! - a[2]!], length = Math.hypot(d[0]!, d[1]!, d[2]!) || 1
    // shortest rotation from +y to d
    const x = d[2]! / length, z = -d[0]! / length, w = 1 + d[1]! / length, n = Math.hypot(x, z, w)
    if (n < 1e-6) this.rotation.Set(1, 0, 0, 0); else this.rotation.Set(x / n, 0, z / n, w / n)
    this.position.Set((a[0]! + b[0]!) / 2, (a[1]! + b[1]!) / 2, (a[2]! + b[2]!) / 2)
    if (hard) this.bodyInterface.SetPositionAndRotation(body.GetID(), this.position, this.rotation, this.jolt.EActivation_Activate)
    else this.bodyInterface.MoveKinematic(body.GetID(), this.position, this.rotation, dt)
    this.position.Set(0, 0, 0); this.rotation.Set(0, 0, 0, 1)
  }

  /** One step of all cloths (s). */
  step(dt: number): void {
    this.joltInterface.Step(dt, 1)
  }

  /** Bodies in the system (cloths and capsules). */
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
