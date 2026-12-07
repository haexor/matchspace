<script setup lang="ts">
/** A translucent bar over the scene of a StageLayout page, at its top (default) or bottom: the scene stays visible behind it. */
withDefaults(defineProps<{ at?: 'top' | 'bottom', as?: string }>(), { at: 'top', as: 'header' })
defineSlots<{ default(): unknown }>()
</script>

<template>
  <component
    :is="as"
    :class="[
      'absolute inset-x-0 flex flex-wrap items-center gap-x-4 gap-y-2 bg-background/80 px-4 py-2 backdrop-blur-sm',
      at === 'top' ? 'top-0' : 'bottom-0',
    ]"
  >
    <slot />
  </component>
</template>
