<script setup lang="ts">
import type { Quality } from '~/lib/scene/quality'
import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { numberSprite } from '~/lib/scene/props'
import { squadExtent, squadLayout, squadTeams } from '~/lib/squad/layout'
import type { SquadFigure, SquadTeam } from '~/lib/squad/layout'
import type { PlayerEntity } from '~/lib/scene/meta'
import type { Track } from '~/lib/scene/track'
import type { Avatar } from '~/lib/scene/template'
import type { Side } from '~/lib/query'
import type { FrameCallback, Stage, StageStatus } from '~/composables/useThreeStage'

/** Every figure of a scene in the T-pose, one row per team, on turntables; a click on a figure emits its id. `loaded`
 *  hands the page the figures grouped by team for its list. The figure model is read when the stage is built, so the page
 *  keys this component on it. */
const props = defineProps<{
  assets: ReturnType<typeof useSceneAssets>
  turn: boolean
  side: Side
  /** fx=0 of the address: no post-processing (read when the stage is built). */
  fx: boolean
  /** quality of the address (lib/scene/quality.ts, read when the stage is built). */
  quality: Quality
}>()

const emit = defineEmits<{
  loaded: [teams: SquadTeam[], track: Pick<Track, 'entities' | 'meta'>]
  pick: [id: string]
  status: [status: StageStatus]
}>()

const host = ref<HTMLElement | null>(null)
const { status, slow } = useThreeStage(host, build, { camera: { fov: 38, near: 0.1, far: 200 }, shadowType: THREE.PCFShadowMap, fx: props.fx, quality: props.quality })
watch(status, (s) => emit('status', s), { immediate: true })

const TURN_SPEED = 0.5 // radians per second
const ELEVATION = THREE.MathUtils.degToRad(24) // camera angle above the floor
const CLICK_SLOP = 5 // pixels the pointer may move between down and up and still count as a click (not an orbit drag)

async function build({ renderer, scene, camera, onDispose }: Stage): Promise<FrameCallback> {
  scene.background = new THREE.Color('#161c22')
  scene.add(new THREE.HemisphereLight('#dfe9f5', '#27402a', 1.4))
  const sun = new THREE.DirectionalLight('#fff3dd', 2.2)
  sun.castShadow = true
  scene.add(sun, sun.target)
  const controls = new OrbitControls(camera, renderer.domElement)
  controls.enableDamping = true

  const { track, looks, avatars } = await props.assets.load(onDispose)
  const factory = await avatars
  const rows = factory ? squadLayout(track) : []
  emit('loaded', squadTeams(rows, track), track)

  const { halfWidth, depth } = squadExtent(rows)
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(2 * halfWidth + 2, depth + 3), new THREE.MeshStandardMaterial({ color: '#2d5a34', roughness: 1 }))
  floor.rotation.x = -Math.PI / 2
  floor.position.z = -depth / 2
  floor.receiveShadow = true
  scene.add(floor)
  sun.position.set(halfWidth * 0.4, 8, 6)
  sun.target.position.set(0, 0, -depth / 2)
  Object.assign(sun.shadow.camera, { left: -halfWidth - 1, right: halfWidth + 1, top: depth / 2 + 3, bottom: -depth / 2 - 3, far: 30 })
  sun.shadow.mapSize.set(2048, 2048)
  sun.shadow.camera.updateProjectionMatrix()
  // from above at ELEVATION, moved back until the feet of the front row, the heads of the back row and the outer hands are in view
  // between the bar at the top and the figure list at the bottom of the page
  controls.target.set(0, 0.8, -depth / 2)
  const corners = [[-halfWidth, 0, 0.6], [halfWidth, 0, 0.6], [-halfWidth, 2.2, -depth], [halfWidth, 2.2, -depth], [-halfWidth, 1.5, 0], [halfWidth, 1.5, 0]]
    .map(([x, y, z]) => new THREE.Vector3(x, y, z))
  const p = new THREE.Vector3()
  for (let distance = 3; distance < 80; distance += 0.25) {
    camera.position.set(0, 0.8 + distance * Math.sin(ELEVATION), -depth / 2 + distance * Math.cos(ELEVATION))
    camera.lookAt(controls.target)
    camera.updateMatrixWorld(true)
    if (corners.every((c) => { p.copy(c).project(camera); return Math.abs(p.x) < 0.96 && p.y > -0.84 && p.y < 0.82 })) break
  }

  const figures: Array<{ figure: SquadFigure, avatar: Avatar }> = []
  const hits: THREE.Object3D[] = []
  const tags: THREE.Sprite[] = []
  const hitGeometry = new THREE.CylinderGeometry(0.45, 0.45, 1.9, 12)
  const hitMaterial = new THREE.MeshBasicMaterial({ visible: false })
  for (const row of rows) {
    for (const figure of row.figures) {
      const entity = track.entities[figure.entity] as PlayerEntity
      const avatar: Avatar = looks.avatarFor(entity, factory!)
      avatar.root.position.set(figure.x, 0, figure.z)
      scene.add(avatar.root)
      figures.push({ figure, avatar })
      const tag = numberSprite(figure.label.length > 3 ? '?' : figure.label, track.meta.teams[figure.team]?.color ?? '#555')
      tag.scale.setScalar(0.32)
      tag.position.set(figure.x, 2.05, figure.z)
      scene.add(tag)
      tags.push(tag)
      const hit = new THREE.Mesh(hitGeometry, hitMaterial)
      hit.position.set(figure.x, 0.95, figure.z)
      hit.userData.squadId = figure.id
      scene.add(hit)
      hits.push(hit)
    }
  }

  const ray = new THREE.Raycaster()
  const pointer = new THREE.Vector2()
  let down: { x: number, y: number } | null = null
  const canvas = renderer.domElement
  const onDown = (e: PointerEvent) => (down = { x: e.clientX, y: e.clientY })
  const onUp = (e: PointerEvent) => {
    if (!down || Math.hypot(e.clientX - down.x, e.clientY - down.y) > CLICK_SLOP) return
    const box = canvas.getBoundingClientRect()
    pointer.set(((e.clientX - box.left) / box.width) * 2 - 1, -((e.clientY - box.top) / box.height) * 2 + 1)
    ray.setFromCamera(pointer, camera)
    const id = ray.intersectObjects(hits, false)[0]?.object.userData.squadId
    if (typeof id === 'string') emit('pick', id)
  }
  canvas.addEventListener('pointerdown', onDown)
  canvas.addEventListener('pointerup', onUp)
  onDispose(() => {
    canvas.removeEventListener('pointerdown', onDown)
    canvas.removeEventListener('pointerup', onUp)
    controls.dispose()
    floor.geometry.dispose()
    floor.material.dispose()
    hitGeometry.dispose()
    hitMaterial.dispose()
    sun.shadow.dispose()
    for (const f of figures) f.avatar.dispose()
    for (const tag of tags) { // each tag drew its own number texture (props.js numberSprite); the sprite geometry is three's shared one
      tag.material.map?.dispose()
      tag.material.dispose()
    }
  })

  let turning = props.turn
  return (dt) => {
    if (props.turn) {
      for (const f of figures) f.avatar.root.rotation.y += dt * TURN_SPEED
    } else {
      const facing = props.side === 'back' ? Math.PI : 0
      if (turning || figures[0]?.avatar.root.rotation.y !== facing) for (const f of figures) f.avatar.root.rotation.y = facing
    }
    turning = props.turn
    controls.update()
  }
}
</script>

<template>
  <div ref="host" class="absolute inset-0" />
  <QualityHint :slow="slow" :quality="quality" />
</template>
