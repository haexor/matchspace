<script setup lang="ts">
import { worstFirst } from '~/lib/fidelity/report'
import type { Moment } from '~/lib/fidelity/report'

/** One moment of a fidelity report: video and render side by side, the players worst first with their strips, the not measurable ones
 *  with their reason. */
const props = defineProps<{
  moment: Moment
  /** Url of the report folder (…/fidelity/), ending in a slash. */
  folder: string
  floor: Record<string, number | null>
  selected: string | null
}>()
const emit = defineEmits<{ select: [id: string] }>()
const { t } = useI18n({ useScope: 'global' })

const fmt = (v: number | null | undefined, digits = 2) => (v == null ? '–' : v.toFixed(digits))
const players = computed(() => worstFirst(props.moment.players, props.floor))
const measured = computed(() => players.value.flatMap((p) => (p.status === 'measured' ? [p] : [])))
const missing = computed(() => players.value.flatMap((p) => (p.status === 'measured' ? [] : [p])))
const ball = computed(() => (props.moment.ball.status === 'measured' && props.moment.ball.errorM != null
  ? t('fidelity.ball', { error: `${fmt(props.moment.ball.errorM)} m (${fmt(props.moment.ball.errorPx, 1)} px)` })
  : t('fidelity.ballNot')))
</script>

<template>
  <section class="flex flex-col gap-3">
    <h2 class="text-base font-semibold">{{ t('fidelity.moment', { frame: moment.frame, time: moment.time.toFixed(2) }) }}</h2>
    <img
      v-for="r in moment.regions"
      :key="r"
      :src="`${folder}${r}`"
      :alt="t('fidelity.moment', { frame: moment.frame, time: moment.time.toFixed(2) })"
      class="w-full rounded border"
    >
    <p class="text-muted-foreground">{{ ball }}</p>
    <p class="text-xs text-muted-foreground">{{ t('fidelity.strip') }}</p>
    <ul class="m-0 flex list-none flex-wrap gap-3 p-0">
      <li v-for="p in measured" :key="p.id">
        <UiButton
          variant="ghost"
          class="h-auto flex-col items-start gap-1 rounded border p-1 text-left font-normal whitespace-normal"
          :class="p.id === selected ? 'border-primary ring-2 ring-primary' : ''"
          @click="emit('select', p.id)"
        >
          <img :src="`${folder}${p.crop}`" :alt="p.id" class="h-40 max-w-full">
          <span class="font-medium">{{ p.id }}</span>
          <span class="text-xs text-muted-foreground tabular-nums">
            {{ t('fidelity.numbers', { position: fmt(p.positionM), iou: fmt(p.iou), shirt: fmt(p.deltaE.shirt, 1) }) }}
          </span>
        </UiButton>
      </li>
    </ul>
    <div v-if="missing.length">
      <h3 class="font-medium">{{ t('fidelity.notMeasurable') }}</h3>
      <ul class="m-0 list-none p-0 text-muted-foreground">
        <li v-for="p in missing" :key="p.id">{{ p.id }}: {{ p.status === 'notMeasurable' ? t(`fidelity.reason.${p.reason}`) : '' }}</li>
      </ul>
    </div>
  </section>
</template>
