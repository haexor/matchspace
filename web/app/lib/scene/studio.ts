// The studio around figures shown without the pitch: the player page, the squad page and the motion comparison. A dark room,
// sky light from above, a warm sun and a grass-coloured floor. These colours belong to the scene, not to the interface, so they
// are no theme tokens (DESIGN.md, section 8); every studio page takes them from here.
import * as THREE from 'three'

export const STUDIO = {
  background: '#161c22',
  sky: '#dfe9f5',
  ground: '#27402a',
  skyIntensity: 1.4,
  sun: '#fff3dd',
  sunIntensity: 2.2,
  floor: '#2d5a34',
  /** The two line colours of the comparison's floor grid (THREE.PolarGridHelper alternates them). */
  grid: ['#4f7a55', '#3c6443'],
} as const

/** Sets the studio background and adds its sky light and its sun (which casts shadows). The caller places the sun. */
export function addStudioLights(scene: THREE.Scene): THREE.DirectionalLight {
  scene.background = new THREE.Color(STUDIO.background)
  scene.add(new THREE.HemisphereLight(STUDIO.sky, STUDIO.ground, STUDIO.skyIntensity))
  const sun = new THREE.DirectionalLight(STUDIO.sun, STUDIO.sunIntensity)
  sun.castShadow = true
  scene.add(sun)
  return sun
}

/** A flat studio floor of the given shape (built in the xy plane, laid down on y = 0) that receives shadows. Not added to the scene. */
export function studioFloor<G extends THREE.BufferGeometry>(geometry: G): THREE.Mesh<G, THREE.MeshStandardMaterial> {
  const floor = new THREE.Mesh(geometry, new THREE.MeshStandardMaterial({ color: STUDIO.floor, roughness: 1 }))
  floor.rotation.x = -Math.PI / 2
  floor.receiveShadow = true
  return floor
}
