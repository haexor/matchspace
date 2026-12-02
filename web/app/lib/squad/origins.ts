// The values the origins sheet of the squad page shows next to each attribute's origin (019 US5, T069): a colour swatch, a short text,
// or nothing when the scene holds no value for it (the origin then says default or unrecorded).
import type { Attribute } from '~/lib/scene/provenance'
import type { PlayerEntity } from '~/lib/scene/meta'

export interface AttributeValue {
  /** #rrggbb */
  colour?: string
  text?: string
}

type Rec = Record<string, unknown>
const rec = (v: unknown): Rec => (v && typeof v === 'object' ? v as Rec : {})

function hex(v: unknown): string | undefined {
  if (typeof v === 'string' && /^#[0-9a-f]{6}$/i.test(v)) return v.toLowerCase()
  if (Array.isArray(v) && v.length === 3 && v.every((c) => typeof c === 'number')) {
    return `#${v.map((c) => Math.max(0, Math.min(255, Math.round(c))).toString(16).padStart(2, '0')).join('')}`
  }
  return undefined
}

const round = (v: unknown, digits = 2) => (typeof v === 'number' ? v.toFixed(digits) : undefined)

/** The value of one attribute of a player as the scene stores it; null without one. Texts are data values (English tokens, numbers). */
export function attributeValue(looks: unknown, entity: PlayerEntity, attribute: Attribute): AttributeValue | null {
  const l = rec(looks), id = entity.id
  const team = rec(rec(rec(l.kit).teams)[entity.team])
  const worn = rec(rec(rec(l.kit).players)[id])
  const hair = rec(rec(l.hair)[id]), video = rec(rec(l.faceVideo)[id]), standard = rec(rec(l.faceStandard)[id])
  const build = rec(entity.build)
  const own = entity.kit as Rec | undefined
  const value: AttributeValue = {}
  switch (attribute) {
    case 'height': value.text = round(build.heightM) && `${round(build.heightM)} m`; break
    case 'girth': value.text = build.girth != null && typeof build.girthClass === 'string' ? `${build.girthClass} (${round(build.girth)})` : undefined; break
    case 'hairStyle': value.text = typeof hair.style === 'string' ? hair.style : undefined; break
    case 'hairColour': value.colour = hex(hair.colour); break
    case 'skin': value.colour = hex(rec(l.skinVideo)[id] ?? rec(l.skin)[id]); break
    case 'shirt': case 'shorts': case 'socks': value.colour = hex(own?.[attribute]); break
    case 'sleeves': value.text = !own && typeof team.sleeves === 'string' ? team.sleeves : undefined; break
    case 'baseLayer': case 'gloves': case 'boots': value.colour = hex(worn[attribute]); break
    case 'number': value.text = entity.number != null && !entity.label ? String(entity.number) : undefined; break
    case 'numberPrint': value.colour = own ? undefined : hex(rec(team.number).colour); break
    case 'faceSkin': value.colour = hex(video.skin); break
    case 'faceShape': value.text = round(video.shape); break
    case 'hairline': value.text = round(video.hairline); break
    case 'faceDetail': value.text = standard.use === true && typeof standard.face === 'string' ? standard.face : undefined; break
    default: break
  }
  return value.colour || value.text ? value : null
}

/** Shares as whole percentages that add up to 100 (largest remainder), in the order given. */
export function percentages(shares: readonly number[]): number[] {
  const raw = shares.map((s) => s * 100)
  const out = raw.map(Math.floor)
  let rest = 100 - out.reduce((a, b) => a + b, 0)
  for (const i of raw.map((v, i) => [v - Math.floor(v), i] as const).sort((a, b) => b[0] - a[0]).map(([, i]) => i)) {
    if (rest <= 0) break
    out[i]!++
    rest--
  }
  return out
}
