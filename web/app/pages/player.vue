<script setup lang="ts">
import { watchDebounced } from '@vueuse/core'
import type { LocationQueryRaw } from 'vue-router'
import { parsePlayerQuery } from '~/lib/query'
import { pickPlayer, startFrame } from '~/lib/player/roster'
import type { PlayerOption } from '~/lib/player/roster'
import { playerStatus, renderStatus } from '~/lib/player/status'
import type { LookSource } from '~/lib/player/status'
import type { StageStatus } from '~/composables/useThreeStage'

/** One player on their own as a 3D model with their video texture. The state lives in the query (written with
 *  router.replace, no reload); layer and kit are read when the models load, so a change mounts a fresh stage. */
const { t } = useI18n({ useScope: 'global' })
const route = useRoute()
const router = useRouter()
const q = parsePlayerQuery(route.query)
useHead({ title: () => t('player.title') })

const options = reactive({ allowFar: q.far, kit: q.kit, layer: q.layer, figure: q.figure, fx: q.fx, face: q.face })
const assets = useSceneAssets(q.match, options)

const players = shallowRef<PlayerOption[]>([])
const frames = ref(0)
const player = ref<string | null>(null) // set once the scene is loaded and the requested id is known to have poses
const frame = ref(0)
const tpose = ref(q.tpose)
const turn = ref(q.turn)
const wire = ref(false)

const stageStatus = ref<StageStatus>('loading')
const figure = ref<{ id: string, source: LookSource, standardFace: string | null } | null>(null)
const poseMissing = ref(false)

let loadedOnce = false // a remount after a layer or kit change keeps the player and frame the user chose
function onLoaded(list: PlayerOption[], count: number) {
  players.value = list
  frames.value = count
  player.value = pickPlayer(list, player.value ?? q.player)?.id ?? null
  frame.value = startFrame(loadedOnce ? frame.value : q.frame, count)
  loadedOnce = true
}

function onStatus(status: StageStatus) {
  stageStatus.value = status
  if (status === 'loading') figure.value = null
}

const status = computed(() => {
  if (stageStatus.value === 'error') return ''
  if (stageStatus.value === 'ready' && players.value.length === 0) return t('player.status.noFigures')
  if (!figure.value) return t('common.loading')
  return renderStatus(playerStatus({ ...figure.value, kit: options.kit, tpose: tpose.value, poseMissing: poseMissing.value }), t)
})

/** The page state goes back into the URL, so that a reload or a shared link shows the same figure. */
function writeQuery() {
  if (player.value === null) return
  const query: LocationQueryRaw = { ...route.query, player: player.value, frame: String(frame.value), layer: options.layer }
  if (turn.value) delete query.turn
  else query.turn = '0'
  if (tpose.value) query.tpose = '1'
  else delete query.tpose
  if (options.kit) delete query.kit
  else query.kit = '0'
  if (options.figure === 'legacy') query.figure = 'legacy'
  else delete query.figure
  void router.replace({ query })
}
watchDebounced([player, frame, tpose, turn, () => options.layer, () => options.kit], writeQuery, { debounce: 150 })
</script>

<template>
  <main class="fixed inset-0 overflow-hidden bg-background">
    <PlayerStage
      :key="`${options.layer}-${options.kit}-${options.figure}`"
      :assets="assets"
      :player-id="player"
      :frame="frame"
      :tpose="tpose"
      :turn="turn"
      :fx="q.fx"
      :quality="q.quality"
      :wire="wire"
      :cam="q.cam"
      @loaded="onLoaded"
      @figure="(id, source, standardFace) => (figure = { id, source, standardFace })"
      @pose-missing="(missing) => (poseMissing = missing)"
      @status="onStatus"
    />
    <PlayerBar
      v-model:player-id="player"
      v-model:frame="frame"
      v-model:turn="turn"
      v-model:tpose="tpose"
      v-model:kit="options.kit"
      v-model:layer="options.layer"
      v-model:wire="wire"
      :players="players"
      :frames="frames"
      :match="q.match"
      :status="status"
      :figure="options.figure"
    />
    <div v-if="assets.canOpenAnyway.value" class="absolute inset-0 flex items-center justify-center">
      <ShadcnButton variant="outline" @click="assets.openAnyway()">{{ t('scene.openAnyway') }}</ShadcnButton>
    </div>
  </main>
</template>
