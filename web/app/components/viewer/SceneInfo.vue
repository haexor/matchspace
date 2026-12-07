<script setup lang="ts">
import OpenAnyway from '~/components/viewer/OpenAnyway.vue'
import type { StageStatus } from '~/composables/useThreeStage'
import type { Track } from '~/lib/scene/track'
import type { useSceneAssets } from '~/composables/useSceneAssets'

/** Title, standing state and help text over the scene: the loading text while the scene loads, then the source, rate,
 *  pitch size and where the body poses come from. A refused scene shows the "open anyway" button (the reason is a toast).
 *  The text stands straight on the scene, which is dark in both themes, so it takes the dark tokens (class `dark`). */
const props = defineProps<{
  track: Track | null
  status: StageStatus
  /** For the "open anyway" action of a refused scene. */
  assets: Pick<ReturnType<typeof useSceneAssets>, 'canOpenAnyway' | 'openAnyway'>
  /** meter=1: the mean frame time (null until the first 5 s window) and the GPU that renders. */
  meter?: { frameMs: number | null, gpu: string } | null
}>()

const { t } = useI18n({ useScope: 'global' })

const round1 = (value: number) => Math.round(value * 10) / 10

const info = computed(() => {
  const track = props.track
  if (!track) return ''
  const summary = t('viewer.status.summary', {
    name: track.meta.source.name,
    fps: track.meta.fps,
    length: round1(track.length),
    width: round1(track.width),
  })
  const poses = track.poses
  if (!poses) return summary
  if (poses.synthetic) return summary + t('viewer.status.pose.synthetic')
  if (poses.estimatedShare === undefined) return summary + t('viewer.status.pose.estimated')
  return summary + t('viewer.status.pose.share', { percent: Math.round(poses.estimatedShare * 100) })
})
</script>

<template>
  <div class="dark pointer-events-none absolute inset-x-3 top-2.5 flex text-foreground items-start justify-between gap-4 [text-shadow:0_1px_3px_#000]">
    <div>
      <b class="text-base tracking-[0.04em]">{{ t('viewer.brand') }}</b>
      <p class="opacity-85">
        <template v-if="status === 'loading'">{{ t('scene.loading') }}</template>
        <template v-else>{{ info }}</template>
      </p>
      <p v-if="meter" class="opacity-85" data-meter>
        {{ meter.frameMs === null ? t('viewer.meter.waiting', { gpu: meter.gpu }) : t('viewer.meter.line', { ms: round1(meter.frameMs), gpu: meter.gpu }) }}
      </p>
      <div class="pointer-events-auto mt-2">
        <OpenAnyway :assets="assets" />
      </div>
    </div>
    <p class="hidden max-w-65 text-right text-xs opacity-70 min-[700px]:block">{{ t('viewer.help') }}</p>
  </div>
</template>
