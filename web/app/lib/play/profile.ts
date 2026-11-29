// Player profile: FIFA-style ratings (0 to 99) per player and what follows from them physically (pace, acceleration, agility, jump height, stamina, shot power, ball control).
// Today the same profile applies to everyone (DEFAULT_RATINGS); later the values per player are in the scene (`entity.profile.ratings`, computed from measured matches,
// tools/player_rating.py) and everyone moves differently. The conversion is continuous and monotonic: a higher rating is never slower, never jumps lower.

/** The nine attributes; the display labels are catalogue keys (`play.rating.<attribute>`). */
export const ATTRIBUTES = ['pace', 'acceleration', 'agility', 'jumping', 'stamina', 'dribbling', 'tackling', 'shooting', 'passing'] as const

export type Attribute = (typeof ATTRIBUTES)[number]
export type Ratings = Record<Attribute, number>

/** Physical quantities of a player. Speeds in m/s, acceleration in m/s², turn rate in rad/s, times in s. */
export interface Physics {
  sprintSpeed: number
  /** Running without the shift key. */
  jogSpeed: number
  acceleration: number
  braking: number
  turnRate: number
  jumpHeight: number
  /** Take-off speed for this jump height. */
  jumpSpeed: number
  gravity: number
  /** How long a full breath lasts in a sprint. */
  sprintSeconds: number
  /** How long full recovery takes standing or jogging. */
  recoverSeconds: number
  shotSpeed: number
  /** Ball control: how close the ball stays to the foot (0 = far away, 1 = at the foot). */
  touch: number
}

const DEFAULT_RATING = 70
export const DEFAULT_RATINGS: Ratings = Object.fromEntries(ATTRIBUTES.map((key) => [key, DEFAULT_RATING])) as Ratings
const GRAVITY = 9.81

const lerp = (a: number, b: number, t: number) => a + (b - a) * Math.min(1, Math.max(0, t))

/** Ratings of a player: default, overridden by `entity.profile.ratings` (each value 0 to 99; a stored value that is no number is ignored). */
export function ratingsOf(entity: Readonly<Record<string, unknown>> | null | undefined): Ratings {
  const ratings: Ratings = { ...DEFAULT_RATINGS }
  const profile = entity?.profile
  const stored = typeof profile === 'object' && profile !== null ? (profile as { ratings?: unknown }).ratings : undefined
  if (typeof stored !== 'object' || stored === null) return ratings
  const values = stored as Record<string, unknown>
  for (const key of ATTRIBUTES) {
    const value = values[key]
    if (typeof value === 'number' && Number.isFinite(value)) ratings[key] = value
  }
  return ratings
}

/** Physical quantities from the ratings (a missing attribute counts as 70). */
export function physicsOf(ratings: Partial<Ratings>): Physics {
  const r = (key: Attribute) => (ratings[key] ?? DEFAULT_RATING) / 99
  const sprintSpeed = lerp(4.6, 8.8, r('pace')) // youth: rating 70 about 27 km/h, 99 about 32 km/h
  const jumpHeight = lerp(0.3, 0.9, r('jumping'))
  return {
    sprintSpeed,
    jogSpeed: 0.62 * sprintSpeed,
    acceleration: lerp(4.0, 9.5, r('acceleration')),
    braking: lerp(7.0, 13.0, r('agility')),
    turnRate: lerp(6.0, 15.0, r('agility')),
    jumpHeight,
    jumpSpeed: Math.sqrt(2 * GRAVITY * jumpHeight),
    gravity: GRAVITY,
    sprintSeconds: lerp(5.0, 22.0, r('stamina')),
    recoverSeconds: lerp(14.0, 6.0, r('stamina')),
    shotSpeed: lerp(11.0, 26.0, r('shooting')),
    touch: lerp(0.35, 0.95, r('dribbling')),
  }
}
