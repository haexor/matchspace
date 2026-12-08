<script setup lang="ts">
import { useWindowSize, watchDebounced } from '@vueuse/core'
import type { LocationQueryRaw } from 'vue-router'
import CompareStage from '~/components/compare/CompareStage.vue'
import OpenAnyway from '~/components/viewer/OpenAnyway.vue'
import StageLayout from '~/components/layout/StageLayout.vue'
import StageBar from '~/components/layout/StageBar.vue'
import ThemeSwitch from '~/components/ThemeSwitch.vue'
import ReferenceVideo from '~/components/viewer/ReferenceVideo.vue'
import { COMPARE_SPEEDS, compareFrames, parseCompareQuery } from '~/lib/query'
import type { CompareSpeed } from '~/lib/query'
import { COMPARE_VIEWS } from '~/lib/scene/compare-view'
import type { CompareView } from '~/lib/scene/compare-view'
import type { PlayerOption } from '~/lib/player/roster'
import { parseReference, referenceHeight } from '~/lib/scene/reference'
import type { PreviousMotion } from '~/lib/scene/meta'
import type { Track } from '~/lib/scene/track'
import { LEVELS } from '~/lib/scene/quality'
import { loadStoredCloth, resolveCloth } from '~/lib/scene/cloth/cloth-setting'

/** One player's current motion with the previous one as a ghost (tools/motion_update.py keeps it), in a loop over a range, slowed
 *  down, next to the original video. The state lives in the query (router.replace, no reload). tools/viewer_shot.py --clip steps
 *  the page through `window.__compare`. */
const { t } = useI18n({ useScope: 'global' })
const route = useRoute()
const router = useRouter()
const q = parseCompareQuery(route.query)
useHead({ title: () => t('compare.title') })

// the kit's cloth motion (025): where the level offers it, the address over the viewer's stored choice (set in the match viewer)
const clothOffered = LEVELS[q.quality].effects.cloth
const clothOn = resolveCloth({ offered: clothOffered, address: q.cloth, stored: loadStoredCloth((() => { try { return window.localStorage } catch { return null } })()) })
const assets = useSceneAssets(q.match, { allowFar: q.far, kit: q.kit, layer: 'both', figure: q.figure, fx: q.fx, face: q.face, cloth: clothOffered })
const players = shallowRef<PlayerOption[]>([])
const track = shallowRef<Track | null>(null)
const previous = ref<PreviousMotion>('absent')
const hasPrevious = computed(() => previous.value === 'loaded')
const player = ref<string | null>(null)
const frame = ref(0)
const sampled = ref<number | null>(null)
const playing = ref(true)
const speed = ref<CompareSpeed>(q.speed)
const ghost = ref(q.ghost)
const view = ref<CompareView>(q.view)
const reference = useTemplateRef<InstanceType<typeof ReferenceVideo>>('reference')

const fps = computed(() => track.value?.meta.fps ?? 25)
const frames = computed(() => compareFrames(q.from, q.to, fps.value, track.value?.frames ?? 1))
const first = computed(() => frames.value.first)
const last = computed(() => frames.value.last)

function onLoaded(list: PlayerOption[], loaded: Track, motion: PreviousMotion) {
  players.value = list
  track.value = loaded
  previous.value = motion
  player.value = list.find((p) => p.id === q.player)?.id ?? list[0]?.id ?? null
  frame.value = first.value
}

// ---------- The original video ----------
const referenceMeta = computed(() => (track.value ? parseReference(track.value.meta.reference) : null))
const baseURL = useRuntimeConfig().app.baseURL
const base = computed(() => (track.value ? `${baseURL}data/${q.match}/` : ''))
const { height: windowHeight } = useWindowSize()
const referenceBox = computed(() => (referenceMeta.value ? referenceHeight(windowHeight.value) : 0))
watch([frame, playing, speed], () => reference.value?.sync(frame.value, playing.value, speed.value), { flush: 'post' })

// ---------- Page hook for clips (tools/viewer_shot.py --clip) ----------
onMounted(() => {
  Object.assign(window, {
    __compare: {
      get frames() { return [first.value, last.value] },
      setFrame(f: number) {
        playing.value = false
        frame.value = f
      },
      poseReady: (f: number) => sampled.value === f,
    },
  })
})
onBeforeUnmount(() => { Reflect.deleteProperty(window, '__compare') })

// ---------- Controls ----------
const playerOptions = computed(() => players.value.map((p) => ({ value: p.id, label: p.label })))
const speedOptions = COMPARE_SPEEDS.map((s) => ({ value: String(s), label: `${s}×` }))
const speedModel = computed({
  get: () => String(speed.value),
  set: (value: string) => { speed.value = COMPARE_SPEEDS.find((s) => String(s) === value) ?? speed.value },
})
const viewOptions = COMPARE_VIEWS.map((v) => ({ value: v, label: t(`compare.views.${v}`) }))
const time = computed(() => (frame.value / fps.value).toFixed(2))
const range = computed(() => ({ from: (first.value / fps.value).toFixed(1), to: (last.value / fps.value).toFixed(1) }))
const previousNote = computed(() => {
  if (previous.value === 'absent') return t('compare.noPrevious')
  return previous.value === 'failed' ? t('compare.previousFailed') : t('compare.legend')
})

function writeQuery() {
  const query: LocationQueryRaw = { ...route.query, speed: String(speed.value) }
  if (player.value) query.player = player.value
  if (ghost.value) delete query.ghost
  else query.ghost = '0'
  if (view.value === 'free') delete query.view
  else query.view = view.value
  void router.replace({ query })
}
watchDebounced([player, speed, ghost, view], writeQuery, { debounce: 150 })
</script>

<template>
  <StageLayout>
    <div class="absolute inset-x-0 top-0" :style="{ bottom: `${referenceBox}px` }">
      <CompareStage
        :assets="assets"
        :player-id="player"
        :frame="frame"
        :first="first"
        :last="last"
        :playing="playing"
        :speed="speed"
        :ghost="ghost"
        :view="view"
        :fx="q.fx"
        :quality="q.quality"
        :cloth="clothOn"
        @loaded="onLoaded"
        @frame="(f) => (frame = f)"
        @sampled="(f) => (sampled = f)"
      />
    </div>
    <ReferenceVideo
      v-if="referenceMeta"
      ref="reference"
      class="absolute inset-x-0 bottom-0"
      :style="{ height: `${referenceBox}px` }"
      :src="`${base}${referenceMeta.file}`"
      :reference="referenceMeta"
    />
    <StageBar>
      <b>{{ t('compare.heading') }}</b>
      <UiSelect v-model="player" class="w-60" :label="t('compare.player')" :options="playerOptions" />
      <UiButton variant="outline" size="sm" @click="playing = !playing">{{ playing ? t('compare.pause') : t('compare.play') }}</UiButton>
      <div class="w-28"><UiSelect v-model="speedModel" class="w-28" :label="t('compare.speed')" :options="speedOptions" /></div>
      <div class="w-36"><UiSelect v-model="view" class="w-36" :label="t('compare.view')" :options="viewOptions" /></div>
      <ShadcnLabel for="compare-ghost" class="flex items-center gap-2 text-muted-foreground">
        <ShadcnSwitch id="compare-ghost" v-model="ghost" :disabled="!hasPrevious" />
        {{ t('compare.ghost') }}
      </ShadcnLabel>
      <span class="text-muted-foreground">{{ t('compare.range', range) }} · {{ t('compare.time', { time }) }}</span>
      <span class="ml-auto text-xs text-muted-foreground">{{ previousNote }}</span>
      <ThemeSwitch />
    </StageBar>
    <OpenAnyway :assets="assets" overlay />
  </StageLayout>
</template>
