<script setup lang="ts">
import { ATTRIBUTES } from '~/lib/play/profile'
import type { Ratings } from '~/lib/play/profile'

/** The panel of the play preview: name, speed, stamina bar and the nine ratings of the figure. */
const props = defineProps<{
  name: string
  /** km/h */
  speed: number
  /** Breath left in percent, 0 to 100. */
  stamina: number
  ratings: Ratings
}>()

const { t } = useI18n({ useScope: 'global' })
/** The bar takes the warning colour below a quarter. */
const low = computed(() => props.stamina < 25)
</script>

<template>
  <ShadcnCard class="min-w-52 gap-1 bg-background/80 px-4 py-3 text-xs backdrop-blur-sm">
    <b class="text-sm">{{ name }}</b>
    <div>{{ t('play.hud.speed', { value: speed.toFixed(1) }) }}</div>
    <UiProgress
      :value="stamina"
      :label="t('play.hud.stamina')"
      :class="['h-1.5', low ? '[&_[data-slot=progress-indicator]]:bg-warning' : '[&_[data-slot=progress-indicator]]:bg-success']"
    />
    <dl class="mt-1 grid grid-cols-[1fr_auto] gap-x-3 text-muted-foreground">
      <template v-for="key in ATTRIBUTES" :key="key">
        <dt>{{ t(`play.rating.${key}`) }}</dt>
        <dd class="text-right text-foreground">{{ ratings[key] }}</dd>
      </template>
    </dl>
  </ShadcnCard>
</template>
