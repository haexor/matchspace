import type * as THREE from 'three'

export declare function createBallTrail(options: {
  scene: THREE.Object3D
  sample: (ballIndex: number, frame: number, out: THREE.Vector3) => boolean
  ballIndex: number
  fps: number
  enabled?: boolean
}): { update(frame?: number, camera?: THREE.Camera): void }
