<script setup lang="ts">
import { useElementSize, useEventListener, useWindowSize } from '@vueuse/core'
import SceneInfo from '~/components/viewer/SceneInfo.vue'
import ReferenceVideo from '~/components/viewer/ReferenceVideo.vue'
import TransportBar from '~/components/viewer/TransportBar.vue'
import { parseMatchQuery } from '~/lib/query'
import { createFidelityHook, seedMathRandom, trackLoading } from '~/lib/scene/fidelity-hook'
import { createMatchScene } from '~/lib/scene/match-scene'
import { figureCheck } from '~/lib/scene/figure-check'
import type { MatchScene } from '~/lib/scene/match-scene'
import { keyAction } from '~/lib/scene/match-keys'
import { isCameraMode, isLookMode, parseSpeed, playerChoices } from '~/lib/scene/match-options'
import type { MatchState } from '~/lib/scene/match-options'
import { parseReference, referenceHeight } from '~/lib/scene/reference'
import type { Track } from '~/lib/scene/track'

/** The match viewer: the scene of a match with the original video below it, and the controls at the bottom.
 *  ui=0 leaves only the scene (for videos); the scene itself is imperative (lib/scene/match-scene.ts). */
const { t } = useI18n({ useScope: 'global' })
const route = useRoute()
const q = parseMatchQuery(route.query)
useHead({ title: () => t('viewer.title') })

const host = useTemplateRef<HTMLElement>('host')
const barBox = useTemplateRef<HTMLElement>('barBox')
const reference = useTemplateRef<InstanceType<typeof ReferenceVideo>>('reference')
const track = shallowRef<Track | null>(null)
const scene = shallowRef<MatchScene | null>(null)
const frame = ref(0)
const view = reactive<MatchState>({ playing: false, mode: q.mode, selected: -1, look: q.look, speed: 1 })
const showReference = ref(true)

// fidelity=1 (tools/fidelity_report.py): seeded random numbers before the stage exists (the ambient occlusion's noise), loads counted
const loads = q.fidelity ? trackLoading() : null
const unseed = q.fidelity ? seedMathRandom() : null
onBeforeUnmount(() => unseed?.())

const assets = useSceneAssets(q.match, { allowFar: q.far, kit: q.kit, layer: q.layer, figure: q.figure, fx: q.fx, face: q.face })
const { canOpenAnyway, openAnyway } = assets
/** Directory url of the scene data (known once it is loaded). */
const base = ref('')

/** Brings the original video to the scene's time (on every displayed frame and on every change of playing or speed). */
function syncReference(): void {
  if (showReference.value && scene.value) reference.value?.sync(scene.value.time(), view.playing, view.speed)
}

const { status, slow, frameMs, gpu } = useThreeStage(host, async (stage) => {
  const loaded = await assets.load(stage.onDispose)
  track.value = loaded.track
  base.value = loaded.base
  const matchScene = createMatchScene(
    stage,
    loaded.track,
    { base: loaded.base, looks: loaded.looks, avatars: loaded.avatars, query: q, fidelity: loads },
    {
      onFrame: (value) => {
        frame.value = value
        syncReference()
      },
      onChange: (state) => {
        Object.assign(view, state)
        syncReference()
      },
    },
  )
  scene.value = matchScene
  // tools/avatar_bake.py reads the figures' meshes per frame
  if (q.bake) Object.assign(window, { __bake: { avatars: matchScene.avatars, ENTITIES: loaded.track.entities, setTime: matchScene.setTime, frames: loaded.track.frames } })
  // tools/viewer_shot.py --penetration: the garment penetration check on figures of their own, built as the scene builds them
  if (q.check) {
    Object.assign(window, {
      __figureCheck: async (step = 5) => {
        const factory = await loaded.avatars
        if (!factory) throw new Error('figure check: the scene has no body model')
        return figureCheck(loaded.track, loaded.looks, factory, step)
      },
    })
  }
  if (matchScene.fidelity) {
    Object.assign(window, { __fidelity: createFidelityHook({
      renderer: stage.renderer, scene: stage.scene, camera: stage.camera, frames: loaded.track.frames,
      entityIds: loaded.track.entities.map((e) => e.id), match: matchScene.fidelity,
    }) })
  }
  return (dt) => matchScene.update(dt)
}, { fx: q.fx, quality: q.quality })
onBeforeUnmount(() => {
  Reflect.deleteProperty(window, '__bake')
  Reflect.deleteProperty(window, '__figureCheck')
  Reflect.deleteProperty(window, '__fidelity')
})

// ---------- The original video ----------
const referenceMeta = computed(() => (q.ui && q.reference && track.value ? parseReference(track.value.meta.reference) : null))
const { height: windowHeight } = useWindowSize()
const { height: barHeight } = useElementSize(barBox)
/** The original takes the upper part of the window above the bar; the scene gets the rest. */
const referenceBox = computed(() => (referenceMeta.value && showReference.value ? referenceHeight(windowHeight.value) : 0))
const stageHeight = computed(() => (referenceBox.value ? `${Math.max(120, windowHeight.value - referenceBox.value - barHeight.value)}px` : '100%'))
watch(showReference, syncReference, { flush: 'post' })

// ---------- Controls ----------
const players = computed(() => (track.value ? playerChoices(track.value) : []))
const clock = computed(() => {
  if (!track.value) return ''
  const { period, time } = track.value.clockParts(frame.value)
  return t('viewer.clock', { period, time })
})

function onPlayer(value: string): void {
  const s = scene.value
  if (!s) return
  const index = Number(value)
  s.select(index)
  if (index >= 0 && view.mode === 'free') s.setMode('follow')
  if (index < 0) s.setMode('free')
}

function onMode(value: string): void {
  if (isCameraMode(value)) scene.value?.setMode(value)
}

function onLook(value: string): void {
  if (isLookMode(value)) scene.value?.setLook(value)
}

function onSpeed(value: string): void {
  const speed = parseSpeed(value)
  if (speed === null) return
  scene.value?.setSpeed(speed)
  syncReference()
}

useEventListener(window, 'keydown', (e: KeyboardEvent) => {
  const s = scene.value
  if (!s) return
  const el = e.target instanceof Element ? e.target : null
  const action = keyAction(e, el && {
    tagName: el.tagName,
    isContentEditable: el instanceof HTMLElement && el.isContentEditable,
    role: el.closest('[role=combobox],[role=listbox],[role=slider]')?.getAttribute('role') ?? null,
  })
  if (!action) return
  // preventDefault: with the focus on a button or the timeline the browser would act on the key as well and undo it
  e.preventDefault()
  if (action.type === 'toggle') s.togglePlay()
  else if (action.type === 'seek') s.seekBy(action.seconds)
  else s.step(action.frames)
})
</script>

<template>
  <div class="fixed inset-0 overflow-hidden text-sm">
    <div ref="host" class="absolute inset-x-0 top-0 touch-none [&_canvas]:block" :style="{ height: stageHeight }" />
    <template v-if="q.ui">
      <QualityHint :slow="slow" :quality="q.quality" />
      <SceneInfo
        :track="track"
        :status="status"
        :can-open-anyway="canOpenAnyway"
        :meter="q.meter ? { frameMs, gpu } : null"
        @open-anyway="openAnyway"
      />
      <ReferenceVideo
        v-if="referenceMeta"
        v-show="showReference"
        ref="reference"
        class="absolute inset-x-0"
        :style="{ bottom: `${barHeight}px`, height: `${referenceBox}px` }"
        :src="`${base}${referenceMeta.file}`"
        :reference="referenceMeta"
      />
      <div ref="barBox" class="absolute inset-x-0 bottom-0">
        <TransportBar
          v-if="track"
          v-model:show-reference="showReference"
          :frames="track.frames"
          :clock="clock"
          :playing="view.playing"
          :players="players"
          :has-poses="track.poses !== null"
          :has-reference="referenceMeta !== null"
          :frame="frame"
          :speed="String(view.speed)"
          :mode="view.mode"
          :player="String(view.selected)"
          :look="view.look"
          @update:frame="scene?.setTime($event)"
          @update:speed="onSpeed"
          @update:mode="onMode"
          @update:player="onPlayer"
          @update:look="onLook"
          @toggle-play="scene?.togglePlay()"
          @top-view="scene?.topView()"
        />
      </div>
    </template>
  </div>
</template>
