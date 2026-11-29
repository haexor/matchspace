<script setup lang="ts">
import type { Size, Spot } from '~/lib/review/api'
import { drawFrame } from '~/lib/review/draw'
import { cropView, phaseOf, surfaceHeight, timelinePercent } from '~/lib/review/geometry'

/** Width of the drawing surface in pixels; CSS scales it to the available size. */
const VIEW_W = 1600
const SLOW_RATE = 0.5
/** The scene video of tools/review_server.py; a root-absolute path of that server, not an asset of the app. */
const VIDEO_URL = '/video'

const props = defineProps<{ spot: Spot, fps: number, lensSize: Size | null, zoom: number, slow: boolean, restart: number }>()
const { t } = useI18n()

const canvas = ref<HTMLCanvasElement | null>(null)
const video = ref<HTMLVideoElement | null>(null)
const frame = ref(0) // the displayed video frame; changes at most once per frame

const view = computed(() => cropView(props.spot.crop, props.lensSize, props.zoom))
const phase = computed(() => phaseOf(props.spot, frame.value))
const timeline = computed(() => timelinePercent(props.spot, frame.value))

let ctx: CanvasRenderingContext2D | null = null
let shownTime = 0 // time of the displayed video frame (exact via requestVideoFrameCallback)
let raf = 0
let frameCallback = 0
let hasFrameCallback = false

function fit() {
  const c = canvas.value
  if (!c) return
  c.width = VIEW_W
  c.height = surfaceHeight(view.value, VIEW_W)
}

function render() {
  const v = video.value
  if (!v || !ctx || v.readyState < 2) return
  frame.value = Math.round(shownTime * props.fps)
  drawFrame(ctx, {
    video: v,
    spot: props.spot,
    view: view.value,
    lensHeight: props.lensSize?.[1] ?? v.videoHeight / 2,
    fps: props.fps,
    frame: frame.value,
    estimatedLabel: (letter) => t('review.box.estimated', { letter }),
  })
}

/** Plays the window of the spot from its start. */
function start() {
  const v = video.value
  if (!v) return
  v.currentTime = props.spot.from / props.fps
  v.playbackRate = props.slow ? SLOW_RATE : 1
  v.play().catch(() => {}) // refused or interrupted by the next seek: the user can start it with the space bar
}

function loop() {
  raf = requestAnimationFrame(loop)
  const v = video.value
  if (!v || v.readyState < 2) return
  const { from, to } = props.spot
  if (v.currentTime >= to / props.fps || v.currentTime < from / props.fps - 0.2) v.currentTime = from / props.fps
  if (!hasFrameCallback) {
    shownTime = v.currentTime
    render()
  }
}

function onFrame(_now: number, meta: VideoFrameCallbackMetadata) {
  shownTime = meta.mediaTime
  render()
  frameCallback = video.value?.requestVideoFrameCallback(onFrame) ?? 0
}

watch([() => props.spot, () => props.restart], start, { flush: 'post' })
watch(view, () => { fit(); render() }, { flush: 'post' }) // resizing clears the canvas
watch(() => props.slow, (slow) => { if (video.value) video.value.playbackRate = slow ? SLOW_RATE : 1 })

onMounted(() => {
  ctx = canvas.value?.getContext('2d') ?? null
  hasFrameCallback = 'requestVideoFrameCallback' in HTMLVideoElement.prototype
  fit()
  start()
  raf = requestAnimationFrame(loop)
  if (hasFrameCallback) frameCallback = video.value?.requestVideoFrameCallback(onFrame) ?? 0
})

onBeforeUnmount(() => {
  cancelAnimationFrame(raf)
  const v = video.value
  if (!v) return
  if (hasFrameCallback) v.cancelVideoFrameCallback(frameCallback)
  v.pause()
  v.removeAttribute('src')
  v.load() // releases the connection to the server
})

defineExpose({
  togglePlay() {
    const v = video.value
    if (!v) return
    if (v.paused) v.play().catch(() => {})
    else v.pause()
  },
  /** One video frame back (-1) or forward (1); pauses. */
  step(direction: 1 | -1) {
    const v = video.value
    if (!v) return
    v.pause()
    v.currentTime += direction / props.fps
  },
})
</script>

<template>
  <div>
    <div class="relative flex justify-center rounded-md bg-black">
      <canvas ref="canvas" class="block h-auto max-h-[66vh] max-w-full" />
      <div class="absolute left-2 top-1.5 rounded bg-black/60 px-2 py-0.5 font-semibold text-white">
        {{ t(`review.phase.${phase}`) }}
      </div>
    </div>
    <div class="relative mb-3 mt-1.5 h-2 rounded bg-border" aria-hidden="true">
      <div class="absolute -top-[3px] h-3.5 w-0.5 bg-amber-500" :style="{ left: `${timeline.mark}%` }" />
      <div class="absolute top-0 h-2 w-0.5 bg-foreground" :style="{ left: `${timeline.head}%` }" />
    </div>
    <video ref="video" :src="VIDEO_URL" class="hidden" preload="auto" muted playsinline @ended="start" />
  </div>
</template>
