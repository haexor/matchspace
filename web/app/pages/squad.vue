<script setup lang="ts">
import { watchDebounced } from '@vueuse/core'
import type { LocationQueryRaw } from 'vue-router'
import { parseSquadQuery } from '~/lib/query'
import type { StageStatus } from '~/composables/useThreeStage'

/** Every figure of a scene in the T-pose side by side, grouped by team; a click opens the figure on /player. The state
 *  lives in the query (router.replace, no reload); the figure model is read when the models load, so a change of it
 *  mounts a fresh stage. */
const { t } = useI18n({ useScope: 'global' })
const route = useRoute()
const router = useRouter()
const q = parseSquadQuery(route.query)
useHead({ title: () => t('squad.title') })

const options = reactive({ allowFar: q.far, kit: q.kit, layer: 'both' as const, figure: q.figure, fx: q.fx })
const assets = useSceneAssets(q.match, options)
const turn = ref(q.turn)
const back = ref(q.side === 'back')
const count = ref<number | null>(null)
const stageStatus = ref<StageStatus>('loading')

function writeQuery() {
  const { turn: _turn, side: _side, figure: _figure, ...rest } = route.query
  const query: LocationQueryRaw = { ...rest, match: q.match }
  if (!turn.value) query.turn = '0'
  if (back.value) query.side = 'back'
  if (options.figure === 'legacy') query.figure = 'legacy'
  void router.replace({ query })
}
watchDebounced([turn, back, () => options.figure], writeQuery, { debounce: 150 })
watch(() => options.figure, () => (count.value = null))

/** Another scene: a full load (the assets belong to one scene). */
function openScene(match: string) {
  window.location.assign(router.resolve({ path: route.path, query: { ...route.query, match } }).href)
}

function openPlayer(id: string) {
  const query: LocationQueryRaw = { match: q.match, player: id, tpose: '1' }
  for (const key of ['far', 'fx']) if (route.query[key] !== undefined) query[key] = route.query[key]      // quality gate and effects switch stay
  if (options.figure === 'legacy') query.figure = 'legacy'
  if (!options.kit) query.kit = '0'
  void router.push({ path: '/player', query })
}
</script>

<template>
  <main class="fixed inset-0 overflow-hidden bg-background">
    <SquadStage
      :key="options.figure"
      :assets="assets"
      :turn="turn"
      :side="back ? 'back' : 'front'"
      :fx="q.fx"
      @loaded="(n) => (count = n)"
      @pick="openPlayer"
      @status="(s) => (stageStatus = s)"
    />
    <SquadBar v-model:turn="turn" v-model:back="back" v-model:figure="options.figure" :match="q.match" :count="count" @scene="openScene" />
    <div v-if="stageStatus === 'ready' && count === 0" class="absolute inset-0 flex items-center justify-center text-muted-foreground">
      {{ t('squad.empty') }}
    </div>
    <div v-if="assets.canOpenAnyway.value" class="absolute inset-0 flex items-center justify-center">
      <ShadcnButton variant="outline" @click="assets.openAnyway()">{{ t('scene.openAnyway') }}</ShadcnButton>
    </div>
  </main>
</template>
