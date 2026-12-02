<script setup lang="ts">
import { LOOK_PARTS, offered } from '~/lib/scene/camera-look'
import type { LookPart, LookParts, StoredLook } from '~/lib/scene/camera-look'
import type { Quality, QualityEffects } from '~/lib/scene/quality'

/** The camera look's switches in the match view (022 US4, contracts/viewer.md): one for the whole look, one per part. A switch applies
 *  on selection; the page keeps the choice (local storage). Parts the level does not offer are disabled with a hint. */
const props = defineProps<{
  /** What is on now (address, stored choice and level resolved). */
  parts: LookParts
  all: boolean
  effects: QualityEffects
  quality: Quality
}>()
const emit = defineEmits<{ change: [StoredLook['all'] | null, LookPart | null, boolean] }>()
const { t } = useI18n({ useScope: 'global' })

const rows = computed(() => LOOK_PARTS.map((part) => {
  const available = offered(part, props.effects)
  return {
    part,
    label: t(`viewer.film.part.${part}`),
    on: props.parts[part],
    disabled: !props.all || !available,
    hint: available ? null : t('viewer.film.needsHigh', { level: t('scene.quality.level.high') }),
  }
}))
</script>

<template>
  <ShadcnPopover>
    <ShadcnPopoverTrigger as-child>
      <UiButton variant="outline">{{ t('viewer.film.label') }}</UiButton>
    </ShadcnPopoverTrigger>
    <ShadcnPopoverContent class="w-72 space-y-3 text-sm">
      <p v-if="!effects.film" class="text-muted-foreground">
        {{ t('viewer.film.unavailable', { level: t(`scene.quality.level.${quality}`) }) }}
      </p>
      <template v-else>
        <ShadcnLabel for="film-all" class="flex items-center justify-between gap-2 font-medium">
          {{ t('viewer.film.all') }}
          <ShadcnSwitch id="film-all" :model-value="all" @update:model-value="emit('change', Boolean($event), null, Boolean($event))" />
        </ShadcnLabel>
        <div v-for="r in rows" :key="r.part" class="space-y-0.5">
          <ShadcnLabel :for="`film-${r.part}`" class="flex items-center justify-between gap-2 text-muted-foreground">
            {{ r.label }}
            <ShadcnSwitch
              :id="`film-${r.part}`"
              :model-value="r.on"
              :disabled="r.disabled"
              @update:model-value="emit('change', null, r.part, Boolean($event))"
            />
          </ShadcnLabel>
          <p v-if="r.hint" class="text-xs text-muted-foreground">{{ r.hint }}</p>
        </div>
      </template>
    </ShadcnPopoverContent>
  </ShadcnPopover>
</template>
