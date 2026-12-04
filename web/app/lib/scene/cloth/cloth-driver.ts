// The cloth of a viewer page (025 T025): the page's ClothScene, loaded in the background (the engine is a WebAssembly module), the
// figures that carry cloth (template.ts root.userData.cloth) and the switch. The page calls `figure` for each shown figure after setting
// its pose and `advance` once per frame after all of them; until the engine is loaded, and when it fails, the kit stays bound.
import type * as THREE from 'three'
import type { ClothFigure, ClothPlayer } from './cloth-player'
import { ClothScene } from './cloth-player'

export interface ClothDriver {
  /** A figure of the page (key: any id of it) and whether it is shown this frame; one coming back after being hidden is reset. `carry`:
   *  the motion over the ground the page took out of the figure's pose (the compare page), so the cloth still feels it. */
  figure: (key: number | string, root: THREE.Object3D, shown: boolean, carry?: { x: number, z: number }) => void
  /** A figure is gone (disposed). */
  remove: (key: number | string) => void
  /** Brings the cloth to the scene time (s), after every pose of the frame is set. */
  advance: (time: number, playing: boolean) => void
  /** The cloth switch. */
  setEnabled: (on: boolean) => void
  /** The engine is loaded and the switch on. */
  active: () => boolean
  dispose: () => void
}

export function createClothDriver({ on, onFailed, create = ClothScene.create }: { on: boolean, onFailed: (cause: unknown) => void, create?: () => Promise<ClothScene> }): ClothDriver {
  let scene: ClothScene | null = null, disposed = false, enabled = on
  const players = new Map<number | string, { player: ClothPlayer | null, root: THREE.Object3D, shown: boolean }>()
  const join = (entry: { player: ClothPlayer | null, root: THREE.Object3D, shown: boolean }) => {
    const figure = entry.root.userData.cloth as ClothFigure | undefined
    if (scene && figure && !entry.player) {
      entry.player = scene.add(figure)
      entry.player.setEnabled(enabled && entry.shown)
    }
  }
  void create().then((made) => {
    if (disposed) { made.dispose(); return }
    scene = made
    scene.setEnabled(enabled)
    for (const entry of players.values()) join(entry)
  }).catch((cause) => {
    if (disposed) return
    console.error('the cloth engine could not be loaded; the kit stays bound', cause)
    onFailed(cause)
  })
  return {
    figure(key, root, shown, carry) {
      let entry = players.get(key)
      if (!entry || entry.root !== root) {
        if (entry?.player) scene?.remove(entry.player) // the page made a new figure under the same key
        entry = { player: null, root, shown }
        players.set(key, entry)
        join(entry)
      }
      if (shown && !entry.shown) entry.player?.reset()
      entry.shown = shown
      entry.player?.setEnabled(enabled && shown)
      if (carry) entry.player?.carry.set(carry.x, 0, carry.z)
    },
    remove(key) {
      const entry = players.get(key)
      if (entry?.player) scene?.remove(entry.player)
      players.delete(key)
    },
    advance(time, playing) {
      if (scene && enabled) scene.advance(time, playing)
    },
    setEnabled(value) {
      enabled = value
      scene?.setEnabled(value)
      for (const entry of players.values()) entry.player?.setEnabled(value && entry.shown)
    },
    active: () => scene !== null && enabled,
    dispose() {
      disposed = true
      scene?.dispose()
      scene = null
      players.clear()
    },
  }
}
