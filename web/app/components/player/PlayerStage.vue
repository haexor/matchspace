<script setup lang="ts">
import type { Quality } from '~/lib/scene/quality'
import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import type { CameraShot } from '~/lib/query'
import { playerOptions } from '~/lib/player/roster'
import type { PlayerOption } from '~/lib/player/roster'
import type { LookSource } from '~/lib/player/status'
import type { PlayerEntity } from '~/lib/scene/meta'
import type { Avatar } from '~/lib/scene/template'
import type { FrameCallback, Stage, StageStatus } from '~/composables/useThreeStage'

/** One figure on a turntable with its video texture, posed from a frame of the scene. Layer and kit are read when the
 *  models are built, so the page keys this component on them: a change mounts a fresh stage. */
const props = defineProps<{
  assets: ReturnType<typeof useSceneAssets>
  /** Selected player id and pose frame; null until the page has them from `loaded`. */
  playerId: string | null
  frame: number | null
  tpose: boolean
  turn: boolean
  wire: boolean
  cam: CameraShot | null
  /** fx=0 of the address: no post-processing (read when the stage is built). */
  fx: boolean
  /** quality of the address (lib/scene/quality.ts, read when the stage is built). */
  quality: Quality
}>()

const emit = defineEmits<{
  loaded: [players: PlayerOption[], frames: number]
  figure: [id: string, source: LookSource, standardFace: string | null]
  poseMissing: [missing: boolean]
  status: [status: StageStatus]
}>()

const host = ref<HTMLElement | null>(null)
const { status, slow } = useThreeStage(host, build, { camera: { fov: 32, near: 0.05, far: 50 }, shadowType: THREE.PCFShadowMap, fx: props.fx, quality: props.quality })
watch(status, (s) => emit('status', s), { immediate: true })

function setWireframe(root: THREE.Object3D, on: boolean) {
  root.traverse((o) => {
    if (!(o instanceof THREE.SkinnedMesh)) return
    for (const m of Array.isArray(o.material) ? o.material : [o.material]) if ('wireframe' in m) m.wireframe = on
  })
}

/** The close-up camera of `cam=height,distance,turn[,aside]`: aside shifts the target sideways (+x is the player's left). */
function placeCamera(camera: THREE.PerspectiveCamera, controls: OrbitControls, shot: CameraShot) {
  const a = (shot.turn * Math.PI) / 180
  controls.target.set(shot.aside, shot.height, 0)
  camera.position.set(shot.aside + Math.sin(a) * shot.distance, shot.height + 0.1 * shot.distance, Math.cos(a) * shot.distance)
}

async function build({ renderer, scene, camera, onDispose }: Stage): Promise<FrameCallback> {
  scene.background = new THREE.Color('#161c22')
  scene.add(new THREE.HemisphereLight('#dfe9f5', '#27402a', 1.4))
  const sun = new THREE.DirectionalLight('#fff3dd', 2.2)
  sun.position.set(2.5, 4, 3)
  sun.castShadow = true
  scene.add(sun)
  const floor = new THREE.Mesh(new THREE.CircleGeometry(1.4, 64), new THREE.MeshStandardMaterial({ color: '#2d5a34', roughness: 1 }))
  floor.rotation.x = -Math.PI / 2
  floor.receiveShadow = true
  scene.add(floor)
  camera.position.set(0, 1.25, 3.6)
  const controls = new OrbitControls(camera, renderer.domElement)
  controls.target.set(0, 0.9, 0)
  controls.enableDamping = true
  if (props.cam) placeCamera(camera, controls, props.cam)
  onDispose(() => {
    controls.dispose()
    floor.geometry.dispose()
    floor.material.dispose()
    sun.shadow.dispose()
  })

  const { track, looks, avatars } = await props.assets.load(onDispose)
  const factory = await avatars
  const roster = factory ? playerOptions(track) : []
  emit('loaded', roster, track.frames)
  if (!factory || roster.length === 0) return () => controls.update()

  const joints = Array.from({ length: track.joints.length }, () => new THREE.Vector3())
  const mid = new THREE.Vector3()
  let avatar: Avatar | null = null
  let shown: { id: string, tpose: boolean } | null = null
  let wired = false
  let missing = false

  onDispose(() => avatar?.dispose())

  function show(option: PlayerOption, tpose: boolean) {
    avatar?.dispose()
    const entity = track.entities[option.entity] as PlayerEntity
    const created: Avatar = looks.avatarFor(entity, factory)
    avatar = created
    scene.add(created.root)
    setWireframe(created.root, wired)
    shown = { id: option.id, tpose }
    const look = looks.lookOf(entity)
    emit('figure', option.id, look ? (look.printKept ? 'videoAndPhoto' : 'video') : 'none', looks.standardFaceOf(entity))
  }

  /** Pose of the frame, centred on the middle of the hip (turntable); the height stays as in the data. */
  function pose(slot: number, frame: number, figure: Avatar) {
    const ok = track.samplePose(slot, frame, { x: 0, z: 0 }, joints)
    if (ok) {
      mid.addVectors(joints[track.jointIndex.lHip]!, joints[track.jointIndex.rHip]!).multiplyScalar(0.5)
      for (const p of joints) {
        p.x -= mid.x
        p.z -= mid.z
      }
      figure.setPose(joints, track.jointIndex)
    }
    if (missing === ok) {
      missing = !ok // the status line changes only when the availability does
      emit('poseMissing', missing)
    }
  }

  return (dt) => {
    const option = roster.find((o) => o.id === props.playerId)
    if (option && (!shown || shown.id !== option.id || shown.tpose !== props.tpose)) show(option, props.tpose)
    if (avatar && option) {
      if (wired !== props.wire) {
        wired = props.wire
        setWireframe(avatar.root, wired)
      }
      if (props.turn) avatar.root.rotation.y += dt * 0.5
      if (!props.tpose && props.frame !== null) pose(option.slot, props.frame, avatar)
    }
    controls.update()
  }
}
</script>

<template>
  <div ref="host" class="absolute inset-0" />
  <QualityHint :slow="slow" :quality="quality" />
</template>
