<script setup lang="ts">
import { ATTRIBUTES, ORIGINS, SCENE_ATTRIBUTES, originShares, originsOf, sceneOrigins } from '~/lib/scene/provenance'
import type { Origin } from '~/lib/scene/provenance'
import { attributeValue, percentages } from '~/lib/squad/origins'
import type { PlayerEntity } from '~/lib/scene/meta'
import type { Track } from '~/lib/scene/track'

/** Where each attribute of a figure comes from (019 US5): the scene's shares of measured, image-AI and default attributes, and per
 *  figure every attribute with its value and origin; an attribute nobody recorded is shown as such, never as measured. */
const props = defineProps<{ track: Pick<Track, 'entities' | 'meta'> | null }>()
const open = defineModel<boolean>('open', { required: true })
const { t } = useI18n({ useScope: 'global' })

const players = computed(() => (props.track?.entities ?? []).filter((e): e is PlayerEntity => e.kind === 'player'))
const looks = computed(() => props.track?.meta.looks)
const shares = computed(() => {
  const s = originShares(looks.value, players.value.map((p) => p.id))
  return Object.fromEntries(ORIGINS.map((o, i) => [o, percentages(ORIGINS.map((k) => s[k]))[i]])) as Record<Origin, number>
})
const chosen = ref<string>('')
watch(players, (list) => { if (!list.some((p) => p.id === chosen.value)) chosen.value = list[0]?.id ?? '' }, { immediate: true })
const figureOptions = computed(() => players.value.map((p) => ({ value: p.id, label: p.number != null && !p.label ? `${p.id} · ${p.number}` : p.id })))
const figure = computed(() => players.value.find((p) => p.id === chosen.value) ?? null)
const rows = computed(() => {
  const f = figure.value
  if (!f) return []
  const origins = originsOf(looks.value, f.id)
  return ATTRIBUTES.map((a) => ({ attribute: a, ...origins[a], value: attributeValue(looks.value, f, a) }))
})
const scene = computed(() => {
  const origins = sceneOrigins(looks.value)
  return SCENE_ATTRIBUTES.map((a) => ({ attribute: a, ...origins[a] }))
})
const badge: Record<Origin, string> = { 'measured': 'bg-emerald-600/20 text-emerald-300', 'image-ai': 'bg-amber-500/20 text-amber-300', 'default': 'bg-muted text-muted-foreground' }
</script>

<template>
  <ShadcnSheet v-model:open="open">
    <ShadcnSheetContent side="right" class="w-full overflow-y-auto sm:max-w-md">
      <ShadcnSheetHeader>
        <ShadcnSheetTitle>{{ t('squad.origins.title') }}</ShadcnSheetTitle>
        <ShadcnSheetDescription>
          {{ t('squad.origins.summary', { measured: shares.measured, ai: shares['image-ai'], default: shares.default }) }}
        </ShadcnSheetDescription>
      </ShadcnSheetHeader>
      <div class="flex flex-col gap-4 px-4 pb-6">
        <UiSelect v-model="chosen" :label="t('squad.origins.figure')" :options="figureOptions" />
        <table v-if="figure" class="w-full text-sm">
          <tbody>
            <tr v-for="row in rows" :key="row.attribute" class="border-b border-border/50">
              <td class="py-1 pr-2">{{ t(`squad.origins.attribute.${row.attribute}`) }}</td>
              <td class="py-1 pr-2">
                <span v-if="row.value?.colour" class="inline-block size-4 rounded border border-border align-middle" :style="{ background: row.value.colour }" :title="row.value.colour" />
                <span v-else-if="row.value?.text" class="font-mono text-xs">{{ row.value.text }}</span>
                <span v-else class="text-muted-foreground">–</span>
              </td>
              <td class="py-1 text-right">
                <span class="rounded px-1.5 py-0.5 text-xs" :class="badge[row.origin]" :title="row.source">
                  {{ row.source === 'unrecorded' ? t('squad.origins.unrecorded') : t(`squad.origins.origin.${row.origin}`) }}
                </span>
              </td>
            </tr>
          </tbody>
        </table>
        <div>
          <p class="mb-1 text-xs text-muted-foreground">{{ t('squad.origins.scene') }}</p>
          <table class="w-full text-sm">
            <tbody>
              <tr v-for="row in scene" :key="row.attribute" class="border-b border-border/50">
                <td class="py-1">{{ t(`squad.origins.attribute.${row.attribute}`) }}</td>
                <td class="py-1 text-right">
                  <span class="rounded px-1.5 py-0.5 text-xs" :class="badge[row.origin]" :title="row.source">
                    {{ row.source === 'unrecorded' ? t('squad.origins.unrecorded') : t(`squad.origins.origin.${row.origin}`) }}
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </ShadcnSheetContent>
  </ShadcnSheet>
</template>
