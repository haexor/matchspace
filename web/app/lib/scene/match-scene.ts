// The match viewer's scene: pitch, figures, skeletons or body models, ball trail, cameras and picking. Imperative and
// not reactive: Vue reaches it through the returned functions and hears back through the callbacks (when a displayed
// value changes only, never per frame).
import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import type { AvatarFactory, Looks } from '~/composables/useSceneAssets'
import type { Stage } from '~/composables/useThreeStage'
import { LEVELS } from './quality'
import type { Quality } from './quality'
import type { CameraMode, LookMode, MatchQuery } from '~/lib/query'
import { createBallTrail } from './ball-trail'
import type { CameraPath } from './camera-path'
import { createContactShadows } from './contact-shadows'
import type { FidelityScene } from './fidelity-hook'
import { createLighting } from './lighting'
import { createBallRoller, createActors, placeLabel } from './match-actors'
import { CAMERA_FOV, createCameraRig } from './match-camera'
import type { PovPose } from './match-camera'
import { createPitchNavigation } from './pitch-navigation'
import type { MatchState } from './match-options'
import { createShadowFit } from './match-shadow'
import { createSkeletons } from './match-skeleton'
import { buildStadium } from './stadium'
import { createClothDriver } from './cloth/cloth-driver'
import { CLOTH_PLAYERS } from './cloth/cloth-lod'
import type { Track } from './track'

export interface MatchSceneOptions {
  /** Directory url of the scene data. */
  base: string
  looks: Looks
  /** The body model factory once loaded; null (or a failure that was reported) leaves the players as skeletons. */
  avatars: Promise<AvatarFactory | null>
  query: Pick<MatchQuery, 't' | 'player' | 'mode' | 'look' | 'zoom' | 'orbit' | 'tilt' | 'topView' | 'labels' | 'trail'> & { quality?: Quality, sky?: boolean }
  /** fidelity=1 (tools/fidelity_report.py): the camera is set from outside, controls, follow camera and ball spin stay still, so that a
   *  frame is a pure function of (frame, camera, pass, shift); `pending` counts texture loads still running. */
  fidelity?: { pending: () => number } | null
  /** The cloth of the kit (feature 025): whether it starts on and what to do when its engine cannot be loaded; null or missing: the kit
   *  stays bound (the level does not offer it, or the fidelity report, whose frames must not depend on the frames before). */
  cloth?: { on: boolean, onFailed: (cause: unknown) => void } | null
  /** The broadcast camera of the scene (camera-path.ts); null or missing: the `broadcast` mode is not offered and falls back to `free`. */
  cameraPath?: CameraPath | null
}

export interface MatchSceneCallbacks {
  /** The rounded frame changed (also while jumping or playing). */
  onFrame: (frame: number) => void
  /** Playing, camera mode, selected player, look or speed changed. */
  onChange: (state: MatchState) => void
}

type Avatar = ReturnType<AvatarFactory['create']>

export interface MatchScene {
  /** Advances the time by `dt` seconds (when playing) and draws the frame; the stage renders after it. */
  update: (dt: number) => void
  /** Jumps to a (fractional) frame; reaching the end stops playback. */
  setTime: (frame: number) => void
  /** Current time as a fractional frame. */
  time: () => number
  setPlaying: (on: boolean) => void
  /** Play or pause; starts from the beginning at the end. */
  togglePlay: () => void
  /** Jumps by seconds of scene time. */
  seekBy: (seconds: number) => void
  /** Pauses and steps by whole frames. */
  step: (frames: number) => void
  setSpeed: (speed: number) => void
  /** Selects the player with this entity index (-1: none). */
  select: (index: number) => void
  setMode: (mode: CameraMode) => void
  setLook: (look: LookMode) => void
  /** The cloth switch (no effect where the scene has no cloth). */
  setCloth: (on: boolean) => void
  /** Tactical view from above. */
  topView: () => void
  /** Body models by entity index, created on a figure's first appearance (read by tools/avatar_bake.py). */
  avatars: Map<number, Avatar>
  /** The fidelity report's handle (fidelity=1 only). */
  fidelity: FidelityScene | null
}

/** How far beyond the lines the free camera's centre may go (metres). */
const PITCH_MARGIN = 5

/** A pointer movement of more than this (pixels, summed over both axes) is a drag, not a click. */
const DRAG_PIXELS = 4

export function createMatchScene(stage: Stage, track: Track, options: MatchSceneOptions, callbacks: MatchSceneCallbacks): MatchScene {
  const { renderer, scene, camera } = stage
  const { fps, frames } = track.meta
  const q = options.query
  const jointIndex = track.jointIndex

  // ---------- Light, pitch, figures ----------
  const shadowMap = Math.min(renderer.capabilities.maxTextureSize, window.innerWidth < 800 ? 2048 : 4096, LEVELS[q.quality ?? 'standard'].shadowMap)
  const sky = (q.sky ?? true) && LEVELS[q.quality ?? 'standard'].effects.sky
  const lighting = createLighting(scene, track.meta, { fog: { near: 70, far: 420 }, skyDome: true, shadow: { mapSize: shadowMap, far: 400 }, sky: sky ? renderer : null })
  stage.setGrade?.(lighting.light.grade) // the colour grade fitted against the video (tools/light_grade.py), if the scene has one
  const fitShadow = createShadowFit(lighting, shadowMap)
  const { backdropWalls } = buildStadium({ renderer, scene, meta: track.meta, base: options.base, groundLight: lighting.groundLight, physicalGround: sky })

  camera.position.set(0, 38, 62)
  const controls = new OrbitControls(camera, renderer.domElement)
  controls.target.set(0, 0, 0)
  controls.maxPolarAngle = Math.PI / 2 - 0.02
  controls.minDistance = 2
  controls.maxDistance = 250

  const actors = createActors(scene, track, q.labels)
  const ballIndex = actors.ballIndex
  const ballTrail = createBallTrail({ scene, sample: track.sample, ballIndex, fps, enabled: q.trail })
  const roll = createBallRoller(actors.list[ballIndex])
  const skeletons = createSkeletons(scene, track)
  const contactShadows = createContactShadows(scene, track.playerSlots.size, jointIndex)
  const rig = createCameraRig(camera, controls, track, ballIndex, q)
  const jointPos = track.joints.map(() => new THREE.Vector3())
  const pov: PovPose = { posed: false, head: new THREE.Vector3(), nose: new THREE.Vector3() }

  const marker = new THREE.Mesh(
    new THREE.RingGeometry(0.5, 0.58, 48),
    new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.8, depthWrite: false }),
  )
  marker.rotation.x = -Math.PI / 2
  marker.visible = false
  scene.add(marker)

  // Body models: one per player, created on first appearance. Until the model is loaded (or if it is missing),
  // the players appear as a stick skeleton.
  let factory: AvatarFactory | null = null
  const avatars = new Map<number, Avatar>()
  void options.avatars.then((loaded) => { factory = loaded })
  const fidelity = options.fidelity ?? null
  const cameraPath = options.cameraPath ?? null
  const cloth = options.cloth && !fidelity ? createClothDriver({ ...options.cloth, limit: CLOTH_PLAYERS }) : null
  const trial = { dx: 0, dy: 0, hidden: false } // fidelity: shift of every player (pitch metres), players and ball hidden
  const ahead = new THREE.Vector3()

  // ---------- State ----------
  const tmp = new THREE.Vector3()
  const state: MatchState = { playing: false, mode: 'free', selected: -1, look: q.look, speed: 1 }
  let t = 0
  let reportedFrame = -1
  const emit = () => callbacks.onChange({ ...state })

  function setTime(frame: number): void {
    t = Math.min(frames - 1, Math.max(0, frame))
    if (t >= frames - 1) setPlaying(false)
  }
  function setPlaying(on: boolean): void {
    if (state.playing === on) return
    state.playing = on
    emit()
  }
  function select(index: number): void {
    state.selected = index
    rig.selectionChanged()
    emit()
  }
  function setMode(wanted: CameraMode): void {
    const mode = wanted === 'broadcast' && !cameraPath ? 'free' : wanted
    if ((state.mode === 'broadcast' || state.mode === 'fp') && mode !== state.mode) {
      // the free camera goes on around the ground this one looked at, instead of jumping back to its old target
      camera.getWorldDirection(ahead)
      ahead.y = Math.min(ahead.y, -camera.position.y / 60) // at most about 60 m away, also for a view to the horizon
      controls.target.copy(camera.position).addScaledVector(ahead, -camera.position.y / ahead.y)
    }
    state.mode = mode
    if ((mode === 'follow' || mode === 'fp') && state.selected < 0) {
      select(actors.list.findIndex((a, i) => a.kind === 'player' && track.sample(i, t, tmp)))
    }
    controls.enabled = mode === 'free' || mode === 'follow'
    rig.modeChanged()
    camera.fov = CAMERA_FOV[mode] ?? camera.fov
    camera.updateProjectionMatrix()
    emit()
  }
  function topView(): void {
    setMode('free')
    rig.topView()
  }

  const navigation = fidelity ? null : createPitchNavigation(camera, controls, renderer.domElement, {
    bounds: { x: track.length / 2 + PITCH_MARGIN, z: track.width / 2 + PITCH_MARGIN },
    mode: () => state.mode,
    release: () => setMode('free'),
  })

  // ---------- Pointer: a click selects a player; in first person dragging looks around ----------
  const raycaster = new THREE.Raycaster()
  const canvas = renderer.domElement
  let down: { x: number, y: number, moved: boolean } | null = null
  const onDown = (e: PointerEvent) => {
    if (e.isPrimary) down = { x: e.clientX, y: e.clientY, moved: false }
    else if (down) down.moved = true // a second finger: not a tap
  }
  const onMove = (e: PointerEvent) => {
    if (!down || !e.isPrimary) return
    if (Math.abs(e.clientX - down.x) + Math.abs(e.clientY - down.y) > DRAG_PIXELS) down.moved = true
    if (state.mode === 'fp' && e.buttons) rig.look(e.movementX, e.movementY)
  }
  const onCancel = () => { down = null }
  const onUp = (e: PointerEvent) => {
    if (!e.isPrimary) return
    if (down && !down.moved && e.target === canvas) {
      const r = canvas.getBoundingClientRect()
      const ndc = new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1)
      raycaster.setFromCamera(ndc, camera)
      const hit = raycaster.intersectObjects(actors.pickable.filter((m) => m.parent?.visible))[0] // figures that are hidden cannot be hit
      if (hit) {
        select(Number(hit.object.userData.entity))
        if (state.mode === 'free') setMode('follow')
      }
    }
    down = null
  }
  canvas.addEventListener('pointerdown', onDown)
  window.addEventListener('pointermove', onMove)
  window.addEventListener('pointerup', onUp)
  window.addEventListener('pointercancel', onCancel)

  stage.onDispose(() => {
    canvas.removeEventListener('pointerdown', onDown)
    window.removeEventListener('pointermove', onMove)
    window.removeEventListener('pointerup', onUp)
    window.removeEventListener('pointercancel', onCancel)
    navigation?.dispose()
    controls.dispose()
    actors.dispose()
    skeletons?.dispose()
    cloth?.dispose()
    for (const avatar of avatars.values()) avatar.dispose()
    marker.removeFromParent()
    marker.geometry.dispose()
    marker.material.dispose()
    lighting.dispose()
  })

  // ---------- Frame ----------
  function update(dtRaw: number): void {
    const dt = Math.min(0.1, dtRaw)
    if (state.playing) setTime(t + dt * fps * state.speed)
    navigation?.update(dt)

    for (const [i, actor] of actors.list.entries()) {
      actor.group.visible = track.sample(i, t, actor.group.position) && !trial.hidden
      if (fidelity && actor.kind === 'player') actor.group.position.add(tmp.set(trial.dx, 0, -trial.dy))
      const slot = track.playerSlots.get(i)
      if (actor.kind !== 'player' || slot === undefined) continue
      const posed = state.look !== 'simple' && actor.group.visible && track.samplePose(slot, t, actor.group.position, jointPos)
      contactShadows.update(slot, posed ? jointPos : null, actor.group.position, actor.group.visible)
      if (i === state.selected) {
        pov.posed = posed
        if (posed) {
          pov.head.copy(jointPos[jointIndex.head])
          pov.nose.copy(jointPos[jointIndex.nose])
        }
      }
      const shown = posed && !(state.mode === 'fp' && i === state.selected)
      const body = factory !== null && shown && state.look === 'body' ? factory : null
      skeletons?.draw(slot, jointPos, shown && !body)
      let avatar = avatars.get(i)
      if (body) {
        if (!avatar) {
          const created: Avatar = options.looks.avatarFor(track.entities[i], body)
          scene.add(created.root)
          avatars.set(i, created)
          avatar = created
        }
        avatar.setPose(jointPos, jointIndex)
      }
      if (avatar) {
        avatar.root.visible = body !== null
        cloth?.figure(i, avatar.root, body !== null)
      }
      actor.body.visible = !posed // without a pose: simple figure
      if (actor.group.visible && actor.label && q.labels) {
        placeLabel(actor.label, camera.position.distanceTo(actor.group.position), posed, posed && state.look === 'body', jointPos[jointIndex.head]?.y ?? 0)
      }
    }
    cloth?.advance(t / fps, state.playing, camera) // after every pose of the frame
    if (skeletons && track.poses) {
      skeletons.commit()
      track.preload(t + track.poses.chunkFrames) // the next chunk
    }
    if (fidelity) actors.list[ballIndex]?.body.quaternion.identity() // the spin would depend on the frames drawn before
    else roll()
    ballTrail.update(t, camera)

    const selected = actors.list[state.selected]
    const target = selected?.group.visible ? selected.group.position : null
    marker.visible = !!target && state.mode !== 'fp' && q.labels
    if (target) marker.position.set(target.x, 0.03, target.z)

    if (state.mode === 'broadcast' && cameraPath && !fidelity) {
      cameraPath.apply(camera, t, camera.aspect)
      camera.updateProjectionMatrix()
    }
    if (fidelity || state.mode === 'broadcast') {
      // the camera is the report's or the broadcast's; the shadow is fitted around where its view meets the ground
      camera.getWorldDirection(ahead)
      const s = ahead.y < -1e-3 ? -camera.position.y / ahead.y : 60
      tmp.copy(camera.position).addScaledVector(ahead, s)
      fitShadow(tmp, s)
    } else {
      if (state.mode === 'follow' && target) rig.follow(target)
      if (state.mode === 'fp' && target && selected) {
        selected.group.visible = false
        rig.firstPerson(target, state.selected, t, dt, pov)
      } else {
        controls.update()
      }
      if (state.mode === 'fp' && target) fitShadow(target, 45)
      else fitShadow(controls.target, camera.position.distanceTo(controls.target))
    }
    lighting.skyDome?.position.copy(camera.position)
    // Haze should only soften the horizon, not veil the pitch from a great height
    if (scene.fog instanceof THREE.Fog) {
      scene.fog.near = 70 + camera.position.y * 3
      scene.fog.far = 420 + camera.position.y * 8
    }
    // The backdrop is only right for views from moderate height. From far above it would be a photo board seen at an angle: fade it out.
    const wallOpacity = 1 - THREE.MathUtils.smoothstep(camera.position.y, 30, 60)
    for (const wall of backdropWalls) {
      wall.visible = wallOpacity > 0.01
      wall.material.opacity = wallOpacity
    }

    const frame = Math.round(t)
    if (frame !== reportedFrame) {
      reportedFrame = frame
      callbacks.onFrame(frame)
    }
  }

  // ---------- Fidelity report (fidelity=1) ----------
  const fidelityScene: FidelityScene | null = fidelity && {
    setFrame(frame) {
      setPlaying(false)
      setTime(frame)
    },
    shift(dx, dy) {
      trial.dx = dx
      trial.dy = dy
    },
    setHidden(hidden) { trial.hidden = hidden },
    figures() {
      const out: Array<{ entity: number | 'ball', root: THREE.Object3D }> = []
      for (const [i, avatar] of avatars) if (avatar.root.visible && actors.list[i]?.group.visible) out.push({ entity: i, root: avatar.root })
      const ball = actors.list[ballIndex]
      if (ball?.group.visible) out.push({ entity: 'ball', root: ball.body })
      return out
    },
    async ready() {
      const loaded = await options.avatars
      for (let k = 0; k < 600; k++) {
        await loaded?.settled?.()
        if (fidelity.pending() === 0) return
        await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()))
      }
      throw new Error('textures still loading after 600 frames')
    },
  }
  // ---------- Start state from the URL ----------
  if (q.t !== null) setTime(q.t * fps) // a start time that is no number was already turned into 0 by the parser
  if (q.player !== null) select(track.entities.findIndex((e) => e.id === q.player))
  setMode(q.mode)
  if (q.topView) topView()
  if (fidelity) controls.enabled = false // the report sets the camera
  emit()

  return {
    update,
    setTime,
    time: () => t,
    setPlaying,
    togglePlay() {
      if (t >= frames - 1) t = 0
      setPlaying(!state.playing)
    },
    seekBy: (seconds) => setTime(t + seconds * fps),
    step(delta) {
      setPlaying(false)
      setTime(Math.round(t) + delta)
    },
    setSpeed(speed) {
      state.speed = speed
      emit()
    },
    select,
    setMode,
    setLook(look) {
      state.look = look
      emit()
    },
    topView,
    setCloth: (on) => cloth?.setEnabled(on),
    avatars,
    fidelity: fidelityScene,
  }
}
