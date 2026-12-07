<script setup lang="ts">
import { toast } from 'vue-sonner'
import DocumentLayout from '~/components/layout/DocumentLayout.vue'
import FidelityMoment from '~/components/fidelity/FidelityMoment.vue'
import FidelitySummary from '~/components/fidelity/FidelitySummary.vue'
import { parseFidelityReport, reportFile, worstFirst } from '~/lib/fidelity/report'
import type { FidelityReport } from '~/lib/fidelity/report'
import { parseFidelityQuery } from '~/lib/query'
import { sceneBase } from '~/lib/scene/track'

/** The owner's view of a scene's fidelity report (tools/fidelity_report.py): summary with changes and tolerances, the moments, per moment
 *  the players worst first with video | render | difference. The report and its images stay in the scene's git-ignored folder. */
const { t } = useI18n({ useScope: 'global' })
const route = useRoute()
const router = useRouter()
const q = parseFidelityQuery(route.query)
useHead({ title: () => t('fidelity.title') })

// the language-independent ready signal of tools/viewer_shot.py, as on the 3D pages
const state = ref<'loading' | 'ready' | 'error'>('loading')
useHead({ htmlAttrs: { 'data-viewer-state': state } })

const report = shallowRef<FidelityReport | null>(null)
const missing = ref(false)
const folder = ref('')
const momentFrame = ref<number | null>(q.moment)
const player = ref<string | null>(q.player)

onMounted(async () => {
  try {
    folder.value = `${sceneBase(useRuntimeConfig().app.baseURL, q.match)}fidelity/`
    const response = await fetch(`${folder.value}${reportFile(q.run)}`, { cache: 'no-cache' })
    if (response.status === 404) {
      missing.value = true
      state.value = 'ready'
      return
    }
    if (!response.ok) throw new Error(`${response.status} ${response.statusText}`)
    report.value = parseFidelityReport(await response.json())
    state.value = 'ready'
  } catch (error) {
    state.value = 'error'
    toast.error(t('fidelity.error', { message: error instanceof Error ? error.message : String(error) }), { id: 'fidelity-load' })
  }
})

const moment = computed(() => {
  const r = report.value
  if (!r?.moments.length) return null
  const wanted = momentFrame.value ?? r.comparison?.largestDrop?.frame ?? r.moments[0]!.frame
  return r.moments.find((m) => m.frame === wanted) ?? r.moments[0]!
})
const selected = computed(() => {
  const m = moment.value
  if (!m || !report.value) return null
  return m.players.some((p) => p.id === player.value && p.status === 'measured') ? player.value : worstFirst(m.players, report.value.noiseFloor)[0]?.id ?? null
})

function choose(frame: number | null, id: string | null) {
  momentFrame.value = frame
  player.value = id
  const query = { ...route.query }
  if (frame === null) delete query.moment
  else query.moment = String(frame)
  if (id === null) delete query.player
  else query.player = id
  void router.replace({ query })
}
</script>

<template>
  <DocumentLayout>
    <template #header>
      <h1 class="text-lg font-semibold">{{ t('fidelity.heading') }}</h1>
      <span class="text-muted-foreground">{{ q.match }} · {{ t('fidelity.run.label') }}: {{ q.run === 'latest' || q.run === 'baseline' ? t(`fidelity.run.${q.run}`) : q.run }}</span>
    </template>
    <p v-if="missing" class="rounded border p-4">{{ t('fidelity.empty', { scene: q.match }) }}</p>
    <template v-if="report">
      <FidelitySummary :report="report" />
      <p class="rounded border border-dashed p-3 text-xs text-muted-foreground">{{ t('fidelity.circularity') }}</p>
      <section class="flex flex-col gap-2">
        <h2 class="text-base font-semibold">{{ t('fidelity.moments') }}</h2>
        <div class="flex gap-2 overflow-x-auto pb-2">
          <UiButton
            v-for="m in report.moments"
            :key="m.frame"
            variant="ghost"
            class="h-auto shrink-0 flex-col gap-0 rounded border p-1 font-normal"
            :class="m.frame === moment?.frame ? 'border-primary ring-2 ring-primary' : ''"
            @click="choose(m.frame, null)"
          >
            <img :src="`${folder}${m.region}`" :alt="t('fidelity.moment', { frame: m.frame, time: m.time.toFixed(2) })" class="h-16">
            <span class="block text-xs tabular-nums">{{ m.frame }}</span>
          </UiButton>
        </div>
      </section>
      <FidelityMoment
        v-if="moment"
        :moment="moment"
        :folder="folder"
        :floor="report.noiseFloor"
        :selected="selected"
        @select="(id) => choose(moment?.frame ?? null, id)"
      />
    </template>
  </DocumentLayout>
</template>
