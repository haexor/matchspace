<script setup lang="ts">
import { planSync } from '~/lib/scene/reference'
import type { ReferenceMeta } from '~/lib/scene/reference'

/** The original video below the scene. The page calls `sync` with the scene's frame, so that both run in step. The video area is
 *  black in both themes, so its label takes the dark tokens (class `dark`). */
const props = defineProps<{
  src: string
  reference: ReferenceMeta
}>()

const { t } = useI18n({ useScope: 'global' })
const video = useTemplateRef<HTMLVideoElement>('video')

/** Brings the video to scene frame `frame`; `playing` and `speed` as in the scene. */
function sync(frame: number, playing: boolean, speed: number): void {
  const el = video.value
  if (!el) return
  const plan = planSync(props.reference, { currentTime: el.currentTime, paused: el.paused, playbackRate: el.playbackRate }, frame, playing, speed)
  if (plan.playbackRate !== undefined) el.playbackRate = plan.playbackRate
  // a browser may refuse to start a video without a gesture: it then stays at its frame, which the next sync corrects
  if (plan.play) el.play().catch(() => undefined)
  if (plan.pause) el.pause()
  if (plan.seekTo !== undefined) el.currentTime = plan.seekTo
}

defineExpose({ sync })
</script>

<template>
  <div class="dark flex justify-center border-t border-border bg-black text-foreground">
    <video
      ref="video"
      class="h-full max-w-full object-contain"
      :src="src"
      muted
      playsinline
      preload="auto"
    />
    <span class="pointer-events-none absolute left-3 top-2 text-xs opacity-80 [text-shadow:0_1px_3px_#000]">{{ t('viewer.reference.tag') }}</span>
  </div>
</template>
