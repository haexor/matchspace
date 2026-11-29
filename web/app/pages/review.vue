<script setup lang="ts">
import { useEventListener } from '@vueuse/core'
import { toast } from 'vue-sonner'
import { useKindText } from '~/components/review/kinds'
import { fetchSpots, postAnswer, ReviewApiError, type Answer, type AnswerBody, type Decision, type ReviewData } from '~/lib/review/api'
import { answerCounts, clampIndex, nextOpenSpot, startIndex, zoomIn, zoomOut } from '~/lib/review/geometry'
import { parseReviewQuery } from '~/lib/query'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()

const data = shallowRef<ReviewData | null>(null)
const loaded = ref(false)
const index = ref(0)
const shown = ref(0) // counts every display of a spot, also of the same one, so the question and the video start again
const zoom = ref(1) // 1 = proposed crop; above closer, below further away
const slow = ref(false)
const repeat = ref(false)
let sending = false

const stage = useTemplateRef('stage')
const question = useTemplateRef('question')

const spots = computed(() => data.value?.spots ?? [])
const spot = computed(() => spots.value[index.value])

const progress = computed(() => {
  const d = data.value
  if (!d || !spot.value) return ''
  return t('review.progress', { n: index.value + 1, total: d.spots.length, ...answerCounts(d.answers), open: d.open })
})
useHead({
  title: () => (data.value && spot.value
    ? t('review.documentTitle', { n: index.value + 1, total: spots.value.length, scene: data.value.scene })
    : t('review.title')),
})

const kindText = useKindText()
const kbdClass = 'rounded border px-1 text-[11px]'
const keyHelp = computed(() => [
  { keys: ['Enter'], text: t('review.keys.confirm') },
  { keys: ['V'], text: t('review.keys.swapped') },
  { keys: ['N'], text: t('review.keys.other') },
  { keys: ['U'], text: t('review.keys.unclear') },
  { keys: ['←', '→'], text: t('review.keys.browse') },
  { keys: [t('common.key.space')], text: t('review.keys.pause') },
  { keys: [',', '.'], text: t('review.keys.frame') },
  { keys: ['+', '−'], text: t('review.keys.zoom') },
  { keys: ['S'], text: t('review.keys.slow') },
])

function show(i: number) {
  index.value = clampIndex(spots.value, i)
  shown.value++
  void router.replace({ query: { ...route.query, spot: String(index.value + 1) } })
}

function reportFailure(key: string, error: unknown, id?: string) {
  toast.error(t(key, { message: error instanceof Error ? error.message : String(error) }), { id })
}

onMounted(async () => {
  try {
    data.value = await fetchSpots(fetch)
  } catch (error) {
    reportFailure('review.error.load', error, 'review-load')
    return
  }
  loaded.value = true
  if (spots.value.length) show(startIndex(spots.value, data.value.answers, parseReviewQuery(route.query).spot))
})

async function send(decision: Decision) {
  const d = data.value
  const s = spot.value
  if (!d || !s || sending) return
  const body: AnswerBody = { spot: s.id, ...decision, repeat: repeat.value }
  sending = true
  let result
  try {
    result = await postAnswer(fetch, body)
  } catch (error) {
    // the text of a refusal says it all; anything else is "not saved" plus the reason, never a silent move on
    if (error instanceof ReviewApiError && error.kind === 'refused') toast.error(error.message)
    else reportFailure('review.error.notSaved', error)
    return
  } finally {
    sending = false
  }
  const answers: Record<string, Answer> = body.repeat
    ? d.answers
    : { ...d.answers, [s.id]: { ...body, source: 'hand' } }
  data.value = { ...d, answers, open: result.open }
  const next = nextOpenSpot(d.spots, answers, index.value)
  show(next >= 0 ? next : index.value)
  if (result.warnings.length) toast.warning(t('review.warning.prefix', { warnings: result.warnings.join(' · ') }), { duration: 10000 })
}

// Keys typed into a control belong to that control (the number field still takes Enter).
const OWN_KEYS = '[role=combobox], [role=listbox], [role=slider], [role=switch], select, textarea'

function onKey(e: KeyboardEvent) {
  if (!data.value || !spot.value || e.ctrlKey || e.metaKey || e.altKey) return
  const target = e.target instanceof Element ? e.target : null
  if (target?.closest(OWN_KEYS) || (target?.closest('input') && e.key !== 'Enter')) return
  switch (e.key) {
    case 'Enter': e.preventDefault(); question.value?.confirm(); break
    case 'v': case 'V': question.value?.swap(); break
    case 'n': case 'N': question.value?.other(); break
    case 'u': case 'U': question.value?.unclear(); break
    case 'ArrowRight': show(index.value + 1); break
    case 'ArrowLeft': show(index.value - 1); break
    case ' ': e.preventDefault(); stage.value?.togglePlay(); break
    case '+': case '=': zoom.value = zoomIn(zoom.value); break
    case '-': zoom.value = zoomOut(zoom.value); break
    case ',': stage.value?.step(-1); break
    case '.': stage.value?.step(1); break
    case 's': case 'S': slow.value = !slow.value; break
  }
}
useEventListener(document, 'keydown', onKey)
</script>

<template>
  <div class="flex h-screen flex-col">
    <header class="flex items-center gap-6 border-b px-4 py-2.5">
      <strong>{{ data?.scene ?? t('review.scene.placeholder') }}</strong>
      <span class="text-muted-foreground">{{ progress }}</span>
      <UiTooltip :tooltip="t('review.repeat.title')" class="ml-auto">
        <div class="ml-auto flex items-center gap-2 text-muted-foreground">
          <ShadcnSwitch id="review-repeat" v-model="repeat" />
          <ShadcnLabel for="review-repeat" class="cursor-pointer">{{ t('review.repeat.label') }}</ShadcnLabel>
        </div>
      </UiTooltip>
    </header>

    <p v-if="loaded && !spots.length" class="m-4 text-muted-foreground">{{ t('review.empty') }}</p>
    <main v-else-if="data && spot" class="grid min-h-0 flex-1 grid-cols-[230px_1fr]">
      <ReviewSpotList :spots="spots" :answers="data.answers" :fps="data.fps" :current="index" @select="show" />
      <section class="min-w-0 space-y-3 overflow-y-auto px-5 py-3">
        <ReviewStage
          ref="stage"
          :spot="spot"
          :fps="data.fps"
          :lens-size="data.lensSize"
          :zoom="zoom"
          :slow="slow"
          :restart="shown"
        />
        <ReviewQuestion
          ref="question"
          :key="`${spot.id}:${shown}`"
          :spot="spot"
          :previous="data.answers[spot.id]"
          :kinds="kindText(spot.kinds)"
          @decide="send"
        >
          <template #hint>
            <i18n-t keypath="review.hint" tag="p" class="mb-2.5 max-w-[70em] text-[13px] text-muted-foreground">
              <template #boxes><em>{{ t('review.hintBoxes') }}</em></template>
              <template #before><em>{{ t('review.hintBefore') }}</em></template>
              <template #key><kbd :class="kbdClass">U</kbd></template>
            </i18n-t>
          </template>
        </ReviewQuestion>
        <p class="text-xs text-muted-foreground">
          <span v-for="(item, i) in keyHelp" :key="i">
            <template v-if="i"> · </template>
            <template v-for="(k, j) in item.keys" :key="k"><template v-if="j">/</template><kbd :class="kbdClass">{{ k }}</kbd></template>
            {{ item.text }}
          </span>
        </p>
      </section>
    </main>
  </div>
</template>
