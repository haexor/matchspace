<script setup lang="ts">
import type { Quality } from '~/lib/scene/quality'

/** The cloth switch of the viewer (025 T027): applies on selection; the page keeps the choice (local storage). Where the level does not
 *  offer the cloth it is disabled with a hint. */
defineProps<{
  on: boolean
  offered: boolean
  failed: boolean
  quality: Quality
}>()
const emit = defineEmits<{ change: [boolean] }>()
const { t } = useI18n({ useScope: 'global' })
</script>

<template>
  <div class="space-y-0.5">
    <ShadcnLabel for="cloth-motion" class="flex items-center gap-2">
      <ShadcnSwitch id="cloth-motion" :model-value="on" :disabled="!offered" @update:model-value="emit('change', Boolean($event))" />
      {{ t('viewer.cloth.label') }}
    </ShadcnLabel>
    <p v-if="failed" class="text-xs text-muted-foreground">
      {{ t('viewer.cloth.loadFailed') }}
    </p>
    <p v-else-if="!offered" class="text-xs text-muted-foreground">
      {{ t('viewer.cloth.unavailable', { level: t(`scene.quality.level.${quality}`) }) }}
    </p>
  </div>
</template>
