<script setup lang="ts">
import type { Quality } from '~/lib/scene/quality'
import { ignoresKeys } from '~/lib/play/keys'
import { createPlayScene } from '~/lib/play/play-scene'
import type { Figure } from '~/lib/play/play-scene'
import { playerOptions, pickPlayer } from '~/lib/player/roster'
import type { PlayerOption } from '~/lib/player/roster'
import type { FrameCallback, Stage, StageStatus } from '~/composables/useThreeStage'

/** The steerable figure on the pitch of the scene with its display and the key help. The figure is chosen by the page
 *  (`playerId`); keys and pointer belong to the scene unless the event starts in a control that has its own keys. */
const props = defineProps<{
  assets: ReturnType<typeof useSceneAssets>
  /** Selected player id (the first one when it is null or unknown). */
  playerId: string | null
  /** fx=0 of the address: no post-processing (read when the stage is built). */
  fx: boolean
  /** quality of the address (lib/scene/quality.ts, read when the stage is built). */
  quality: Quality
}>()

const emit = defineEmits<{
  loaded: [players: PlayerOption[]]
  figure: [id: string, look: boolean]
  status: [status: StageStatus]
}>()

const { t } = useI18n({ useScope: 'global' })
const host = ref<HTMLElement | null>(null)
const { status, slow } = useThreeStage(host, build, { camera: { fov: 50, near: 0.1, far: 2000 }, fx: props.fx, quality: props.quality })
watch(status, (s) => emit('status', s), { immediate: true })

const figure = shallowRef<Figure | null>(null)
const speed = ref(0)
const stamina = ref(100)
const name = computed(() => {
  const entity = figure.value?.entity
  if (!entity) return ''
  return entity.number ? t('play.hud.nameNumber', { id: entity.id, number: entity.number }) : t('play.hud.name', { id: entity.id })
})

/** Seconds between two updates of the display (speed and stamina change every frame, the digits need not). */
const HUD_INTERVAL = 0.1

async function build(stage: Stage): Promise<FrameCallback> {
  let closed = false
  stage.onDispose(() => { closed = true }) // the page may unmount while the assets load: nothing is created afterwards
  const { track, base, looks, avatars } = await props.assets.load(stage.onDispose)
  const factory = await avatars
  if (closed) return () => undefined
  const roster = factory ? playerOptions(track) : []
  emit('loaded', roster)
  if (!factory || roster.length === 0) return () => undefined

  const play = createPlayScene(stage, track, base, looks, factory)
  let selected: string | null = null
  function choose(id: string | null) {
    const option = pickPlayer(roster, id)
    if (!option || option.id === selected) return
    selected = option.id
    figure.value = play.select(option)
    emit('figure', option.id, figure.value.look)
  }
  choose(props.playerId)
  stage.onDispose(watch(() => props.playerId, choose))

  const keys = new Set<string>()
  const onKeyDown = (e: KeyboardEvent) => {
    if (ignoresKeys(e.target, e.code)) return
    keys.add(e.code)
    if (e.code === 'Space') e.preventDefault()
  }
  const onKeyUp = (e: KeyboardEvent) => keys.delete(e.code)
  const onBlur = () => keys.clear()
  window.addEventListener('keydown', onKeyDown)
  window.addEventListener('keyup', onKeyUp)
  window.addEventListener('blur', onBlur)
  stage.onDispose(() => {
    window.removeEventListener('keydown', onKeyDown)
    window.removeEventListener('keyup', onKeyUp)
    window.removeEventListener('blur', onBlur)
  })

  let sinceHud = 0
  return (dt) => {
    const state = play.update(dt, keys)
    sinceHud += dt
    if (sinceHud < HUD_INTERVAL) return
    sinceHud = 0
    speed.value = state.speed
    stamina.value = Math.round(state.stamina * 100)
  }
}
</script>

<template>
  <div class="absolute inset-0">
    <div ref="host" class="absolute inset-0" />
    <PlayHud v-if="figure" class="absolute bottom-3.5 left-3.5 z-10" :name="name" :speed="speed" :stamina="stamina" :ratings="figure.ratings" />
    <div class="pointer-events-none absolute right-3.5 bottom-3.5 z-10 max-w-64 text-right text-xs leading-relaxed text-muted-foreground [&_kbd]:mx-px [&_kbd]:rounded [&_kbd]:border [&_kbd]:bg-muted [&_kbd]:px-1.5 [&_kbd]:text-foreground">
      <!-- in the flow above the key help, which has the hint's usual corner here -->
      <QualityHint :slow="slow" :quality="quality" class="static! mb-2" />
      <p>
        <kbd>W</kbd><kbd>A</kbd><kbd>S</kbd><kbd>D</kbd> {{ t('play.help.run') }} · <kbd>{{ t('common.key.shift') }}</kbd> {{ t('play.help.sprint') }}
      </p>
      <p><kbd>{{ t('common.key.space') }}</kbd> {{ t('play.help.jump') }} · <kbd>E</kbd> {{ t('play.help.shoot') }}</p>
      <p>{{ t('play.help.camera') }}</p>
    </div>
  </div>
</template>

