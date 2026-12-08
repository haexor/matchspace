<script setup lang="ts">
import type { Quality } from '~/lib/scene/quality'
import * as THREE from 'three'
import { toast } from 'vue-sonner'
import { createClothDriver } from '~/lib/scene/cloth/cloth-driver'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { playerOptions } from '~/lib/player/roster'
import type { PlayerOption } from '~/lib/player/roster'
import { makeGhost } from '~/lib/scene/ghost'
import { compareCamera, figureHeading, TRAVEL_FOR_HEADING } from '~/lib/scene/compare-view'
import type { CompareView } from '~/lib/scene/compare-view'
import { STUDIO, addStudioLights, studioFloor } from '~/lib/scene/studio'
import { previousMotion } from '~/lib/scene/meta'
import type { PlayerEntity, PreviousMotion } from '~/lib/scene/meta'
import { loadTrack } from '~/lib/scene/track'
import type { Track } from '~/lib/scene/track'
import type { FrameCallback, Stage, StageStatus } from '~/composables/useThreeStage'

/** One player with the current motion, the previous motion as a ghost on the same figure, playing a range in a loop. The stage keeps
 *  the time while playing (and reports it with `frame`); paused, it shows the frame the page gives. */
const props = defineProps<{
  assets: ReturnType<typeof useSceneAssets>
  playerId: string | null
  /** Frame shown while paused (fractional frames are interpolated). */
  frame: number
  /** Range of the loop in frames, inclusive. */
  first: number
  last: number
  playing: boolean
  speed: number
  ghost: boolean
  /** Camera angle around the figure, placed again when it, the player or the range changes; the user may orbit from there. */
  view: CompareView
  fx: boolean
  /** quality of the address (lib/scene/quality.ts, read when the stage is built). */
  quality: Quality
  /** The kit's cloth motion (025) is on (read when the stage is built); the figures carry it where the level offers it. */
  cloth: boolean
}>()

const emit = defineEmits<{
  loaded: [players: PlayerOption[], track: Track, previous: PreviousMotion]
  frame: [frame: number]
  sampled: [frame: number]
  status: [status: StageStatus]
}>()

const { t: tr } = useI18n({ useScope: 'global' })
const host = ref<HTMLElement | null>(null)
const { status, slow } = useThreeStage(host, build, { camera: { fov: 32, near: 0.05, far: 80 }, shadowType: THREE.PCFShadowMap, fx: props.fx, quality: props.quality })
watch(status, (s) => emit('status', s), { immediate: true })

async function build({ renderer, scene, camera, onDispose }: Stage): Promise<FrameCallback> {
  const sun = addStudioLights(scene)
  sun.position.set(2.5, 4, 3)
  const floor = studioFloor(new THREE.CircleGeometry(3, 64))
  scene.add(floor)
  const grid = new THREE.PolarGridHelper(3, 8, 6, 64, ...STUDIO.grid)
  grid.position.y = 0.002
  scene.add(grid)
  camera.position.set(0, 1.3, 4.2)
  const controls = new OrbitControls(camera, renderer.domElement)
  controls.target.set(0, 0.9, 0)
  controls.enableDamping = true
  onDispose(() => {
    controls.dispose()
    floor.geometry.dispose()
    floor.material.dispose()
    grid.dispose()
    sun.shadow.dispose()
  })

  const { track, base, looks, avatars } = await props.assets.load(onDispose)
  const folder = previousMotion(track.meta)
  const previous = folder
    ? await loadTrack(`${base}${folder}`, (url, init) => fetch(url, init), { allowFar: true }).catch((cause) => {
      console.warn('previous motion not loaded', cause)
      return null
    })
    : null
  const factory = await avatars
  const roster = factory ? playerOptions(track) : []
  emit('loaded', roster, track, folder === null ? 'absent' : previous ? 'loaded' : 'failed')
  if (!factory || roster.length === 0) return () => controls.update()

  const joints = Array.from({ length: track.joints.length }, () => new THREE.Vector3())
  const ghostJoints = Array.from({ length: (previous ?? track).joints.length }, () => new THREE.Vector3())
  const here = new THREE.Vector3(), there = new THREE.Vector3(), mid = new THREE.Vector3()
  let current: ReturnType<typeof looks.avatarFor> | null = null
  let ghost: ReturnType<typeof looks.avatarFor> | null = null
  let shownId: string | null = null
  let placed: string | null = null
  let t = props.frame
  // the cloth of the current figure (not the ghost's); the figure runs on the spot here, the cloth is told the motion taken out
  const cloth = props.cloth ? createClothDriver({ on: true, onFailed: () => toast.error(tr('viewer.cloth.loadFailed'), { id: 'cloth-load' }) }) : null

  onDispose(() => {
    cloth?.dispose()
    current?.dispose()
    ghost?.dispose()
  })

  function show(option: PlayerOption) {
    for (const figure of [current, ghost]) figure?.dispose()
    current = null
    ghost = null
    const entity = track.entities[option.entity] as PlayerEntity
    current = looks.avatarFor(entity, factory)
    scene.add(current.root)
    if (previous) {
      ghost = looks.avatarFor(entity, factory)
      makeGhost(ghost.root)
      scene.add(ghost.root)
    }
    shownId = option.id
  }

  /** The camera for the view, relative to the figure's heading over the range (lib/scene/compare-view.ts). */
  function place(option: PlayerOption) {
    const travel = track.sample(option.entity, props.first, here) && track.sample(option.entity, props.last, there)
      ? { x: there.x - here.x, z: there.z - here.z }
      : null
    const travelSetsHeading = travel !== null && Math.hypot(travel.x, travel.z) >= TRAVEL_FOR_HEADING
    const faceReady = track.samplePose(option.slot, props.first, { x: 0, z: 0 }, joints)
    const face = faceReady
      ? { x: joints[track.jointIndex.nose]!.x - joints[track.jointIndex.head]!.x, z: joints[track.jointIndex.nose]!.z - joints[track.jointIndex.head]!.z }
      : null
    const { position, target } = compareCamera(props.view, figureHeading(travel, face))
    camera.position.set(position.x, position.y, position.z)
    controls.target.set(target.x, target.y, target.z)
    controls.update()

    if (!travelSetsHeading && !faceReady && track.poseState(props.first) === 'pending') {
      const { id } = option
      const { first, last, view } = props
      const key = `${id}/${view}/${first}/${last}`
      void track.loadPoses(props.first).then(() => {
        if (placed === key && props.playerId === id && props.view === view && props.first === first && props.last === last) place(option)
      })
    }
  }

  /** Both poses at frame f, placed around the current figure's hips; the ghost keeps its own path (offset to the current one). */
  function pose(option: PlayerOption, f: number) {
    if (!current) return
    if (!track.sample(option.entity, f, here) || !track.samplePose(option.slot, f, { x: 0, z: 0 }, joints)) {
      current.root.visible = false
      if (ghost) ghost.root.visible = false
      cloth?.figure('current', current.root, false)
      return
    }
    current.root.visible = true
    mid.addVectors(joints[track.jointIndex.lHip]!, joints[track.jointIndex.rHip]!).multiplyScalar(0.5)
    for (const p of joints) {
      p.x -= mid.x
      p.z -= mid.z
    }
    current.setPose(joints, track.jointIndex)
    cloth?.figure('current', current.root, true, { x: here.x + mid.x, z: here.z + mid.z }) // the pose came without `here` and `mid`
    emit('sampled', f)
    if (!ghost || !previous) return
    const seen = props.ghost && previous.sample(option.entity, f, there)
      && previous.samplePose(option.slot, f, { x: there.x - here.x, z: there.z - here.z }, ghostJoints)
    ghost.root.visible = Boolean(seen)
    if (!seen) return
    for (const p of ghostJoints) {
      p.x -= mid.x
      p.z -= mid.z
    }
    ghost.setPose(ghostJoints, previous.jointIndex)
  }

  return (dt) => {
    const option = roster.find((o) => o.id === props.playerId)
    if (option && shownId !== option.id) show(option)
    // again when the range arrives: the page learns it from `loaded` a tick after the first frames
    const placing = option ? `${option.id}/${props.view}/${props.first}/${props.last}` : null
    if (option && placed !== placing && props.view !== 'free') {
      place(option)
      placed = placing
    } else if (option && placed !== placing) {
      placed = placing
    }
    if (props.playing) {
      t += dt * track.meta.fps * props.speed
      if (t > props.last || t < props.first) t = props.first
      emit('frame', t)
    } else {
      t = props.frame
    }
    track.preload(Math.floor(t))
    previous?.preload(Math.floor(t))
    if (option) pose(option, t)
    cloth?.advance(t / track.meta.fps, props.playing)
    controls.update()
  }
}
</script>

<template>
  <div ref="host" class="absolute inset-0" />
  <QualityHint :slow="slow" :quality="quality" />
</template>
