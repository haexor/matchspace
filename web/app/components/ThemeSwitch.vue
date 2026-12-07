<script setup lang="ts">
/** Switches between the light and the dark interface (DESIGN.md section 1); the choice is kept in this browser. */
const { t } = useI18n({ useScope: 'global' })
const { dark, setDark } = useTheme()
</script>

<template>
  <ShadcnLabel for="theme-dark" class="flex items-center gap-2 whitespace-nowrap text-muted-foreground">
    <ShadcnSwitch id="theme-dark" :model-value="dark" @update:model-value="setDark(Boolean($event))" />
    {{ t('theme.dark') }}
  </ShadcnLabel>
</template>
