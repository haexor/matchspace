<script setup lang="ts">
import type { Answer, Spot } from '~/lib/review/api'
import { useKindText } from './kinds'

const props = defineProps<{ spots: Spot[], answers: Record<string, Answer>, fps: number, current: number }>()
const emit = defineEmits<{ select: [index: number] }>()

const kindText = useKindText()
const list = ref<HTMLOListElement | null>(null)

type State = 'open' | 'done' | 'unclear' | 'auto'
function stateOf(s: Spot): State {
  const a = props.answers[s.id]
  if (!a) return 'open'
  return a.choice === 'unclear' ? 'unclear' : a.source === 'auto' ? 'auto' : 'done'
}
const GLYPH: Record<State, string> = { open: '', done: '✓', unclear: '?', auto: 'A' }
const GLYPH_CLASS: Record<State, string> = { open: '', done: 'text-success', unclear: 'text-warning', auto: 'text-muted-foreground' }

watch(() => props.current, () => list.value?.children[props.current]?.scrollIntoView({ block: 'nearest' }), { flush: 'post' })
onMounted(() => list.value?.children[props.current]?.scrollIntoView({ block: 'nearest' }))
</script>

<template>
  <ShadcnScrollArea class="h-full border-r">
    <ol ref="list" class="m-0 list-none p-0">
      <li v-for="(s, i) in spots" :key="s.id" class="border-b">
        <UiButton
          variant="ghost"
          class="h-auto w-full justify-between rounded-none px-3 py-1.5 text-left font-normal whitespace-normal"
          :class="{ 'bg-primary/20': i === current }"
          :aria-current="i === current ? 'true' : undefined"
          @click="emit('select', i)"
        >
          <span>
            <b>{{ i + 1 }}</b> · {{ (s.frame / fps).toFixed(1) }} s
            <span class="text-xs text-muted-foreground">{{ kindText(s.kinds) }}</span>
          </span>
          <span :class="GLYPH_CLASS[stateOf(s)]">{{ GLYPH[stateOf(s)] }}</span>
        </UiButton>
      </li>
    </ol>
  </ShadcnScrollArea>
</template>
