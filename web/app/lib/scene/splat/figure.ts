// One figure of splats in the scene: its data on the graphics card, its pose, and the soft shadow under it.
import * as THREE from 'three'
import { BONES, FRAME_VALUES } from './files'
import type { FigureData, Level } from './files'
import { ROW, splatMaterial } from './material'

export interface LevelData {
  placeAndColour: Uint32Array
  covariance: Uint16Array
  boneAndWeight: Uint32Array
  rows: number
}

/** The arrays of a level in the layout of the textures: ROW splats per row, the covariance on two texels each. */
export function packLevel(level: Level): LevelData {
  const rows = Math.ceil(level.n / ROW)
  const placeAndColour = new Uint32Array(ROW * rows * 4)
  const covariance = new Uint16Array(ROW * rows * 2 * 4)
  const boneAndWeight = new Uint32Array(ROW * rows * 2)
  const place = new Uint32Array(level.position.buffer, level.position.byteOffset, level.n * 3) // the floats' bits
  const four = (a: Uint8Array, i: number) => (a[i * 4]! | (a[i * 4 + 1]! << 8) | (a[i * 4 + 2]! << 16) | (a[i * 4 + 3]! << 24)) >>> 0
  for (let i = 0; i < level.n; i++) {
    for (let k = 0; k < 3; k++) {
      placeAndColour[i * 4 + k] = place[i * 3 + k]!
      covariance[i * 8 + k] = level.covariance[i * 6 + k]!
      covariance[i * 8 + 4 + k] = level.covariance[i * 6 + 3 + k]!
    }
    placeAndColour[i * 4 + 3] = four(level.colour, i)
    boneAndWeight[i * 2] = four(level.bone, i)
    boneAndWeight[i * 2 + 1] = four(level.weight, i)
  }
  return { placeAndColour, covariance, boneAndWeight, rows }
}

function dataTexture(data: Uint32Array | Uint16Array | Float32Array, width: number, height: number, format: THREE.PixelFormat, type: THREE.TextureDataType, internal: THREE.PixelFormatGPU) {
  const texture = new THREE.DataTexture(data as Uint32Array<ArrayBuffer>, width, height, format, type)
  texture.internalFormat = internal
  texture.minFilter = texture.magFilter = THREE.NearestFilter
  texture.needsUpdate = true
  return texture
}

function levelTextures(level: Level) {
  const { placeAndColour, covariance, boneAndWeight, rows } = packLevel(level)
  return {
    placeAndColour: dataTexture(placeAndColour, ROW, rows, THREE.RGBAIntegerFormat, THREE.UnsignedIntType, 'RGBA32UI'),
    covariance: dataTexture(covariance, ROW, rows * 2, THREE.RGBAFormat, THREE.HalfFloatType, 'RGBA16F'),
    boneAndWeight: dataTexture(boneAndWeight, ROW, rows, THREE.RGIntegerFormat, THREE.UnsignedIntType, 'RG32UI'),
  }
}

export type Figure = ReturnType<typeof createFigure>

export function createFigure(data: FigureData, viewport: THREE.Vector2, light: number) {
  const pose = new Float32Array(FRAME_VALUES)
  const poseTexture = dataTexture(pose, 3, BONES, THREE.RGBAFormat, THREE.FloatType, 'RGBA32F')
  const most = Math.max(...data.counts) // a coarser level can keep more splats than the finest
  const geometry = new THREE.InstancedBufferGeometry()
  geometry.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 1, -1, 1, 1, -1, 1]), 2))
  geometry.setIndex([0, 1, 2, 0, 2, 3])
  const order = new THREE.InstancedBufferAttribute(new Uint32Array(most), 1)
  order.setUsage(THREE.DynamicDrawUsage)
  geometry.setAttribute('order', order)
  geometry.instanceCount = 0
  geometry.boundingSphere = new THREE.Sphere(new THREE.Vector3(), Infinity) // three cannot find one from corners in two dimensions
  const material = splatMaterial(viewport, poseTexture, light)
  const mesh = new THREE.Mesh(geometry, material)
  mesh.frustumCulled = false // the crowd knows where the figure is, the geometry does not
  const textures = new Map<number, ReturnType<typeof levelTextures>>()
  const hip = new THREE.Vector3()

  return {
    id: data.id,
    mesh,
    data,
    /** Hip of the current pose, at the height of 1 m. */
    hip,
    pose,
    /** Drawn level, null before the first sorting. */
    level: null as number | null,
    /** The level wanted for its size, which may still be on the way: the choice sticks to this, not to what is drawn meanwhile. */
    wanted: null as number | null,
    /** A second list of indices: the worker fills one while the other is drawn. */
    spare: new Uint32Array(most) as Uint32Array<ArrayBuffer> | null,

    /** Whether the movement around the (fractional) frame t is there; asks for it. */
    ready(t: number): boolean {
      const a = Math.min(data.frames - 1, Math.max(0, Math.floor(t)))
      const b = Math.min(data.frames - 1, a + 1)
      data.movement.want(a).catch(() => {}) // reported where it is fetched
      if (b !== a) data.movement.want(b).catch(() => {})
      return data.movement.at(a) !== null && data.movement.at(b) !== null
    },

    /** Pose of the (fractional) frame t. While its movement is still on the way the figure stays as it is. */
    setTime(t: number): void {
      if (!this.ready(t)) return
      const a = Math.min(data.frames - 1, Math.max(0, Math.floor(t)))
      const b = Math.min(data.frames - 1, a + 1)
      const s = Math.min(1, Math.max(0, t - a))
      const [before, after] = [data.movement.at(a)!, data.movement.at(b)!]
      for (let i = 0; i < FRAME_VALUES; i++) pose[i] = before[i]! * (1 - s) + after[i]! * s
      poseTexture.needsUpdate = true
      const [from, to] = [data.hip[a]!, data.hip[b]!]
      hip.set(from[0] * (1 - s) + to[0] * s, 1, from[1] * (1 - s) + to[1] * s)
    },

    /** Draws `level` in the order the worker found; the list drawn until now becomes the spare one. */
    show(level: number, indices: Uint32Array<ArrayBuffer>): void {
      this.spare = order.array as Uint32Array<ArrayBuffer>
      order.array = indices
      const n = data.counts[level]!
      order.clearUpdateRanges()
      order.addUpdateRange(0, n)
      order.needsUpdate = true
      geometry.instanceCount = n
      this.level = level
      let own = textures.get(level)
      if (!own) textures.set(level, own = levelTextures(data.levels[level]!))
      for (const [name, texture] of Object.entries(own)) material.uniforms[name]!.value = texture
    },

    dispose(): void {
      for (const own of textures.values()) for (const texture of Object.values(own)) texture.dispose()
      poseTexture.dispose()
      geometry.dispose()
      material.dispose()
    },
  }
}
