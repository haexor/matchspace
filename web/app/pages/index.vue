<script setup lang="ts">
import { useElementSize, useEventListener, useWindowSize } from '@vueuse/core'
import { toast } from 'vue-sonner'
import CameraLookPanel from '~/components/viewer/CameraLookPanel.vue'
import ClothSwitch from '~/components/viewer/ClothSwitch.vue'
import SceneInfo from '~/components/viewer/SceneInfo.vue'
import ReferenceVideo from '~/components/viewer/ReferenceVideo.vue'
import TransportBar from '~/components/viewer/TransportBar.vue'
import ThemeSwitch from '~/components/ThemeSwitch.vue'
import StageLayout from '~/components/layout/StageLayout.vue'
import { parseMatchQuery } from '~/lib/query'
import { loadCameraPath } from '~/lib/scene/camera-path'
import type { CameraPath } from '~/lib/scene/camera-path'
import { createFidelityHook, seedMathRandom, trackLoading } from '~/lib/scene/fidelity-hook'
import { createMatchScene } from '~/lib/scene/match-scene'
import { figureCheck } from '~/lib/scene/figure-check'
import type { MatchScene } from '~/lib/scene/match-scene'
import { keyAction } from '~/lib/scene/match-keys'
import { isCameraMode, isLookMode, parseSpeed, playerChoices } from '~/lib/scene/match-options'
import type { MatchState } from '~/lib/scene/match-options'
import { parseReference, referenceHeight } from '~/lib/scene/reference'
import type { Track } from '~/lib/scene/track'
import { loadStoredLook, readCameraLook, releaseAddress, resolveParts, saveStoredLook } from '~/lib/scene/camera-look'
import type { AddressLook, CameraLook, LookPart, StoredLook } from '~/lib/scene/camera-look'
import { LEVELS } from '~/lib/scene/quality'
import { loadStoredCloth, resolveCloth, saveStoredCloth } from '~/lib/scene/cloth/cloth-setting'
import type { Stage } from '~/composables/useThreeStage'

/** The match viewer: the scene of a match with the original video below it, and the controls at the bottom.
 *  ui=0 leaves only the scene (for videos); the scene itself is imperative (lib/scene/match-scene.ts). */
const { t } = useI18n({ useScope: 'global' })
const router = useRouter()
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
/** The scene has the broadcast camera's path (feature 032): the camera select offers the broadcast camera. */
const hasCameraPath = ref(false)

// ---------- Camera look (022 US4): address over the viewer's stored choice over the level; off for the fidelity hook ----------
const effects = LEVELS[q.quality].effects
const storage = (() => { try { return window.localStorage } catch { return null } })()
const stored = ref<StoredLook>(q.ui ? loadStoredLook(storage) : { all: true, parts: {} })
const filmAddress = shallowRef<AddressLook>({ all: q.film, parts: q.filmParts }) // without what a switch has changed since
const filmAll = computed(() => filmAddress.value.all ?? stored.value.all)
const parts = computed(() => resolveParts({
  effects, film: filmAll.value, fidelity: q.fidelity, address: filmAddress.value.parts, stored: stored.value.parts, ui: q.ui,
}))
let setLook: Stage['setLook'] | null = null
let cameraLook: CameraLook | null = null
watch(parts, (p) => { if (setLook && cameraLook) setLook(cameraLook, p) })

/** A switch of the panel: the whole look (`all`) or one part; applies at once and is kept for this viewer. */
function onFilm(all: boolean | null, part: LookPart | null, on: boolean): void {
  const next: StoredLook = { all: all ?? stored.value.all, parts: { ...stored.value.parts } }
  if (part) next.parts[part] = on ? 'on' : 'off'
  stored.value = next
  const released = releaseAddress(filmAddress.value, part)
  filmAddress.value = released.address
  if (route.query[released.param] !== undefined) {
    const { [released.param]: _released, ...query } = route.query
    void router.replace({ query }).catch((cause) => {
      console.error('the camera look address could not be updated', cause)
    })
  }
  try {
    if (!storage) throw new Error('no local storage')
    saveStoredLook(storage, next)
  } catch (cause) {
    console.error('the camera look settings could not be stored', cause)
    toast.error(t('viewer.film.storeFailed'), { id: 'film-store' })
  }
}

// ---------- Cloth motion (025): address over the viewer's stored choice over on; only where the level offers it, never for the fidelity hook ----------
const clothOffered = effects.cloth && !q.fidelity
const clothStored = ref(q.ui ? loadStoredCloth(storage) : null)
const clothChoice = ref<boolean | null>(null) // selection overrides the address for this session and is written back to it
const clothFailed = ref(false) // the engine could not be loaded: the bound kit stays and the switch is off
const clothOn = computed(() => !clothFailed.value && (clothChoice.value ?? resolveCloth({ offered: clothOffered, address: q.cloth, stored: clothStored.value })))
watch(clothOn, (on) => scene.value?.setCloth(on))

/** The cloth switch: applies at once and is kept for this viewer. */
function onCloth(on: boolean): void {
  clothChoice.value = on
  clothStored.value = on
  void router.replace({ query: { ...route.query, cloth: on ? '1' : '0' } }).catch((cause) => {
    console.error('the cloth address could not be updated', cause)
  })
  try {
    saveStoredCloth(storage, on)
  } catch (cause) {
    console.error('the cloth setting could not be stored', cause)
    toast.error(t('viewer.cloth.storeFailed'), { id: 'cloth-store' })
  }
}

// fidelity=1 (tools/fidelity_report.py): seeded random numbers before the stage exists (the ambient occlusion's noise), loads counted
const loads = q.fidelity ? trackLoading() : null
const unseed = q.fidelity ? seedMathRandom() : null
onBeforeUnmount(() => unseed?.())

// on a check page (check=1) the figures carry the cloth at every level, for the cloth report; the page itself moves it only where offered
const assets = useSceneAssets(q.match, { allowFar: q.far, kit: q.kit, layer: q.layer, figure: q.figure, fx: q.fx, face: q.face, cloth: clothOffered || q.check })
/** Directory url of the scene data (known once it is loaded). */
const base = ref('')

/** Brings the original video to the scene's time (on every displayed frame and on every change of playing or speed). */
function syncReference(): void {
  if (showReference.value && scene.value) reference.value?.sync(scene.value.time(), view.playing, view.speed)
}

const { status, slow, frameMs, gpu } = useThreeStage(host, async (stage) => {
  const loaded = await assets.load(stage.onDispose)
  track.value = loaded.track
  cameraLook = readCameraLook(loaded.track.meta.cameraLook, loaded.track.meta.fps)
  setLook = stage.setLook
  setLook(cameraLook, parts.value)
  base.value = loaded.base
  let cameraPath: CameraPath | null = null
  try {
    cameraPath = await loadCameraPath(loaded.base, loaded.track.meta.cameraPath)
  } catch (cause) {
    console.error('the camera path could not be loaded', cause)
    toast.error(t('viewer.camera.pathFailed'), { id: 'camera-path' })
  }
  hasCameraPath.value = cameraPath !== null
  const matchScene = createMatchScene(
    stage,
    loaded.track,
    { base: loaded.base, looks: loaded.looks, avatars: loaded.avatars, query: q, fidelity: loads, cameraPath,
      cloth: clothOffered ? { on: clothOn.value, onFailed: () => {
        clothFailed.value = true
        toast.error(t('viewer.cloth.loadFailed'), { id: 'cloth-load' })
      } } : null },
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
        if (!(q.cloth ?? clothOn.value)) return figureCheck(loaded.track, loaded.looks, factory, step)
        // with the cloth on, the garments as the cloth moves them (025)
        const { clothView } = await import('~/lib/scene/cloth/cloth-view')
        const view = await clothView()
        try { return await figureCheck(loaded.track, loaded.looks, factory, step, view) } finally { view.dispose() }
      },
      // tools/viewer_shot.py --cloth-report: the kit's motion against the bound kit, plus the garment check (025 US1), with the cloth as
      // the viewer has it (cloth=0|1 of the address)
      __clothReport: async (checkStep = 5) => {
        const factory = await loaded.avatars
        if (!factory) throw new Error('cloth report: the scene has no body model')
        const { clothReportChecked } = await import('~/lib/scene/cloth/cloth-report-run')
        return clothReportChecked(loaded.track, loaded.looks, factory, q.cloth ?? clothOn.value, checkStep)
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
}, { fx: q.fx, quality: q.quality, film: !q.fidelity })
onBeforeUnmount(() => {
  Reflect.deleteProperty(window, '__bake')
  Reflect.deleteProperty(window, '__figureCheck')
  Reflect.deleteProperty(window, '__clothReport')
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
    role: el.closest('[role=combobox],[role=listbox],[role=slider],[role=switch]')?.getAttribute('role') ?? null,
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
  <StageLayout>
    <div ref="host" class="absolute inset-x-0 top-0 touch-none [&_canvas]:block" :style="{ height: stageHeight }" />
    <template v-if="q.ui">
      <QualityHint :slow="slow" :quality="q.quality" />
      <SceneInfo
        :track="track"
        :status="status"
        :assets="assets"
        :meter="q.meter ? { frameMs, gpu } : null"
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
          :has-camera-path="hasCameraPath"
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
        >
          <CameraLookPanel :parts="parts" :all="filmAll" :effects="effects" :quality="q.quality" @change="onFilm" />
          <ClothSwitch :on="clothOn" :offered="clothOffered && !clothFailed" :failed="clothFailed" :quality="q.quality" @change="onCloth" />
          <ThemeSwitch />
        </TransportBar>
      </div>
    </template>
  </StageLayout>
</template>
