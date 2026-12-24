<script setup lang="ts">
const { locale } = useI18n()
const { dark } = useTheme()
useHead({ htmlAttrs: { lang: locale } })
</script>

<template>
  <div>
    <NuxtPage />
    <ShadcnSonnerToaster :theme="dark ? 'dark' : 'light'" />
  </div>
</template>
