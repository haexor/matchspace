<script setup lang="ts">
import { useEventListener } from '@vueuse/core'
import { toast } from 'vue-sonner'
import StageBar from '~/components/layout/StageBar.vue'
import StageLayout from '~/components/layout/StageLayout.vue'
import ThemeSwitch from '~/components/ThemeSwitch.vue'
import TransportBar from '~/components/viewer/TransportBar.vue'
import { createFrameMeter } from '~/lib/scene/frame-meter'
import { gpuName } from '~/lib/scene/gpu-name'
import { keyAction } from '~/lib/scene/match-keys'
import { parseSpeed } from '~/lib/scene/match-options'
import { parsePhotorealQuery } from '~/lib/scene/splat/options'
import { sceneBase } from '~/lib/scene/track'
import { PHOTOREAL_MODES, isPhotorealMode, openPhotorealScene } from '~/lib/viewer'
import type { PhotorealScene, PhotorealState, PhotorealView } from '~/lib/viewer'

/** A scene with photorealistic figures (tools/figures/build.py): the players, the ball and the surroundings from the video, freely to walk
 *  around in. ui=0 leaves only the scene and the note about missing players. The scene itself is imperative (lib/scene/splat/photoreal-scene.ts). */
const { t, n } = useI18n({ useScope: 'global' })
const q = parsePhotorealQuery(useRoute().query)
useHead({ title: () => t('photoreal.title') })

const host = useTemplateRef<HTMLElement>('host')
const description = shallowRef<PhotorealScene | null>(null)
const view = shallowRef<PhotorealView | null>(null)
const loaded = ref(0)
const frame = ref(0)
const waiting = ref(false)
const surroundings = ref(q.surroundings)
const labels = ref(q.labels)
const trail = ref(q.trail)
const state = reactive<PhotorealState>({ playing: q.ui, mode: q.mode, selected: -1, speed: 1 })
const hasCameraPath = ref(false)

/** `<html data-viewer-state>`, data-frame-ms and data-gpu are what tools/viewer_shot.py waits for and reads. */
const status = ref<'loading' | 'ready' | 'error'>('loading')
useHead({ htmlAttrs: { 'data-viewer-state': status } })
const leaving = new AbortController()
let close = () => {}

onMounted(async () => {
  try {
    const meter = createFrameMeter()
    const viewer = await openPhotorealScene(host.value!, { base: sceneBase(useRuntimeConfig().app.baseURL, q.match) },
      { playing: q.ui, mode: q.mode, player: q.player, t: q.t, orbit: q.orbit, surroundings: surroundings.value, labels: labels.value, trail: trail.value, signal: leaving.signal },
      {
        onScene: (scene) => { description.value = scene },
        onFigure: (count) => { loaded.value = count },
        onFrame: (value) => { frame.value = value },
        onChange: (next) => Object.assign(state, next),
        onWaiting: (value) => { waiting.value = value },
        onRender: (now) => {
          const mean = meter.tick(now)
          if (mean !== null) document.documentElement.dataset.frameMs = mean.toFixed(1)
        },
      })
    close = viewer.dispose
    document.documentElement.dataset.gpu = gpuName(viewer.renderer.getContext())
    hasCameraPath.value = viewer.hasCameraPath
    view.value = viewer.view
    status.value = 'ready'
  } catch (cause) {
    if (leaving.signal.aborted) return
    status.value = 'error'
    console.error('the photorealistic scene could not be loaded', cause)
    const message = cause instanceof Error ? cause.message : String(cause)
    toast.error(t('photoreal.error', { scene: q.match, message }), { id: 'photoreal-load', duration: Infinity })
  }
})
onBeforeUnmount(() => {
  leaving.abort()
  close()
  delete document.documentElement.dataset.frameMs
  delete document.documentElement.dataset.gpu
})
watch(surroundings, (on) => view.value?.setSurroundings(on))
watch(labels, (on) => view.value?.setLabels(on))
watch(trail, (on) => view.value?.setTrail(on))

const players = computed(() => description.value?.players.map(({ name }, index) => ({ value: String(index), label: name })) ?? [])
const missing = computed(() => description.value?.missing.map(({ name }) => name) ?? [])
const clock = computed(() => t('photoreal.clock', { time: n(frame.value / (description.value?.fps ?? 1), { minimumFractionDigits: 2, maximumFractionDigits: 2 }) }))

function onPlayer(value: string): void {
  const index = Number(value)
  view.value?.select(index)
  if (index >= 0 && state.mode !== 'fp') view.value?.setMode('follow')
}

function onMode(value: string): void {
  if (isPhotorealMode(value)) view.value?.setMode(value)
}

function onSpeed(value: string): void {
  const speed = parseSpeed(value)
  if (speed !== null) view.value?.setSpeed(speed)
}

useEventListener(window, 'keydown', (e: KeyboardEvent) => {
  const el = e.target instanceof Element ? e.target : null
  const action = keyAction(e, el && {
    tagName: el.tagName,
    isContentEditable: el instanceof HTMLElement && el.isContentEditable,
    role: el.closest('[role=combobox],[role=listbox],[role=slider],[role=switch]')?.getAttribute('role') ?? null,
  })
  if (!action || !view.value) return
  e.preventDefault() // with the focus on a button the browser would act on the key as well
  if (action.type === 'toggle') view.value.togglePlay()
  else if (action.type === 'seek') view.value.seekBy(action.seconds)
  else view.value.step(action.frames)
})
</script>

<template>
  <StageLayout>
    <div ref="host" class="absolute inset-0 touch-none [&_canvas]:block" />
    <StageBar v-if="missing.length || waiting" role="status">
      <p v-if="missing.length">{{ t('photoreal.incomplete', { count: missing.length, names: missing.join(', ') }) }}</p>
      <p v-if="waiting">{{ t('photoreal.waiting') }}</p>
    </StageBar>
    <template v-if="q.ui && view && description">
      <div class="absolute inset-x-0 bottom-0">
        <TransportBar
          :show-reference="false"
          look="body"
          :frames="description.frames"
          :clock="clock"
          :playing="state.playing"
          :players="players"
          :has-poses="false"
          :has-reference="false"
          :has-camera-path="hasCameraPath"
          :modes="PHOTOREAL_MODES"
          :frame="frame"
          :speed="String(state.speed)"
          :mode="state.mode"
          :player="String(state.selected)"
          @update:frame="view.setTime($event)"
          @update:speed="onSpeed"
          @update:mode="onMode"
          @update:player="onPlayer"
          @toggle-play="view.togglePlay()"
          @top-view="view.topView()"
        >
          <ShadcnLabel for="labels" class="flex items-center gap-2">
            <ShadcnSwitch id="labels" v-model="labels" />
            {{ t('photoreal.labels') }}
          </ShadcnLabel>
          <ShadcnLabel for="trail" class="flex items-center gap-2">
            <ShadcnSwitch id="trail" v-model="trail" />
            {{ t('photoreal.trail') }}
          </ShadcnLabel>
          <ShadcnLabel for="surroundings" class="flex items-center gap-2">
            <ShadcnSwitch id="surroundings" v-model="surroundings" />
            {{ t('photoreal.surroundings') }}
          </ShadcnLabel>
          <ThemeSwitch />
        </TransportBar>
      </div>
    </template>
    <template v-if="status === 'loading'" #overlay>
      <p role="status">{{ description ? t('photoreal.loading', { done: loaded, all: description.players.length }) : t('scene.loading') }}</p>
    </template>
  </StageLayout>
</template>
