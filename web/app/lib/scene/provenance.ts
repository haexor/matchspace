// Where each visible attribute of a figure comes from (tools/provenance.py writes meta.looks.origin; the attribute list there and here
// must stay equal, tests/test_provenance.py checks it). A visible attribute without an entry is shown as default/unrecorded, never as
// measured. The scene shares are computed here from the entries, so they add up to 100 % by construction.

export const ATTRIBUTES = [
  'height', 'proportions', 'girth', 'hairStyle', 'hairColour', 'skin', 'shirt', 'shorts', 'socks', 'sleeves', 'baseLayer',
  'gloves', 'boots', 'number', 'numberPrint', 'lettering', 'faceSkin', 'faceShape', 'hairline', 'faceDetail',
] as const
export const SCENE_ATTRIBUTES = ['light', 'pitch'] as const
export const ORIGINS = ['measured', 'image-ai', 'default'] as const

export type Attribute = typeof ATTRIBUTES[number]
export type SceneAttribute = typeof SCENE_ATTRIBUTES[number]
export type Origin = typeof ORIGINS[number]
export interface OriginEntry { origin: Origin, source: string }

const UNRECORDED: OriginEntry = { origin: 'default', source: 'unrecorded' }

function entryOf(raw: unknown): OriginEntry {
  if (!raw || typeof raw !== 'object') return UNRECORDED
  const { origin, source } = raw as { origin?: unknown, source?: unknown }
  if (!ORIGINS.includes(origin as Origin) || typeof source !== 'string' || !source) return UNRECORDED
  return { origin: origin as Origin, source }
}

function block(looks: unknown): { players: Record<string, unknown>, scene: Record<string, unknown> } {
  const origin = (looks as { origin?: { players?: unknown, scene?: unknown } } | null | undefined)?.origin
  const asRecord = (v: unknown) => (v && typeof v === 'object' ? v as Record<string, unknown> : {})
  return { players: asRecord(origin?.players), scene: asRecord(origin?.scene) }
}

/** Every attribute of a player with its origin (unrecorded ones as default). */
export function originsOf(looks: unknown, player: string): Record<Attribute, OriginEntry> {
  const mine = block(looks).players[player] as Record<string, unknown> | undefined
  return Object.fromEntries(ATTRIBUTES.map((a) => [a, entryOf(mine?.[a])])) as Record<Attribute, OriginEntry>
}

export function sceneOrigins(looks: unknown): Record<SceneAttribute, OriginEntry> {
  const scene = block(looks).scene
  return Object.fromEntries(SCENE_ATTRIBUTES.map((a) => [a, entryOf(scene[a])])) as Record<SceneAttribute, OriginEntry>
}

/** Shares of the origins over all players' attributes and the scene attributes (sum 1; the scene attributes always count). */
export function originShares(looks: unknown, players: readonly string[]): Record<Origin, number> {
  const counts: Record<Origin, number> = { 'measured': 0, 'image-ai': 0, 'default': 0 }
  for (const p of players) for (const e of Object.values(originsOf(looks, p))) counts[e.origin]++
  for (const e of Object.values(sceneOrigins(looks))) counts[e.origin]++
  const total = counts.measured + counts['image-ai'] + counts.default
  return { 'measured': counts.measured / total, 'image-ai': counts['image-ai'] / total, 'default': counts.default / total }
}
