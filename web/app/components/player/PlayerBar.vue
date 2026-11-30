<script setup lang="ts">
import type { Figure, Layer } from '~/lib/query'
import type { PlayerOption } from '~/lib/player/roster'

/** The controls of the single-player page: figure, pose frame, turntable, rest pose, kit, layer and texture grid. */
const route = useRoute()
const props = defineProps<{
  players: PlayerOption[]
  frames: number
  match: string
  /** The look status line (standing state, not the outcome of an action). */
  status: string
  figure: Figure
}>()

const playerId = defineModel<string | null>('playerId', { required: true })
const frame = defineModel<number>('frame', { required: true })
const turn = defineModel<boolean>('turn', { required: true })
const tpose = defineModel<boolean>('tpose', { required: true })
const kit = defineModel<boolean>('kit', { required: true })
const layer = defineModel<Layer>('layer', { required: true })
const wire = defineModel<boolean>('wire', { required: true })

const { t } = useI18n({ useScope: 'global' })
const playerOptions = computed(() => props.players.map((p) => ({ value: p.id, label: p.label })))
const layerOptions = computed(() => (['both', 'skin', 'cloth'] as const).map((value) => ({ value, label: t(`player.layer.${value}`) })))
const frameModel = computed({ get: () => [frame.value], set: ([value]) => { if (value !== undefined) frame.value = value } })
const layerModel = computed({ get: () => layer.value, set: (value) => { if (value === 'both' || value === 'skin' || value === 'cloth') layer.value = value } })
const switches = computed(() => [
  { id: 'turn', label: t('player.turn.label'), model: turn },
  { id: 'tpose', label: t('common.tpose'), model: tpose },
  { id: 'kit', label: t('player.kit.label'), model: kit },
  { id: 'wire', label: t('player.wire.label'), model: wire },
])
</script>

<template>
  <header class="absolute inset-x-0 top-0 flex flex-wrap items-center gap-x-4 gap-y-2 bg-background/80 px-4 py-2 backdrop-blur-sm">
    <b>{{ t('player.heading') }}</b>
    <UiSelect v-model="playerId" class="w-60" :label="t('common.figure')" :options="playerOptions" />
    <ShadcnLabel class="flex items-center gap-2 text-muted-foreground">
      {{ t('player.pose.label') }}
      <ShadcnSlider v-model="frameModel" class="w-40" :min="0" :max="Math.max(0, frames - 1)" :step="1" />
    </ShadcnLabel>
    <ShadcnLabel v-for="s in switches" :key="s.id" :for="`player-${s.id}`" class="flex items-center gap-2 text-muted-foreground">
      <ShadcnSwitch :id="`player-${s.id}`" v-model="s.model.value" />
      {{ s.label }}
    </ShadcnLabel>
    <div class="w-56"><UiSelect v-model="layerModel" class="w-56" :label="t('player.layer.label')" :options="layerOptions" />
    <NuxtLink :to="{ path: '/play', query: { match, player: playerId ?? undefined } }" class="text-primary hover:underline">
      {{ t('player.play.link') }}
    </NuxtLink>
    <NuxtLink :to="{ path: '/squad', query: { match, figure: figure === 'legacy' ? 'legacy' : undefined, far: route.query.far, fx: route.query.fx } }" class="text-primary hover:underline">
      {{ t('player.squad.link') }}
    </NuxtLink>
    <span class="ml-auto text-xs text-muted-foreground">{{ status }}</span>
  </div></header>
</template>
