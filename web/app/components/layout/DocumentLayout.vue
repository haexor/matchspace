<script setup lang="ts">
import ThemeSwitch from '~/components/ThemeSwitch.vue'
/** The Document layout (DESIGN.md section 5): a page without a scene. A header row, then either a centred column that scrolls with
 *  the page, or (with the `sidebar` slot) a sidebar and a content area filling the window, each scrolling on its own. */
defineSlots<{ header(): unknown, default(): unknown, sidebar?(): unknown }>()
</script>

<template>
  <div :class="['flex flex-col text-sm', $slots.sidebar ? 'h-dvh' : 'min-h-dvh']">
    <header class="flex items-center gap-x-6 border-b px-4 py-2.5">
      <div class="flex flex-1 flex-wrap items-center gap-x-6 gap-y-1">
        <slot name="header" />
      </div>
      <ThemeSwitch />
    </header>
    <main v-if="$slots.sidebar" class="grid min-h-0 flex-1 grid-cols-[230px_1fr]">
      <aside class="min-h-0">
        <slot name="sidebar" />
      </aside>
      <section class="min-w-0 space-y-3 overflow-y-auto px-5 py-3">
        <slot />
      </section>
    </main>
    <main v-else class="mx-auto flex w-full max-w-6xl flex-col gap-6 p-4">
      <slot />
    </main>
  </div>
</template>
