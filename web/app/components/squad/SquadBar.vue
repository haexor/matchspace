<script setup lang="ts">
import StageBar from '~/components/layout/StageBar.vue'
import ThemeSwitch from '~/components/ThemeSwitch.vue'
import type { Figure } from '~/lib/query'

/** The controls of the squad page: scene, turntables, back view, body model and face layer. The scene is applied on Enter. */
const props = defineProps<{
  match: string
  /** Number of figures shown; null while loading. */
  count: number | null
}>()

const emit = defineEmits<{ scene: [match: string], origins: [] }>()
const turn = defineModel<boolean>('turn', { required: true })
const back = defineModel<boolean>('back', { required: true })
const figure = defineModel<Figure>('figure', { required: true })
/** face=video: every figure shows its standard face, no image-AI face (019 US4). */
const videoFace = defineModel<boolean>('videoFace', { required: true })

const { t } = useI18n({ useScope: 'global' })
const scene = ref(props.match)
const figureOptions = computed(() => (['template', 'legacy'] as const).map((value) => ({ value, label: t(`squad.figure.${value}`) })))
const figureModel = computed({ get: () => figure.value, set: (value) => { if (value === 'template' || value === 'legacy') figure.value = value } })

function applyScene() {
  const name = scene.value.trim()
  if (name && name !== props.match) emit('scene', name)
}
</script>

<template>
  <StageBar>
    <b>{{ t('squad.heading') }}</b>
    <ShadcnLabel for="squad-scene" class="flex items-center gap-2 text-muted-foreground">
      {{ t('squad.scene') }}
      <ShadcnInput id="squad-scene" v-model="scene" class="w-56" @keydown.enter="applyScene" />
    </ShadcnLabel>
    <ShadcnLabel for="squad-turn" class="flex items-center gap-2 text-muted-foreground">
      <ShadcnSwitch id="squad-turn" v-model="turn" />
      {{ t('squad.turn') }}
    </ShadcnLabel>
    <ShadcnLabel for="squad-back" class="flex items-center gap-2 text-muted-foreground">
      <ShadcnSwitch id="squad-back" v-model="back" :disabled="turn" />
      {{ t('squad.back') }}
    </ShadcnLabel>
    <UiSelect v-model="figureModel" class="w-44" :label="t('squad.figure.label')" :options="figureOptions" />
    <ShadcnLabel for="squad-face" class="flex items-center gap-2 text-muted-foreground">
      <ShadcnSwitch id="squad-face" v-model="videoFace" />
      {{ t('squad.face') }}
    </ShadcnLabel>
    <UiButton size="sm" variant="outline" @click="emit('origins')">{{ t('squad.origins.button') }}</UiButton>
    <span v-if="count !== null" class="ml-auto text-xs text-muted-foreground">{{ t('squad.count', { count }, count) }}</span>
    <ThemeSwitch :class="{ 'ml-auto': count === null }" />
  </StageBar>
</template>
