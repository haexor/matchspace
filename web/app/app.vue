<script setup lang="ts">
const { locale } = useI18n()
useHead({ htmlAttrs: { lang: locale } })
</script>

<template>
  <div>
    <NuxtPage />
    <ShadcnSonnerToaster />
  </div>
</template>
