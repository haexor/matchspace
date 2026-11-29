// The figures of the match viewer: one group per entity (a simple capsule for a player, a ball with a ring), the
// number tags above the players, and the ball's rolling.
import * as THREE from 'three'
import { ballTexture, numberSprite } from './props'
import type { Track } from './track'

export interface Actor {
  kind: 'player' | 'ball'
  group: THREE.Group
  /** The simple figure; hit by picking. */
  body: THREE.Mesh
  label: THREE.Sprite | null
  halo: THREE.Mesh | null
}

export interface Actors {
  list: Actor[]
  ballIndex: number
  /** The bodies of the players, for picking (`userData.entity` holds the entity index). */
  pickable: THREE.Mesh[]
  dispose: () => void
}

const BALL_RADIUS = 0.11
/** Longest way (m) between two frames that still counts as rolling (a bigger step is a cut in the data). */
const MAX_ROLL_STEP = 3

/** Opacity of a number tag by the distance to the camera: readable from the full view, hidden up close (there the number is on the shirt). */
export const labelFade = (distance: number, near: number): number => THREE.MathUtils.clamp((distance - near) / (near * 0.7), 0, 1)

/** Size of a number tag: grows with the distance so that it stays readable. */
export const labelSize = (distance: number): number => Math.max(0.3, distance * 0.016)

export function createActors(scene: THREE.Scene, track: Track, marks: boolean): Actors {
  const bodyGeo = new THREE.CapsuleGeometry(0.24, 1.28, 4, 12)
  const list = track.entities.map((entity, index): Actor => {
    const group = new THREE.Group()
    let body: THREE.Mesh
    let label: THREE.Sprite | null = null
    let halo: THREE.Mesh | null = null
    if (entity.kind === 'ball') {
      body = new THREE.Mesh(new THREE.SphereGeometry(BALL_RADIUS, 24, 16), new THREE.MeshStandardMaterial({ map: ballTexture(), roughness: 0.45 }))
      body.position.y = BALL_RADIUS
      halo = new THREE.Mesh(
        new THREE.RingGeometry(0.34, 0.4, 40),
        new THREE.MeshBasicMaterial({ color: 0xffe600, transparent: true, opacity: 0.55, depthWrite: false }),
      )
      halo.rotation.x = -Math.PI / 2
      halo.position.y = 0.02
      halo.visible = marks
      group.add(halo)
    } else {
      const color = track.meta.teams[entity.team].color
      body = new THREE.Mesh(bodyGeo, new THREE.MeshStandardMaterial({ color, roughness: 0.8 }))
      body.position.y = 0.88
      body.userData.entity = index
      // without a read shirt number: ?
      label = numberSprite(entity.number == null ? '?' : entity.label ?? String(entity.number), color)
      label.visible = marks
      group.add(label)
    }
    body.castShadow = true
    group.add(body)
    scene.add(group)
    return { kind: entity.kind, group, body, label, halo }
  })
  const ballIndex = track.entities.findIndex((e) => e.kind === 'ball')

  return {
    list,
    ballIndex,
    pickable: list.filter((a) => a.kind === 'player').map((a) => a.body),
    dispose() {
      for (const actor of list) {
        actor.group.removeFromParent()
        actor.group.traverse((object) => {
          if (!(object instanceof THREE.Mesh || object instanceof THREE.Sprite)) return
          object.geometry.dispose()
          for (const material of Array.isArray(object.material) ? object.material : [object.material]) {
            if ('map' in material && material.map instanceof THREE.Texture) material.map.dispose()
            material.dispose()
          }
        })
      }
      bodyGeo.dispose()
    },
  }
}

/**
 * Number tag above a player. `posed`: the player is drawn with a pose (the tag sits above the head joint at `headY`),
 * `asBody`: as the body model (the number is on the shirt, so the tag fades out closer).
 */
export function placeLabel(label: THREE.Sprite, distance: number, posed: boolean, asBody: boolean, headY: number): void {
  const near = asBody ? 9 : 3
  const fade = labelFade(distance, near)
  const size = labelSize(distance)
  label.visible = fade > 0.01
  label.material.opacity = 0.92 * fade
  label.scale.setScalar(size)
  label.position.y = (posed ? Math.max(headY + 0.18, 0.6) : 1.95) + size * 0.6
}

/** The ball rotates with the distance travelled (the data know no spin). */
export function createBallRoller(ball: Actor | undefined) {
  const prev = new THREE.Vector3()
  const step = new THREE.Vector3()
  const axis = new THREE.Vector3()
  const turn = new THREE.Quaternion()
  let seen = false
  return function roll(): void {
    if (!ball || !ball.group.visible) {
      seen = false
      return
    }
    const p = ball.group.position
    if (seen) {
      step.subVectors(p, prev)
      const way = Math.hypot(step.x, step.z)
      if (way > 1e-4 && way < MAX_ROLL_STEP) {
        axis.set(step.z, 0, -step.x).normalize()
        ball.body.quaternion.premultiply(turn.setFromAxisAngle(axis, way / BALL_RADIUS))
      }
    }
    prev.copy(p)
    seen = true
  }
}
