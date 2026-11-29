<script setup lang="ts">
import type { Answer, Decision, Spot } from '~/lib/review/api'
import * as decide from '~/lib/review/decisions'
import { isNumberSpot } from '~/lib/review/geometry'

const props = defineProps<{ spot: Spot, previous: Answer | undefined, kinds: string }>()
const emit = defineEmits<{ decide: [decision: Decision] }>()
const { t } = useI18n()

const numberSpot = computed(() => isNumberSpot(props.spot))
const letter = computed(() => decide.numberLetter(props.spot))
const lost = computed(() => decide.lostLetters(props.spot))
const autoAnswered = computed(() => props.previous?.source === 'auto')

// the page keys this component by spot and display, so the fields start from the earlier answer again after every answer
const mapping = reactive(decide.initialMapping(props.spot, props.previous))
const typed = ref<number | null>(props.previous?.numbers[letter.value] ?? null)

const question = computed(() => {
  const s = props.spot
  const kinds = props.kinds
  if (numberSpot.value) {
    return s.number !== null
      ? t('review.question.numberConfirm', { kinds, letter: letter.value, number: s.number })
      : t('review.question.numberAsk', { kinds, letter: letter.value })
  }
  return s.kinds.includes('control') ? t('review.question.control', { letter: letter.value }) : t('review.question.mapping', { kinds })
})

const proposalText = computed(() =>
  props.spot.after
    .map((p) => {
      const to = props.spot.proposal[p.letter]
      const target = to ? t('review.proposal.target', { letter: to }) : t('review.proposal.newPerson')
      return t('review.proposal.part', { letter: p.letter, target })
    })
    .join(', '),
)

const options = computed(() => [
  ...props.spot.before.map((b) => ({ value: b.letter, label: t('review.mapping.before', { letter: b.letter }) })),
  { value: 'other', label: t('review.mapping.none') },
  { value: 'unclear', label: t('review.mapping.unclear') },
])

const send = (d: Decision | null) => { if (d) emit('decide', d) }

defineExpose({
  /** Enter: a typed number is saved, else the proposal is confirmed. */
  confirm() {
    if (!numberSpot.value) send(decide.proposed())
    else if (typed.value !== null) send(decide.saveNumber(props.spot, typed.value))
    else send(decide.confirmNumber(props.spot))
  },
  swap() { if (decide.canSwap(props.spot)) send(decide.swapped()) },
  other() { if (decide.canMarkOther(props.spot)) send(decide.otherPerson(props.spot)) },
  unclear() { send(decide.unclear()) },
})
</script>

<template>
  <div>
    <p class="mb-2 text-base font-semibold">{{ question }}</p>
    <slot name="hint" />
    <div class="flex flex-wrap gap-2">
      <p v-if="autoAnswered" class="basis-full text-sm text-muted-foreground">{{ t('review.autoNote') }}</p>
      <template v-if="numberSpot">
        <UiButton v-if="spot.number !== null" variant="outline" @click="send(decide.confirmNumber(spot))">{{ t('review.button.confirm') }}</UiButton>
        <UiButton variant="outline" @click="send(decide.saveNumber(spot, typed))">{{ t('review.button.saveNumber') }}</UiButton>
        <UiButton variant="outline" @click="send(decide.unclear())">{{ t('review.button.notReadable') }}</UiButton>
      </template>
      <template v-else>
        <UiButton variant="outline" @click="send(decide.proposed())">{{ t('review.button.confirmProposal', { text: proposalText }) }}</UiButton>
        <UiButton v-if="decide.canSwap(spot)" variant="outline" @click="send(decide.swapped())">{{ t('review.button.swapped') }}</UiButton>
        <UiButton v-if="decide.canMarkOther(spot) && spot.before.length >= 1" variant="outline" @click="send(decide.otherPerson(spot))">
          {{ t('review.button.otherPerson') }}
        </UiButton>
        <UiButton variant="outline" @click="send(decide.unclear())">{{ t('review.button.unclear') }}</UiButton>
      </template>
    </div>

    <div v-if="!numberSpot" class="my-3 flex flex-col gap-3">
      <div v-for="p in spot.after" :key="p.letter" class="flex flex-wrap items-center gap-2">
        <i18n-t keypath="review.mapping.sitsOn" tag="span" class="flex items-center gap-1.5">
          <template #letter><ReviewLetterChip :letter="p.letter" /></template>
        </i18n-t>
        <div class="w-80 max-w-full">
          <UiSelect v-model="mapping[p.letter]" :options="options" :aria-label="t('review.mapping.sitsOn', { letter: p.letter })" />
        </div>
      </div>
      <i18n-t v-for="l in lost" :key="l" keypath="review.mapping.gone" tag="span" class="flex items-center gap-1.5 text-muted-foreground">
        <template #letter><ReviewLetterChip :letter="l" /></template>
      </i18n-t>
      <div>
        <UiButton variant="outline" @click="send(decide.mapped(mapping))">{{ t('review.button.saveMapping') }}</UiButton>
      </div>
    </div>

    <div v-else class="my-3 flex items-center gap-3">
      <ReviewLetterChip :letter="letter" />
      <ShadcnNumberField v-model="typed" :min="1" :max="99" :format-options="{ useGrouping: false }" class="w-28">
        <ShadcnNumberFieldContent>
          <ShadcnNumberFieldInput />
        </ShadcnNumberFieldContent>
      </ShadcnNumberField>
    </div>
  </div>
</template>
