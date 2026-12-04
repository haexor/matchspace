// The garment's vertex shader with cloth (025 research R5). The garment is skinned exactly as without cloth; the cloth only adds how far
// the fabric has moved from its skinned place: per cloth point that offset and the change of its normal come from a float texture per
// garment (world space), and each render vertex takes them from the three cloth points of its binding (cloth-binding.ts), weighted.
// Rebuilding the garment from the cloth mesh instead had lost what the viewer does to the skinned kit (the shorts take the shirt's weights
// under it, garment-tuck.ts) and every binding error of a coarse mesh: the shorts came through the shirt with the cloth standing still.
// `clothLevel` scales the offset; at 0 the shader is the skinning alone, so with cloth off the kit is exactly the bound one.
import * as THREE from 'three'
import type { Binding } from './cloth-binding'

/** Texels per row of a point texture. */
export const WIDTH = 64

/** A garment's cloth offsets for the shader: the offsets in the first `rows` rows, the normal changes in the next. */
export class PointTexture {
  readonly texture: THREE.DataTexture
  readonly rows: number
  private readonly data: Float32Array<ArrayBuffer>

  constructor(readonly count: number) {
    this.rows = Math.max(1, Math.ceil(count / WIDTH))
    this.data = new Float32Array(WIDTH * 2 * this.rows * 4)
    this.texture = new THREE.DataTexture(this.data, WIDTH, 2 * this.rows, THREE.RGBAFormat, THREE.FloatType)
    this.texture.minFilter = this.texture.magFilter = THREE.NearestFilter
    this.texture.generateMipmaps = false
  }

  /** Writes the offsets and the normal changes (three floats each per point). */
  write(offsets: ArrayLike<number>, normals: ArrayLike<number>): void {
    const normalsAt = WIDTH * this.rows * 4
    for (let v = 0; v < this.count; v++) {
      for (let k = 0; k < 3; k++) {
        this.data[4 * v + k] = offsets[3 * v + k]!
        this.data[normalsAt + 4 * v + k] = normals[3 * v + k]!
      }
    }
    this.texture.needsUpdate = true
  }

  dispose(): void {
    this.texture.dispose()
  }
}

/** Per garment material: the share of the cloth's offset, the point texture and world → mesh space. */
export interface ClothUniforms {
  clothLevel: { value: number }
  clothPoints: { value: THREE.Texture | null }
  clothRows: { value: number }
  clothToLocal: { value: THREE.Matrix4 }
}

export const clothUniforms = (): ClothUniforms => ({
  clothLevel: { value: 0 }, clothPoints: { value: null }, clothRows: { value: 1 }, clothToLocal: { value: new THREE.Matrix4() },
})

/** A copy of the garment geometry with the binding: the three cloth point indices and the first weight (`clothA`) and the second weight
 *  (`clothB`); the third is 1 minus the other two. */
export function boundGeometry(source: THREE.BufferGeometry, b: Binding): THREE.BufferGeometry {
  const g = source.clone(), count = b.bary.length / 3
  const a = new Float32Array(4 * count), w = new Float32Array(count)
  for (let v = 0; v < count; v++) {
    a.set([b.corners[3 * v]!, b.corners[3 * v + 1]!, b.corners[3 * v + 2]!, b.bary[3 * v]!], 4 * v)
    w[v] = b.bary[3 * v + 1]!
  }
  g.setAttribute('clothA', new THREE.BufferAttribute(a, 4))
  g.setAttribute('clothB', new THREE.BufferAttribute(w, 1))
  g.userData = { ...source.userData, cloth: true }
  return g
}

const READ = `
vec3 clothTexel(float i, int row0) {
  int k = int(i + 0.5);
  return texelFetch(clothPoints, ivec2(k % ${WIDTH}, row0 + k / ${WIDTH}), 0).xyz;
}
vec3 clothAt(int row0) {
  vec3 w = vec3(clothA.w, clothB, 1.0 - clothA.w - clothB);
  return w.x * clothTexel(clothA.x, row0) + w.y * clothTexel(clothA.y, row0) + w.z * clothTexel(clothA.z, row0);
}`

/** The vertex shader text with the cloth: declarations after `common`, the normal after `skinnormal_vertex`, the position after `skinning_vertex`. */
export function clothVertexShader(source: string): string {
  return source
    .replace('#include <common>', `#include <common>
      attribute vec4 clothA; attribute float clothB;
      uniform float clothLevel; uniform sampler2D clothPoints; uniform int clothRows; uniform mat4 clothToLocal;
      ${READ}`)
    .replace('#include <skinnormal_vertex>', `#include <skinnormal_vertex>
      if (clothLevel > 0.0) objectNormal = normalize(objectNormal + clothLevel * mat3(clothToLocal) * clothAt(clothRows));`)
    .replace('#include <skinning_vertex>', `#include <skinning_vertex>
      if (clothLevel > 0.0) transformed += clothLevel * mat3(clothToLocal) * clothAt(0);`)
}

/** Adds the cloth to a garment material (keeps an earlier onBeforeCompile). */
export function withCloth(material: THREE.Material, uniforms: ClothUniforms): void {
  const before = material.onBeforeCompile.bind(material)
  material.onBeforeCompile = (shader, renderer) => {
    before(shader, renderer)
    Object.assign(shader.uniforms, uniforms)
    shader.vertexShader = clothVertexShader(shader.vertexShader)
  }
  const key = material.customProgramCacheKey.bind(material)
  material.customProgramCacheKey = () => `${key()}-cloth`
}
