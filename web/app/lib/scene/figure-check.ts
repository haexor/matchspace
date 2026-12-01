// Automatic garment penetration check of the template figure (feature 017, FR-011, SC-004, task T032). The match page installs it as
// `window.__figureCheck(step)` with `check=1`; tools/viewer_shot.py --penetration runs it.
//
// Every player of the scene gets a figure of their own, made by the same factory and looks as the viewer's (preset, kit sheet, sleeve
// length, base layer, gloves, boots) but not added to the scene. On every `step`-th frame each figure takes the frame's pose through the
// same setPose as the viewer, and its body and garments are skinned on the CPU with three's own SkinnedMesh.applyBoneTransform, which is
// the vertex shader's skinning. Before that each figure is fitted (size and bone lengths) on the player's first posed frame of the scene, as
// the viewer fits it played from the start, so the fit does not change with `step` (figure-frames.ts). Then, per figure and frame:
//
// - Checked are the body vertices that a garment the figure wears covers in the rest pose: the ray outwards along the vertex normal meets
//   that garment within COVER_REACH, or the vertex pokes through it already at rest (penetration.ts restCover). The build removes the body
//   faces deep under shirt, shorts, socks and boots (tools/template_garments.py remove_covered), so what is left is the band along
//   necklines, sleeve ends and hems and the skin under base layer, long sleeves and gloves.
// - A covered vertex is a violation when, posed, it lies more than TOLERANCE outside every garment that covers it, measured along its posed
//   normal (penetration.ts measureAlongNormal and combine): the ray outwards meets none of them, and the ray inwards meets the outer side of
//   one after more than 2 mm. Only the part of a garment that covered the vertex at rest counts (penetration.ts inPart: triangles within
//   LOCAL of where the vertex's rest ray met the garment and not wholly behind the vertex at rest), so a sleeve hanging beside the hip does
//   not count as covering the hip, and neither the far wall of a sleeve nor garment parts sunk into the body are taken for the garment
//   over the vertex.
// - A frame is a violation for a figure when any of its vertices is one.
//
// Not measured: body parts that no garment covers (a hand or forearm passing into the shirt at the hip is body against body or garment
// against an uncovered limb), and garments poking through each other (a sock through the boot).
import * as THREE from 'three'
import type { AvatarFactory, Looks } from '~/composables/useSceneAssets'
import type { Track } from './track'
import { runFrames } from './figure-frames'
import { TARGET, TOLERANCE, buildGrid, centroids, combine, corner, incomplete, inPart, measureAlongNormal, restCover, summarise, trianglesNear, verdict } from './penetration'
import type { FigureSummary, FrameRecord, Incomplete, Measure, Reach, RestCover, RestGarment, CheckVerdict } from './penetration'

/** m in the rest pose: a garment further out along the normal than this does not cover a body vertex; a vertex through a garment by up to
 *  `in` counts as covered (and so as a violation in every frame). */
const COVER_REACH: Reach = { out: 0.06, in: 0.02 }
/** m in the rest pose: the part of a garment that counts for a vertex lies within this of where its rest ray met the garment. */
const LOCAL = 0.06
/** m, posed (world): how far the rays look outwards and inwards. */
const REACH: Reach = { out: 0.08, in: 0.05 }
/** Edge of the grid cells (m). */
const CELL = 0.02

export interface FigureReport extends FigureSummary {
  id: string
  team: string
  /** Body preset (template.ts), null when the figure does not say. */
  preset: string | null
  /** Garments the figure wears (meshes left after its outfit was applied). */
  garments: string[]
  /** Covered body vertices per garment (rest pose). */
  covered: Record<string, number>
  /** Frame whose pose fitted size and bone lengths: the player's first posed frame of the scene; null when never posed. */
  fitFrame: number | null
  /** Sampled frames without a position or pose for the player in the data (not checked, as the viewer does not pose them either). */
  noPose: number
  /** Sampled frames whose pose chunk could not be loaded (not checked). */
  unloaded: number
  /** Why the figure was not fully checked, null when it was. */
  incomplete: Incomplete | null
}

export interface FigureCheckResult {
  step: number
  /** Scene frames looked at (every step-th). */
  frames: number
  tolerance: number
  target: number
  seconds: number
  /** 'incomplete' when a figure was not fully checked (penetration.ts verdict). */
  verdict: CheckVerdict
  /** verdict === 'pass'. */
  pass: boolean
  /** Pose chunks that could not be loaded. */
  failedChunks: number[]
  figures: FigureReport[]
}

interface GarmentCover extends RestCover {
  name: string
  rest: RestGarment
  /** Triangles near the covered body (the only ones skinned and put into the grid) and their vertices. */
  triangles: Int32Array
  corners: Int32Array
}

type Skinned = THREE.SkinnedMesh
const isSkinned = (o: THREE.Object3D): o is Skinned => (o as Skinned).isSkinnedMesh === true

/** xyz per vertex in the space the mesh had when it was bound (its bind matrix): the rest pose, shared by body and garments. */
function restAttribute(mesh: Skinned, name: 'position' | 'normal'): Float32Array {
  const attribute = mesh.geometry.getAttribute(name)
  const out = new Float32Array(attribute.count * 3), v = new THREE.Vector3()
  const normal = new THREE.Matrix3().getNormalMatrix(mesh.bindMatrix)
  for (let i = 0; i < attribute.count; i++) {
    v.fromBufferAttribute(attribute, i)
    if (name === 'position') v.applyMatrix4(mesh.bindMatrix); else v.applyMatrix3(normal).normalize()
    out[3 * i] = v.x; out[3 * i + 1] = v.y; out[3 * i + 2] = v.z
  }
  return out
}

/** Vertices used by the drawn triangles (the build leaves no loose ones, but a removed face's corners would not be drawn). */
function drawnVertices(geometry: THREE.BufferGeometry): Int32Array {
  const index = geometry.index
  if (!index) return Int32Array.from({ length: geometry.getAttribute('position').count }, (_, i) => i)
  return Int32Array.from(new Set(Array.from(index.array)))
}

/** Rest coverage of one garment over one body, once per pair of geometries (figures of a preset share them; a kit sheet gives its own copy). */
const coverCache = new WeakMap<THREE.BufferGeometry, WeakMap<THREE.BufferGeometry, GarmentCover>>()
function coverOf(body: Skinned, garment: Skinned): GarmentCover {
  let byGarment = coverCache.get(body.geometry)
  if (!byGarment) coverCache.set(body.geometry, (byGarment = new WeakMap()))
  const cached = byGarment.get(garment.geometry)
  if (cached) return cached
  const positions = restAttribute(garment, 'position'), index = garment.geometry.index?.array ?? null
  const grid = buildGrid(positions, index, null, CELL)
  const rest = restCover(restAttribute(body, 'position'), restAttribute(body, 'normal'), drawnVertices(body.geometry), grid, COVER_REACH)
  const part = { positions, index, centres: centroids(positions, index) }
  const triangles = trianglesNear(part, rest.hits, LOCAL)
  const corners = new Set<number>()
  for (const tri of triangles) for (let c = 0; c < 3; c++) corners.add(corner({ index }, tri, c))
  const cover = { name: garment.name, ...rest, rest: part, triangles, corners: Int32Array.from(corners) }
  byGarment.set(garment.geometry, cover)
  return cover
}

/** One figure prepared for the check: its body, the garments covering it, and per covered body vertex which of them cover it. */
interface Subject {
  id: string
  team: string
  slot: number
  entity: number
  root: THREE.Object3D
  setPose: (P: readonly THREE.Vector3[], J: Record<string, number>) => void
  dispose: () => void
  preset: string | null
  body: Skinned
  garments: Array<{ mesh: Skinned, cover: GarmentCover, posed: Float32Array }>
  /** Covered body vertices, and per vertex the garments (index into `garments`) and their rest hit points. */
  vertices: Int32Array
  covering: Array<Array<{ garment: number, hit: number }>>
  /** Most weighted bone per covered vertex, for the report. */
  bones: string[]
  records: FrameRecord[]
}

function prepare(entity: number, id: string, team: string, slot: number, avatar: ReturnType<AvatarFactory['create']>): Subject {
  avatar.root.updateMatrixWorld(true)
  let body: Skinned | null = null
  const worn: Skinned[] = []
  avatar.root.traverse((o) => {
    if (!isSkinned(o)) return
    if (o.name === 'Body') body = o
    else if (o.name.startsWith('Garment_')) worn.push(o)
  })
  if (!body) throw new Error(`figure check: ${id} has no template body (figure=legacy is not checked)`)
  const b: Skinned = body
  const garments = worn.map((mesh) => ({ mesh, cover: coverOf(b, mesh), posed: new Float32Array(mesh.geometry.getAttribute('position').count * 3) }))
  const byVertex = new Map<number, Array<{ garment: number, hit: number }>>()
  garments.forEach(({ cover }, g) => cover.vertices.forEach((v, k) => {
    const list = byVertex.get(v)
    if (list) list.push({ garment: g, hit: k }); else byVertex.set(v, [{ garment: g, hit: k }])
  }))
  const vertices = Int32Array.from([...byVertex.keys()].sort((x, y) => x - y))
  const skinIndex = b.geometry.getAttribute('skinIndex'), skinWeight = b.geometry.getAttribute('skinWeight')
  const bones = Array.from(vertices, (v) => {
    let best = 0
    for (let k = 1; k < 4; k++) if (skinWeight.getComponent(v, k) > skinWeight.getComponent(v, best)) best = k
    return b.skeleton.bones[skinIndex.getComponent(v, best)]?.name ?? '?'
  })
  return { id, team, slot, entity, root: avatar.root, setPose: avatar.setPose, dispose: avatar.dispose, preset: (avatar.root.userData.preset as string | undefined) ?? null,
    body: b, garments, vertices, covering: Array.from(vertices, (v) => byVertex.get(v)!), bones, records: [] }
}

const p = new THREE.Vector3(), q = new THREE.Vector3(), n = new THREE.Vector3()

/** Skins the garment triangles near the covered body into `posed` (world space), as the vertex shader places them. */
function skinGarment(mesh: Skinned, cover: GarmentCover, posed: Float32Array): void {
  for (const v of cover.corners) {
    mesh.getVertexPosition(v, p).applyMatrix4(mesh.matrixWorld)
    posed[3 * v] = p.x; posed[3 * v + 1] = p.y; posed[3 * v + 2] = p.z
  }
}

/** Measures one figure in its current pose. */
function measureFigure(s: Subject, frame: number): FrameRecord {
  s.root.updateMatrixWorld(true)
  const grids = s.garments.map(({ mesh, cover, posed }) => {
    skinGarment(mesh, cover, posed)
    return buildGrid(posed, mesh.geometry.index?.array ?? null, cover.triangles, CELL)
  })
  const positions = s.body.geometry.getAttribute('position'), normals = s.body.geometry.getAttribute('normal')
  const record: FrameRecord = { frame, checked: s.vertices.length, violating: 0, unmeasured: 0, worst: null, garments: [] }
  const violated = new Set<string>()
  // only the part of the garment that covered the vertex at rest (penetration.ts inPart, LOCAL)
  let cover: GarmentCover | null = null, hit = 0
  const accept = (tri: number) => inPart(cover!.rest, tri, cover!, hit, LOCAL)
  const measures: Measure[] = []
  s.vertices.forEach((v, k) => {
    // position and normal as the shader skins them: the normal's blend is the same linear map as the position's (the body has no morphs)
    s.body.getVertexPosition(v, p)
    n.fromBufferAttribute(positions, v).add(q.fromBufferAttribute(normals, v))
    s.body.applyBoneTransform(v, n).sub(p).transformDirection(s.body.matrixWorld)
    p.applyMatrix4(s.body.matrixWorld)
    measures.length = 0
    for (const c of s.covering[k]!) {
      cover = s.garments[c.garment]!.cover
      hit = c.hit
      measures.push(measureAlongNormal(grids[c.garment]!, p, n, REACH, accept))
    }
    const verdict = combine(measures)
    if (verdict.kind === 'unmeasured') record.unmeasured++
    if (verdict.kind !== 'outside') return
    const garment = s.garments[s.covering[k]![verdict.garment]!.garment]!.cover.name
    if (verdict.depth > TOLERANCE) {
      record.violating++
      violated.add(garment)
    }
    if (!record.worst || verdict.depth > record.worst.depth) record.worst = { depth: verdict.depth, garment, vertex: v, bone: s.bones[k]! }
  })
  record.garments = [...violated]
  return record
}

/**
 * Runs the check over the scene: every `step`-th frame, every player with a pose in it. `factory` and `looks` are the page's (useSceneAssets),
 * so each figure is built as the viewer builds it; the figures are disposed afterwards. Each figure is fitted on its first posed frame of
 * the scene, as in the viewer played from the start, whatever `step` is (figure-frames.ts). A pose chunk that cannot be loaded makes the
 * result incomplete, never a pass.
 */
export async function figureCheck(track: Track, looks: Looks, factory: AvatarFactory, step = 5): Promise<FigureCheckResult> {
  const began = performance.now()
  step = Math.max(1, Math.floor(step))
  const subjects: Subject[] = []
  try {
    for (const [i, entity] of track.entities.entries()) {
      const slot = track.playerSlots.get(i)
      if (entity.kind !== 'player' || slot === undefined) continue
      subjects.push(prepare(i, entity.id, entity.team, slot, looks.avatarFor(entity, factory)))
    }
    const joints = track.joints.map(() => new THREE.Vector3()), ground = new THREE.Vector3()
    // as the match scene: position on the ground, then the pose relative to it; a player without either is not drawn posed
    const run = await runFrames(track, subjects, step, joints, ground, (k, f) => { const s = subjects[k]!; s.records.push(measureFigure(s, f)) },
      () => new Promise((resolve) => setTimeout(resolve))) // let the page breathe between frames
    const figures = subjects.map((s, k): FigureReport => {
      const { fitFrame, noPose, unloaded, fitUncertain } = run.figures[k]!
      const summary = summarise(s.records)
      return { id: s.id, team: s.team, preset: s.preset, garments: s.garments.map((g) => g.mesh.name),
        covered: Object.fromEntries(s.garments.map((g) => [g.mesh.name, g.cover.vertices.length])), ...summary,
        fitFrame, noPose, unloaded, incomplete: incomplete({ frames: summary.frames, unloaded, fitUncertain }) }
    })
    const result = verdict(figures)
    return { step, frames: run.frames.length, tolerance: TOLERANCE, target: TARGET, seconds: (performance.now() - began) / 1000, verdict: result,
      pass: result === 'pass', failedChunks: run.failedChunks, figures }
  } finally {
    for (const s of subjects) s.dispose()
  }
}
