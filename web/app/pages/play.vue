<script setup lang="ts">
import { parsePlayQuery } from '~/lib/query'
import { pickPlayer } from '~/lib/player/roster'
import type { PlayerOption } from '~/lib/player/roster'
import type { StageStatus } from '~/composables/useThreeStage'

/** Steer one player of a scene over the pitch (preview): the page holds the figure choice and the look status, the
 *  stage the scene, keys and display. The choice stays on the page (it is not written to the URL, as before). */
const { t } = useI18n({ useScope: 'global' })
const q = parsePlayQuery(useRoute().query)
useHead({ title: () => t('play.title') })
const assets = useSceneAssets(q.match, { allowFar: q.far, kit: q.kit, layer: 'both', figure: q.figure, fx: q.fx, face: q.face })

const players = shallowRef<PlayerOption[]>([])
const player = ref<string | null>(q.player)
const figure = ref<{ id: string, look: boolean } | null>(null)
const stageStatus = ref<StageStatus>('loading')

function onLoaded(list: PlayerOption[]) {
  players.value = list
  player.value = pickPlayer(list, player.value)?.id ?? null
}

const options = computed(() => players.value.map((p) => ({ value: p.id, label: p.label })))

/** The look status line (standing state, not the outcome of an action). */
const status = computed(() => {
  if (stageStatus.value === 'error') return ''
  if (stageStatus.value === 'ready' && players.value.length === 0) return t('play.status.noFigures')
  if (!figure.value) return t('common.loading')
  const clothing = t(q.kit ? 'play.status.clothing.kit' : 'play.status.clothing.bodyTexture')
  return t(figure.value.look ? 'play.status.withLook' : 'play.status.noLook', { clothing })
})

/** The figure takes the keys, so the select must not keep the focus after a choice (its trigger would swallow W A S D and Space):
 *  the focus returns to the trigger when the list has closed, which is the moment to let it go. */
const FOCUS_RETURN_MAX_MS = 2000
function release() {
  const onFocus = (e: FocusEvent) => {
    if (!(e.target instanceof HTMLElement) || e.target.getAttribute('role') !== 'combobox') return
    e.target.blur()
    done()
  }
  const timer = setTimeout(() => done(), FOCUS_RETURN_MAX_MS)
  function done() {
    document.removeEventListener('focusin', onFocus, true)
    clearTimeout(timer)
  }
  document.addEventListener('focusin', onFocus, true)
}
</script>

<template>
  <main class="fixed inset-0 overflow-hidden bg-background">
    <PlayStage
      :assets="assets"
      :player-id="player"
      :fx="q.fx"
      :quality="q.quality"
      @loaded="onLoaded"
      @figure="(id, look) => (figure = { id, look })"
      @status="(s) => (stageStatus = s)"
    />
    <header class="absolute inset-x-0 top-0 z-10 flex flex-wrap items-center gap-x-4 gap-y-2 bg-background/80 px-4 py-2 backdrop-blur-sm">
      <b>{{ t('play.heading') }}</b>
      <UiSelect v-model="player" class="w-60" :label="t('common.figure')" :options="options" @update:model-value="release" />
      <NuxtLink
        :to="{ path: '/player', query: { match: q.match, player: player ?? undefined, tpose: '1', far: q.far ? '1' : undefined } }"
        class="text-primary hover:underline"
      >
        {{ t('play.tpose.link') }}
      </NuxtLink>
      <ShadcnButton v-if="assets.canOpenAnyway.value" size="sm" variant="outline" @click="assets.openAnyway()">
        {{ t('scene.openAnyway') }}
      </ShadcnButton>
      <span class="ml-auto text-xs text-muted-foreground">{{ status }}</span>
    </header>
  </main>
</template>
