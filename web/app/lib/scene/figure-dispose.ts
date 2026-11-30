// Releasing one body figure (template.ts, avatar.js) when a page replaces or removes it. A figure is a SkeletonUtils clone of its template:
// geometries, textures and the template's own materials are shared with every other figure of that template and stay; what the figure made
// for itself (materials, skeletons with their bone textures, the shirt number texture, cloned garments) goes.
import type * as THREE from 'three'

/** What `disposeFigure` must leave alone or release beyond the materials and skeletons it finds under the root. */
export interface FigureResources {
  /** Materials shared with other figures (the template's own, caches of the factory): never disposed. */
  shared: ReadonlySet<THREE.Material>
  /** Textures the figure created for itself (shirt number). */
  textures?: readonly THREE.Texture[]
  /** Geometries the figure created for itself (cloned garments of the previous figure). */
  geometries?: readonly THREE.BufferGeometry[]
}

/** Takes the figure out of the scene and disposes every material under `root` that is not shared, its skeletons and the given textures and geometries. */
export function disposeFigure(root: THREE.Object3D, own: FigureResources): void {
  root.removeFromParent()
  const materials = new Set<THREE.Material>(), skeletons = new Set<THREE.Skeleton>()
  root.traverse((o) => {
    const mesh = o as THREE.Mesh
    if (!mesh.isMesh) return
    for (const m of Array.isArray(mesh.material) ? mesh.material : [mesh.material]) if (!own.shared.has(m)) materials.add(m)
    const skinned = o as THREE.SkinnedMesh
    if (skinned.isSkinnedMesh) skeletons.add(skinned.skeleton)
  })
  for (const m of materials) m.dispose()
  for (const s of skeletons) s.dispose()
  for (const t of own.textures ?? []) t.dispose()
  for (const g of own.geometries ?? []) g.dispose()
}
