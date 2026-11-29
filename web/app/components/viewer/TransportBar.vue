<script setup lang="ts">
import { Map as MapIcon, Pause, Play } from '@lucide/vue'
import type { CameraMode, LookMode } from '~/lib/query'
import { CAMERA_MODES, LOOK_MODES, SPEEDS } from '~/lib/scene/match-options'

/** The control bar at the bottom: play/pause, clock, timeline, speed, camera, player, look, original video, top view.
 *  The values are the page's; what the user changes is reported through the update events. */
const props = defineProps<{
  /** Number of frames of the scene (the timeline runs from 0 to frames - 1). */
  frames: number
  clock: string
  playing: boolean
  /** Entity index (as text) and label of every player that can be selected. */
  players: Array<{ value: string, label: string }>
  /** The look select is only useful where the scene has body poses. */
  hasPoses: boolean
  hasReference: boolean
}>()
const frame = defineModel<number>('frame', { required: true })
const speed = defineModel<string>('speed', { required: true })
const mode = defineModel<string>('mode', { required: true })
const player = defineModel<string>('player', { required: true })
const look = defineModel<string>('look', { required: true })
const showReference = defineModel<boolean>('showReference', { required: true })
defineEmits<{ togglePlay: [], topView: [] }>()

const { t, n } = useI18n({ useScope: 'global' })

const speedOptions = computed(() => SPEEDS.map((value) => ({ value: String(value), label: t('viewer.speed.option', { value: n(value) }) })))
const modeLabels = computed<Record<CameraMode, string>>(() => ({
  free: t('viewer.camera.free'),
  follow: t('viewer.camera.follow'),
  fp: t('viewer.camera.firstPerson'),
}))
const lookLabels = computed<Record<LookMode, string>>(() => ({
  body: t('viewer.look.body'),
  sticks: t('viewer.look.sticks'),
  simple: t('viewer.look.simple'),
}))
const modeOptions = computed(() => CAMERA_MODES.map((value) => ({ value, label: modeLabels.value[value] })))
const playerOptions = computed(() => [{ value: '-1', label: t('viewer.player.none') }, ...props.players])
const lookOptions = computed(() => LOOK_MODES.map((value) => ({ value, label: lookLabels.value[value] })))

const seek = computed({
  get: () => [frame.value],
  set: ([value]) => { if (value !== undefined) frame.value = value },
})
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-3 gap-y-2 bg-background/90 px-3 pt-4 pb-[calc(0.75rem+env(safe-area-inset-bottom,0px))] backdrop-blur-sm">
    <UiButtonIcon
      variant="outline"
      :icon="playing ? Pause : Play"
      :label="t('viewer.play.title')"
      @click="$emit('togglePlay')"
    />
    <span class="min-w-[9.5em] tabular-nums">{{ clock }}</span>
    <ShadcnSlider
      v-model="seek"
      class="min-w-30 flex-[1_1_15rem]"
      :min="0"
      :max="Math.max(1, frames - 1)"
      :step="1"
      :aria-label="t('viewer.seek.label')"
    />
    <div class="w-28">
      <UiSelect
        v-model="speed"
        :label="t('viewer.speed.label')"
        :options="speedOptions"
      />
    </div>
    <div class="w-44">
      <UiSelect
        v-model="mode"
        :label="t('viewer.camera.label')"
        :options="modeOptions"
      />
    </div>
    <div class="w-52">
      <UiSelect
        v-model="player"
        :label="t('viewer.player.label')"
        :options="playerOptions"
      />
    </div>
    <div v-if="hasPoses" class="w-36">
      <UiSelect
        v-model="look"
        :label="t('viewer.look.label')"
        :options="lookOptions"
      />
    </div>
    <ShadcnToggle
      v-if="hasReference"
      v-model="showReference"
      variant="outline"
      :title="t('viewer.reference.toggleTitle')"
    >
      {{ t('viewer.reference.toggle') }}
    </ShadcnToggle>
    <UiButton
      variant="outline"
      :prepend-icon="MapIcon"
      :tooltip="t('viewer.topview.title')"
      @click="$emit('topView')"
    >
      {{ t('viewer.topview.label') }}
    </UiButton>
  </div>
</template>
