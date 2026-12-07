<script setup lang="ts">
/** The Stage layout (DESIGN.md section 5): a page whose content is a 3D scene filling the window. The default slot holds the scene
 *  and what sits over it (bars: StageBar, hints); `overlay` is centred on the stage for a hint or an empty state. */
defineSlots<{ default(): unknown, overlay?(): unknown }>()
</script>

<template>
  <main class="fixed inset-0 overflow-hidden bg-background text-sm">
    <slot />
    <div v-if="$slots.overlay" class="pointer-events-none absolute inset-0 flex items-center justify-center text-muted-foreground [&>*]:pointer-events-auto">
      <slot name="overlay" />
    </div>
  </main>
</template>
