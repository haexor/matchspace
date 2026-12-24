// The cloth of a viewer page (025 T025): the page's cloth (in a worker, cloth-worker-scene.ts), loaded in the background, the
// figures that carry cloth (template.ts root.userData.cloth) and the switch. The page calls `figure` for each shown figure after setting
// its pose and `advance` once per frame after all of them; until the engine is loaded, and when it fails, the kit stays bound. With a
// `limit` only that many players largest on screen are simulated (cloth-lod.ts, US3), fewer when the measured cost of the cloth does not
// fit them (cloth-budget.ts); the others blend to the bound kit.
import * as THREE from 'three'
import type { ClothFigure, ClothPlayer, ClothScenes } from './cloth-player'
import { createPageCloth } from './cloth-worker-scene'
import { PlayerBudget } from './cloth-budget'
import { blendLevel, chooseSimulated, screenSizes } from './cloth-lod'

export interface ClothDriver {
  /** A figure of the page (key: any id of it) and whether it is shown this frame; one coming back after being hidden is reset. `carry`:
   *  the motion over the ground the page took out of the figure's pose (the compare page), so the cloth still feels it. */
  figure: (key: number | string, root: THREE.Object3D, shown: boolean, carry?: { x: number, z: number }) => void
  /** A figure is gone (disposed). */
  remove: (key: number | string) => void
  /** Brings the cloth to the scene time (s), after every pose of the frame is set; `camera` chooses the players simulated under the limit. */
  advance: (time: number, playing: boolean, camera?: THREE.Camera) => void
  /** The cloth switch. */
  setEnabled: (on: boolean) => void
  /** The engine is loaded and the switch on. */
  active: () => boolean
  dispose: () => void
}

interface Entry {
  player: ClothPlayer | null
  root: THREE.Object3D
  shown: boolean
  /** Chosen for simulation (within the limit), and the blend level towards it (cloth-lod.ts). */
  wanted: boolean
  level: number
}

const hipsOf = (entry: Entry) => new THREE.Vector3().setFromMatrixPosition((entry.root.userData.cloth as ClothFigure).shirt.skeleton.bones[0]!.matrixWorld)

export function createClothDriver({ on, onFailed, create = createPageCloth, limit = Infinity, now = () => performance.now() / 1000 }: {
  on: boolean, onFailed: (cause: unknown) => void, create?: () => Promise<ClothScenes>,
  /** At most this many players are chosen for simulation (largest on screen; without a camera, the first shown players), fewer when the
   *  cloth's measured cost does not fit them. Players leaving the chosen set keep simulating during the roughly 0.3 s blend-out. */
  limit?: number
  /** Wall clock (s) of the blends: they also run while the scene is paused. */
  now?: () => number
}): ClothDriver {
  let scene: ClothScenes | null = null, disposed = false, enabled = on, chosen = new Set<number | string>(), last: number | null = null
  const players = new Map<number | string, Entry>(), budget = new PlayerBudget(limit)
  /** The limit in force, on the page as `<html data-cloth-players>` (for measuring in a browser). */
  const publish = (value: number | null) => {
    if (typeof document === 'undefined') return
    if (value === null) delete document.documentElement.dataset.clothPlayers
    else document.documentElement.dataset.clothPlayers = String(value)
  }
  /** The player's cloth simulated while it is wanted or still blending out; off at once when the player is hidden or the switch off. */
  const apply = (entry: Entry) => {
    if (!entry.player) return
    entry.player.setEnabled(enabled && entry.shown && (entry.wanted || entry.level > 0))
    entry.player.setLevel(entry.level)
  }
  const join = (entry: Entry) => {
    const figure = entry.root.userData.cloth as ClothFigure | undefined
    if (scene && figure && !entry.player) {
      entry.player = scene.add(figure)
      apply(entry)
    }
  }
  void create().then((made) => {
    if (disposed) { made.dispose(); return }
    scene = made
    scene.onFailed = (cause) => { if (!disposed) onFailed(cause) }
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
        entry = { player: null, root, shown, wanted: limit === Infinity, level: limit === Infinity ? 1 : 0 }
        players.set(key, entry)
        join(entry)
      }
      if (shown && !entry.shown) entry.player?.reset()
      entry.shown = shown
      if (!shown) { entry.wanted = limit === Infinity; entry.level = entry.wanted ? 1 : 0 } // back in view: blends in anew under a limit
      apply(entry)
      if (carry) entry.player?.carry.set(carry.x, 0, carry.z)
    },
    remove(key) {
      const entry = players.get(key)
      if (entry?.player) scene?.remove(entry.player)
      players.delete(key)
    },
    advance(time, playing, camera) {
      const at = now(), dt = last === null ? 0 : Math.min(0.1, at - last)
      last = at
      if (!scene || !enabled) return
      if (limit !== Infinity) {
        const cap = budget.update(scene.stepCost(), scene.stepBudget, at), hips = new Map<number | string, THREE.Vector3>()
        publish(cap)
        for (const [key, entry] of players) if (entry.player && entry.shown) hips.set(key, hipsOf(entry))
        chosen = camera ? chooseSimulated(screenSizes(camera, hips), chosen, cap) : new Set([...hips.keys()].slice(0, cap))
        for (const [key, entry] of players) {
          entry.wanted = chosen.has(key)
          entry.level = blendLevel(entry.level, entry.wanted, dt)
          apply(entry)
        }
      }
      scene.advance(time, playing)
    },
    setEnabled(value) {
      const retrying = value && !enabled
      enabled = value
      scene?.setEnabled(value)
      for (const entry of players.values()) {
        if (retrying) entry.player?.retry()
        apply(entry)
      }
    },
    active: () => scene !== null && enabled,
    dispose() {
      disposed = true
      publish(null)
      scene?.dispose()
      scene = null
      players.clear()
    },
  }
}
