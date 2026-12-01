<script setup lang="ts">
import { lowerLevel } from '~/lib/scene/quality'
import type { Quality } from '~/lib/scene/quality'

/** A standing hint (not a toast) while the page draws too slowly for its quality level: names the lower level and how to choose it
 *  (019 US3, research R13). Nothing at the lowest level. */
const props = defineProps<{ slow: boolean, quality: Quality }>()
const { t } = useI18n({ useScope: 'global' })
const lower = computed(() => lowerLevel(props.quality))
</script>

<template>
  <p
    v-if="slow && lower"
    role="status"
    class="pointer-events-none absolute bottom-2 right-2 z-10 rounded bg-background/80 px-2 py-1 text-xs text-muted-foreground"
  >
    {{ t('scene.quality.slow', { level: t(`scene.quality.level.${lower}`), value: lower }) }}
  </p>
</template>
