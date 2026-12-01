<script setup lang="ts">
import { watchDebounced } from '@vueuse/core'
import type { LocationQueryRaw, RouteLocationRaw } from 'vue-router'
import { parseSquadQuery } from '~/lib/query'
import type { SquadTeam } from '~/lib/squad/layout'
import type { Track } from '~/lib/scene/track'
import type { StageStatus } from '~/composables/useThreeStage'

/** Every figure of a scene in the T-pose side by side, grouped by team; a click on a figure, or its link in the list at
 *  the bottom (keyboard and screen readers), opens it on /player. The state lives in the query (router.replace, no
 *  reload); the figure model is read when the models load, so a change of it mounts a fresh stage. */
const { t } = useI18n({ useScope: 'global' })
const route = useRoute()
const router = useRouter()
const q = parseSquadQuery(route.query)
useHead({ title: () => t('squad.title') })

const options = reactive({ allowFar: q.far, kit: q.kit, layer: 'both' as const, figure: q.figure, fx: q.fx, face: q.face })
const assets = useSceneAssets(q.match, options)
const turn = ref(q.turn)
const back = ref(q.side === 'back')
const teams = shallowRef<SquadTeam[] | null>(null)
const sceneTrack = shallowRef<Pick<Track, 'entities' | 'meta'> | null>(null)
const origins = ref(q.origins)
const count = computed(() => teams.value?.reduce((n, team) => n + team.figures.length, 0) ?? null)
const stageStatus = ref<StageStatus>('loading')

const videoFace = computed({ get: () => options.face === 'video', set: (on: boolean) => { options.face = on ? 'video' : 'ai' } })

function writeQuery() {
  const { turn: _turn, side: _side, figure: _figure, face: _face, origins: _origins, ...rest } = route.query
  const query: LocationQueryRaw = { ...rest, match: q.match }
  if (!turn.value) query.turn = '0'
  if (back.value) query.side = 'back'
  if (options.figure === 'legacy') query.figure = 'legacy'
  if (options.face === 'video') query.face = 'video'
  if (origins.value) query.origins = '1'
  void router.replace({ query })
}
watchDebounced([turn, back, () => options.figure, () => options.face, origins], writeQuery, { debounce: 150 })
watch([() => options.figure, () => options.face], () => (teams.value = null))

/** Another scene: a full load (the assets belong to one scene). */
function openScene(match: string) {
  window.location.assign(router.resolve({ path: route.path, query: { ...route.query, match } }).href)
}

/** The figure on its own: /player in the T-pose, with the scene's settings. */
function playerRoute(id: string): RouteLocationRaw {
  const query: LocationQueryRaw = { match: q.match, player: id, tpose: '1' }
  for (const key of ['far', 'fx']) if (route.query[key] !== undefined) query[key] = route.query[key]      // quality gate and effects switch stay
  if (options.figure === 'legacy') query.figure = 'legacy'
  if (options.face === 'video') query.face = 'video'
  if (!options.kit) query.kit = '0'
  return { path: '/player', query }
}

function openPlayer(id: string) {
  void router.push(playerRoute(id))
}
</script>

<template>
  <main class="fixed inset-0 overflow-hidden bg-background">
    <SquadStage
      :key="`${options.figure}-${options.face}`"
      :assets="assets"
      :turn="turn"
      :side="back ? 'back' : 'front'"
      :fx="q.fx"
      :quality="q.quality"
      @loaded="(list, track) => { teams = list; sceneTrack = track }"
      @pick="openPlayer"
      @status="(s) => (stageStatus = s)"
    />
    <SquadBar
      v-model:turn="turn"
      v-model:back="back"
      v-model:figure="options.figure"
      v-model:video-face="videoFace"
      :match="q.match"
      :count="count"
      @scene="openScene"
      @origins="origins = true"
    />
    <SquadOrigins v-model:open="origins" :track="sceneTrack" />
    <nav
      v-if="teams?.length"
      :aria-label="t('squad.list.label')"
      class="absolute inset-x-0 bottom-0 flex max-h-[40vh] flex-wrap overflow-y-auto items-center gap-x-5 gap-y-1 bg-background/80 px-4 py-2 backdrop-blur-sm"
    >
      <div v-for="team in teams" :key="team.team" role="group" :aria-label="team.name" class="flex flex-wrap items-center gap-1">
        <span class="mr-1 text-xs text-muted-foreground" aria-hidden="true">{{ team.name }}</span>
        <ShadcnButton v-for="f in team.figures" :key="f.id" as-child size="sm" variant="outline" class="h-7 min-w-7 px-2">
          <NuxtLink
            :to="playerRoute(f.id)"
            :aria-label="f.girth ? t('squad.list.openGirth', { name: f.name, girth: t(`squad.girth.${f.girth}`) }) : t('squad.list.open', { name: f.name })"
          >
            {{ f.label }}<span v-if="f.girth" class="ml-1 text-[10px] text-muted-foreground">{{ t(`squad.girth.${f.girth}`) }}</span>
          </NuxtLink>
        </ShadcnButton>
      </div>
    </nav>
    <div v-if="stageStatus === 'ready' && count === 0" class="absolute inset-0 flex items-center justify-center text-muted-foreground">
      {{ t('squad.empty') }}
    </div>
    <div v-if="assets.canOpenAnyway.value" class="absolute inset-0 flex items-center justify-center">
      <ShadcnButton variant="outline" @click="assets.openAnyway()">{{ t('scene.openAnyway') }}</ShadcnButton>
    </div>
  </main>
</template>
