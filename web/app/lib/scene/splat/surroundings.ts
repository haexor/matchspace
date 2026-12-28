// The pitch and what is around it in a photorealistic scene: pictures from the video on the ground and on walls, goals and railing.
// The pictures hold display colours, so nothing here is lit or tone mapped.
import * as THREE from 'three'
import { loadPicture } from './files'
import type { PhotorealScene, Point2 } from './files'

/** Everything here is drawn before the figures, which do not write depth, from the ground up. */
const ORDER = { beyond: -10, near: -9.5, ground: -9, wall: -8, rail: -3, goal: -2 } as const
const GOAL = { width: 7.32, height: 2.44, post: 0.12 } as const
const RAIL_RADIUS = 0.024
/** Grain (grey levels) that keeps the smooth picture of the ground from looking like plastic near by. */
const GRAIN = 20
const GROUND_PIXELS_PER_METRE = 32
const PAVING = '#787569'

export interface Surroundings {
  /** Shows or hides everything beyond the pitch (walls, ground on the camera side, railing). */
  setVisible: (on: boolean) => void
  dispose: () => void
}

/** Centre, length and turn of an upright picture between two points on the ground. */
export function wallPlace(from: Point2, to: Point2): { x: number, z: number, length: number, turn: number } {
  const [dx, dz] = [to[0] - from[0], to[1] - from[1]]
  return { x: (from[0] + to[0]) / 2, z: (from[1] + to[1]) / 2, length: Math.hypot(dx, dz), turn: Math.atan2(-dz, dx) }
}

/** Places x of the posts of a railing along a pitch of this length; `first` is one of them. */
export function posts(length: number, first: number, distance: number): number[] {
  const start = -length / 2 + (((first + length / 2) % distance) + distance) % distance
  return Array.from({ length: Math.floor((length / 2 - start) / distance + 1e-6) + 1 }, (_, i) => start + i * distance)
}

function withGrain(picture: HTMLImageElement, width: number, height: number, most: number): HTMLCanvasElement {
  const scale = Math.min(GROUND_PIXELS_PER_METRE, most / width, most / height)
  const canvas = document.createElement('canvas')
  canvas.width = Math.round(width * scale)
  canvas.height = Math.round(height * scale)
  const context = canvas.getContext('2d', { willReadFrequently: true })
  if (!context) throw new Error('the ground cannot be drawn: no 2D canvas')
  context.drawImage(picture, 0, 0, canvas.width, canvas.height)
  const image = context.getImageData(0, 0, canvas.width, canvas.height)
  const { data } = image
  for (let i = 0; i < data.length; i += 4) {
    const grain = (Math.random() - 0.5) * GRAIN
    data[i]! += grain
    data[i + 1]! += grain
    data[i + 2]! += grain * 0.6
  }
  context.putImageData(image, 0, 0)
  return canvas
}

export async function createSurroundings(scene: THREE.Scene, base: string, description: PhotorealScene, renderer: THREE.WebGLRenderer, fetchFn: typeof fetch = fetch): Promise<Surroundings> {
  const { pitch, surroundings } = description
  const trash: Array<{ dispose: () => void }> = []
  const beyond = new THREE.Group()
  const keep = <T extends { dispose: () => void }>(thing: T): T => {
    trash.push(thing)
    return thing
  }
  const add = (parent: THREE.Object3D, geometry: THREE.BufferGeometry, material: THREE.Material, order: number) => {
    const mesh = new THREE.Mesh(keep(geometry), material)
    mesh.renderOrder = order
    parent.add(mesh)
    return mesh
  }
  const plain = (parameters: THREE.MeshBasicMaterialParameters) => keep(new THREE.MeshBasicMaterial({ toneMapped: false, ...parameters }))
  const shown = (texture: THREE.Texture) => {
    texture.colorSpace = THREE.SRGBColorSpace
    texture.anisotropy = renderer.capabilities.getMaxAnisotropy()
    return keep(texture)
  }
  const picture = async (file: string) => {
    const texture = new THREE.Texture(await loadPicture(base + file, fetchFn))
    texture.needsUpdate = true
    return shown(texture)
  }
  const flat = (width: number, depth: number) => new THREE.PlaneGeometry(width, depth).rotateX(-Math.PI / 2)

  const { margin, file } = pitch.ground
  const [width, depth] = [pitch.length + margin.left + margin.right, pitch.width + margin.far + margin.near]
  const image = await loadPicture(base + file, fetchFn)
  const ground = shown(new THREE.CanvasTexture(withGrain(image, width, depth, renderer.capabilities.maxTextureSize)))
  add(scene, flat(width, depth), plain({ map: ground }), ORDER.ground).position.set((margin.right - margin.left) / 2, 0, (margin.near - margin.far) / 2)

  add(beyond, flat(400, 400), plain({ color: PAVING }), ORDER.beyond).position.y = -0.05
  if (surroundings.near) {
    const { near } = surroundings
    const { x, z } = wallPlace(near.from, near.to)
    const map = await picture(near.file)
    add(beyond, flat(Math.abs(near.to[0] - near.from[0]), Math.abs(near.to[1] - near.from[1]) + 0.06), plain({ map }), ORDER.near).position.set(x, -0.004, z)
  }
  await Promise.all(surroundings.walls.map(async (wall) => {
    const map = await picture(wall.file)
    const { x, z, length, turn } = wallPlace(wall.from, wall.to)
    const mesh = add(beyond, new THREE.PlaneGeometry(length, wall.height), plain({ map, transparent: true, side: THREE.DoubleSide, depthWrite: false }), ORDER.wall)
    mesh.position.set(x, wall.height / 2, z)
    mesh.rotation.y = turn
  }))
  if (surroundings.rail) {
    const { rail } = surroundings
    const metal = plain({ color: '#b8bdc2' })
    const bar = add(beyond, new THREE.CylinderGeometry(RAIL_RADIUS, RAIL_RADIUS, pitch.length, 8), metal, ORDER.rail)
    bar.rotation.z = Math.PI / 2
    bar.position.set(0, rail.height, rail.y)
    const places = posts(pitch.length, rail.first, rail.post)
    const upright = new THREE.InstancedMesh(keep(new THREE.CylinderGeometry(RAIL_RADIUS, RAIL_RADIUS, rail.height, 8)), metal, places.length)
    places.forEach((x, i) => upright.setMatrixAt(i, new THREE.Matrix4().makeTranslation(x, rail.height / 2, rail.y)))
    upright.renderOrder = ORDER.rail
    beyond.add(keep(upright))
  }
  const white = plain({ color: '#eeeeee' })
  for (const side of [-1, 1]) {
    for (const [height, span, y, z] of [[GOAL.height, GOAL.post, GOAL.height / 2, -(GOAL.width + GOAL.post) / 2], [GOAL.height, GOAL.post, GOAL.height / 2, (GOAL.width + GOAL.post) / 2],
      [GOAL.post, GOAL.width + 2 * GOAL.post, GOAL.height, 0]] as const) {
      add(scene, new THREE.BoxGeometry(GOAL.post, height, span), white, ORDER.goal).position.set((side * pitch.length) / 2, y, z)
    }
  }
  scene.add(beyond)
  scene.background = new THREE.Color(surroundings.sky)

  return {
    setVisible: (on) => { beyond.visible = on },
    dispose: () => { for (const thing of trash.splice(0)) thing.dispose() },
  }
}
