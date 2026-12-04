// The cloth of a template figure (025 T024): the template's cloth meshes (Cloth_* nodes, tools/template_cloth.py) are taken out of the
// figure (they are never drawn), the worn shirt and the shorts get geometries carrying their binding to them (cloth-binding.ts, shared by
// every figure with the same geometries) and the cloth in their shader (cloth-material.ts, off until a ClothScene moves them).
import type * as THREE from 'three'
import { bindVertices, restCloth, restOf } from './cloth-binding'
import type { Binding, RestCloth } from './cloth-binding'
import { boundGeometry, clothUniforms, withCloth } from './cloth-material'
import type { ClothFigure, ClothGarment } from './cloth-player'
import type { ClothMesh } from './cloth-world'

/** The render garment each cloth node belongs to. */
export const CLOTH_OF: Record<string, string> = { Garment_shirt: 'Cloth_shirt', Garment_shirtLong: 'Cloth_shirtLong', Garment_shorts: 'Cloth_shorts' }

export const isClothNode = (o: THREE.Object3D): boolean => o.name.startsWith('Cloth_')

/** A cloth node's mesh in the rest space with weights and maximum distances, once per geometry. */
const meshes = new WeakMap<THREE.BufferGeometry, { rest: RestCloth, mesh: ClothMesh }>()
function clothMeshOf(node: THREE.SkinnedMesh): { rest: RestCloth, mesh: ClothMesh } {
  const cached = meshes.get(node.geometry)
  if (cached) return cached
  const g = node.geometry, rest = restCloth(node), count = rest.positions.length / 3
  const joints = Uint16Array.from(g.getAttribute('skinIndex').array as ArrayLike<number>)
  const weights = Float32Array.from(g.getAttribute('skinWeight').array as ArrayLike<number>)
  for (let v = 0; v < count; v++) {
    const sum = weights[4 * v]! + weights[4 * v + 1]! + weights[4 * v + 2]! + weights[4 * v + 3]! || 1
    for (let k = 0; k < 4; k++) weights[4 * v + k]! /= sum
  }
  const max = g.getAttribute('_maxdist')
  const maxDistance = max ? Float32Array.from(max.array as ArrayLike<number>) : new Float32Array(count)
  const out = { rest, mesh: { positions: rest.positions, indices: rest.indices, joints, weights, maxDistance } }
  meshes.set(node.geometry, out)
  return out
}

/** Bound geometry per render geometry and cloth geometry. */
const bound = new WeakMap<THREE.BufferGeometry, WeakMap<THREE.BufferGeometry, { binding: Binding, geometry: THREE.BufferGeometry }>>()
function boundOf(render: THREE.SkinnedMesh, cloth: THREE.SkinnedMesh, own: RestCloth) {
  let byCloth = bound.get(render.geometry)
  if (!byCloth) bound.set(render.geometry, (byCloth = new WeakMap()))
  let entry = byCloth.get(cloth.geometry)
  if (!entry) {
    const rest = restOf(render), binding = bindVertices(rest.positions, own)
    entry = { binding, geometry: boundGeometry(render.geometry, binding) }
    byCloth.set(cloth.geometry, entry)
  }
  return entry
}

function garment(render: THREE.SkinnedMesh, node: THREE.SkinnedMesh): ClothGarment {
  const { rest, mesh } = clothMeshOf(node)
  const { binding, geometry } = boundOf(render, node, rest)
  if (geometry !== render.geometry) render.geometry = geometry
  const uniforms = clothUniforms()
  withCloth(render.material as THREE.Material, uniforms)
  return { render, mesh, skeleton: node.skeleton, binding, uniforms }
}

/**
 * The cloth of a figure from its worn render garments and the template's cloth nodes, or null when the template has none for the worn
 * shirt (a template built before the cloth). The render garments get their bound geometry and the cloth in their material.
 */
export function attachCloth(root: THREE.Object3D, worn: ReadonlyMap<string, THREE.SkinnedMesh>, nodes: ReadonlyMap<string, THREE.SkinnedMesh>): ClothFigure | null {
  const shirtMesh = worn.get('Garment_shirt') ?? worn.get('Garment_shirtLong')
  const shirtNode = shirtMesh && nodes.get(CLOTH_OF[shirtMesh.name]!)
  if (!shirtMesh || !shirtNode) return null
  const shirt = garment(shirtMesh, shirtNode)
  const shortsMesh = worn.get('Garment_shorts'), shortsNode = nodes.get('Cloth_shorts')
  const shorts = shortsMesh && shortsNode ? garment(shortsMesh, shortsNode) : null
  return { root, shirt, shorts }
}
