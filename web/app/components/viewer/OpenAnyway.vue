<script setup lang="ts">
import type { useSceneAssets } from '~/composables/useSceneAssets'

/** The "open anyway" action for a scene its quality gate refused (too far away, ball jumps): reloads the page with far=1. The
 *  reason comes as a toast from useSceneAssets; this shows only the action, and nothing while the scene is not refused.
 *  `overlay` centres it on the stage, where nothing else is shown; without it, it is a small button in a bar. */
defineProps<{
  assets: Pick<ReturnType<typeof useSceneAssets>, 'canOpenAnyway' | 'openAnyway'>
  overlay?: boolean
}>()

const { t } = useI18n({ useScope: 'global' })
</script>

<template>
  <div v-if="assets.canOpenAnyway.value && overlay" class="absolute inset-0 flex items-center justify-center">
    <UiButton variant="outline" @click="assets.openAnyway()">{{ t('scene.openAnyway') }}</UiButton>
  </div>
  <UiButton v-else-if="assets.canOpenAnyway.value" variant="outline" size="sm" @click="assets.openAnyway()">
    {{ t('scene.openAnyway') }}
  </UiButton>
</template>
