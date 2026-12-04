// The cloth for the report and the garment check (025 US2): figures built as the viewer builds them get their cloth in a ClothScene of
// their own, are stepped together frame by frame, and their shown garment positions come from the CPU path of the binding.
import * as THREE from 'three'
import type { ClothView, ShownReader } from './cloth-report-run'
import { ClothScene } from './cloth-player'
import type { ClothFigure, ClothGarment, ClothPlayer } from './cloth-player'

const p = new THREE.Vector3()

/** Bound (skinned) positions in world space: what a garment without cloth shows. */
export function boundPositions(mesh: THREE.SkinnedMesh, vertices: ArrayLike<number>, out: Float32Array): void {
  for (let k = 0; k < vertices.length; k++) {
    mesh.getVertexPosition(vertices[k]!, p).applyMatrix4(mesh.matrixWorld)
    out[3 * k] = p.x; out[3 * k + 1] = p.y; out[3 * k + 2] = p.z
  }
}

/** Maximum distance per listed render vertex: the cloth's, interpolated by the binding. */
function maxDistanceOf(garment: ClothGarment, vertices: ArrayLike<number>): Float32Array {
  const { corners, bary } = garment.binding, max = garment.mesh.maxDistance, out = new Float32Array(vertices.length)
  for (let k = 0; k < vertices.length; k++) {
    const v = vertices[k]!
    let s = 0
    for (let c = 0; c < 3; c++) s += bary[3 * v + c]! * max[corners[3 * v + c]!]!
    out[k] = s
  }
  return out
}

export interface DisposableClothView extends ClothView {
  dispose: () => void
}

/** The cloth view: a ClothScene of its own for the figures it is given. */
export async function clothView(): Promise<DisposableClothView> {
  const scene = await ClothScene.create()
  const players = new Map<THREE.Object3D, { player: ClothPlayer, gap: boolean }>()
  const figureOf = (mesh: THREE.SkinnedMesh) => {
    for (const { player } of players.values()) {
      const f = player.figure
      const garment = f.shirt.render === mesh ? f.shirt : f.shorts?.render === mesh ? f.shorts : null
      if (garment) return { figure: f, garment }
    }
    return null
  }
  return {
    attach(root): ShownReader | null {
      const figure = root.userData.cloth as ClothFigure | undefined
      if (!figure) return null
      const player = scene.add(figure)
      players.set(root, { player, gap: false })
      return (mesh, vertices, out) => { if (!player.shown(mesh, vertices, out)) boundPositions(mesh, vertices, out) }
    },
    advance(time, posed) {
      const shown = new Set(posed)
      for (const [root, entry] of players) {
        if (!shown.has(root)) entry.gap = true
        else if (entry.gap) { entry.player.reset(); entry.gap = false } // back after frames without a pose: placed anew
      }
      return scene.advance(time, true)
    },
    simulated: (root) => players.get(root)?.player.simulatedShare() ?? 0,
    maxDistance(mesh, vertices) {
      const found = figureOf(mesh)
      return found ? maxDistanceOf(found.garment, vertices) : null
    },
    dispose: () => scene.dispose(),
  }
}
