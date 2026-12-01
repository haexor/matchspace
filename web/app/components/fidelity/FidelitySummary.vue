<script setup lang="ts">
import { changeKind } from '~/lib/fidelity/report'
import type { ChangeKind, FidelityReport } from '~/lib/fidelity/report'

/** Summary of a fidelity report: per measure the mean with its change against the compared run and the tolerance, the score, the
 *  camera self-check, the pitch, the origin shares. */
const props = defineProps<{ report: FidelityReport }>()
const { t, te } = useI18n({ useScope: 'global' })

const ORDER = ['positionM', 'acrossM', 'alongM', 'iou', 'deltaE.all', 'deltaE.shirt', 'deltaE.shorts', 'deltaE.socks', 'deltaE.skin', 'deltaE.hair', 'ballM']
const fmt = (v: number | null | undefined, digits = 2) => (v == null ? '–' : v.toFixed(digits))
const pct = (v: number | undefined) => (v == null ? '–' : `${Math.round(v * 100)} %`)

const rows = computed(() => ORDER.filter((k) => props.report.summary.measures[k]).map((k) => {
  const m = props.report.summary.measures[k]!
  const change = props.report.comparison?.change[k] ?? null
  const tolerance = props.report.tolerances.mean[k] ?? null
  return {
    key: k, label: te(`fidelity.measure.${k}`) ? t(`fidelity.measure.${k}`) : k, mean: fmt(m.mean), n: m.n,
    floor: fmt(props.report.noiseFloor[k]), tolerance: fmt(tolerance), change: change == null ? '' : (change > 0 ? '+' : '') + change.toFixed(2),
    kind: changeKind(k, change, tolerance),
  }
}))

const KIND_CLASS: Record<ChangeKind, string> = { better: 'text-emerald-600', worse: 'font-semibold text-destructive', same: 'text-muted-foreground', none: 'text-muted-foreground' }
const drop = computed(() => props.report.comparison?.largestDrop ?? null)
const pitch = computed(() => props.report.summary.pitch)
const origins = computed(() => props.report.summary.origins)
</script>

<template>
  <section class="flex flex-col gap-2">
    <p class="text-base font-semibold">{{ t('fidelity.score', { score: fmt(report.summary.score, 1) }) }}</p>
    <p class="text-muted-foreground">
      {{ t('fidelity.counts', report.summary.counts) }} ·
      {{ t('fidelity.cameraCheck', { px: fmt(report.cameraCheck.lineMedianPx) }) }}
    </p>
    <p v-if="report.comparison" class="text-muted-foreground">{{ t('fidelity.against', { file: report.comparison.file }) }}</p>
    <div class="overflow-x-auto">
      <table class="w-full border-collapse text-left tabular-nums">
        <thead class="text-xs text-muted-foreground">
          <tr>
            <th class="py-1 pr-3 font-normal">{{ t('fidelity.column.measure') }}</th>
            <th class="py-1 pr-3 text-right font-normal">{{ t('fidelity.column.mean') }}</th>
            <th class="py-1 pr-3 text-right font-normal">{{ t('fidelity.column.n') }}</th>
            <th class="py-1 pr-3 text-right font-normal">{{ t('fidelity.column.floor') }}</th>
            <th class="py-1 pr-3 text-right font-normal">{{ t('fidelity.column.tolerance') }}</th>
            <th class="py-1 text-right font-normal">{{ t('fidelity.column.change') }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in rows" :key="r.key" class="border-t">
            <td class="py-1 pr-3">{{ r.label }}</td>
            <td class="py-1 pr-3 text-right">{{ r.mean }}</td>
            <td class="py-1 pr-3 text-right">{{ r.n }}</td>
            <td class="py-1 pr-3 text-right text-muted-foreground">{{ r.floor }}</td>
            <td class="py-1 pr-3 text-right text-muted-foreground">± {{ r.tolerance }}</td>
            <td class="py-1 text-right" :class="KIND_CLASS[r.kind]">{{ r.change }} <span v-if="r.kind !== 'none'">{{ t(`fidelity.change.${r.kind}`) }}</span></td>
          </tr>
        </tbody>
      </table>
    </div>
    <p v-if="drop" class="text-destructive">
      {{ t('fidelity.largestDrop', { id: drop.id, frame: drop.frame, measure: drop.measure, change: drop.change.toFixed(2) }) }}
    </p>
    <p v-if="pitch" class="text-muted-foreground">
      {{ t('fidelity.pitch', { deltaE: fmt(pitch.deltaE, 1), contrast: fmt(pitch.contrastRatio), stripes: fmt(pitch.stripeCorrelation) }) }}
    </p>
    <p v-if="origins" class="text-muted-foreground">
      {{ t('fidelity.origins', { measured: pct(origins.measured), ai: pct(origins['image-ai']), default: pct(origins.default) }) }}
    </p>
  </section>
</template>
