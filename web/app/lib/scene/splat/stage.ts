// What a photorealistic scene needs of the page or application that draws it.
import type * as THREE from 'three'

export interface SceneStage {
  renderer: THREE.WebGLRenderer
  scene: THREE.Scene
  camera: THREE.PerspectiveCamera
  /** Run `fn` when the stage is torn down. */
  onDispose: (fn: () => void) => void
  /** Run `fn` after the renderer changed its size. */
  onResize: (fn: () => void) => void
}
