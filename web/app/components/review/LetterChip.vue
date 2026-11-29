<script setup lang="ts">
import { letterColor } from '~/lib/review/geometry'

defineProps<{ letter: string }>()
</script>

<template>
  <ShadcnBadge class="min-w-6 justify-center px-1.5 py-0 font-bold text-white" :style="{ backgroundColor: letterColor(letter) }">
    {{ letter }}
  </ShadcnBadge>
</template>
