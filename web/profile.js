// Player profile: FIFA-style ratings (0 to 99) per player and what follows from them physically (pace, acceleration, agility, jump height, stamina, shot power, ball control).
// Today the same profile applies to everyone (DEFAULT_RATINGS); later the values per player are in the scene (`entity.profile.ratings`, computed from measured matches,
// tools/player_rating.py) and everyone moves differently. The conversion is continuous and monotonic: a higher rating is never slower, never jumps lower.

export const ATTRIBUTES = [
  ['pace', 'Tempo'], ['acceleration', 'Beschleunigung'], ['agility', 'Wendigkeit'], ['jumping', 'Sprungkraft'], ['stamina', 'Ausdauer'],
  ['dribbling', 'Dribbling'], ['tackling', 'Zweikampf'], ['shooting', 'Schuss'], ['passing', 'Passspiel'],
];
export const DEFAULT_RATINGS = Object.fromEntries(ATTRIBUTES.map(([key]) => [key, 70]));
const GRAVITY = 9.81;

const lerp = (a, b, t) => a + (b - a) * Math.min(1, Math.max(0, t));

/** Ratings of a player: default, overridden by `entity.profile.ratings` (each value 0 to 99). */
export function ratingsOf(entity) {
  return { ...DEFAULT_RATINGS, ...(entity?.profile?.ratings ?? {}) };
}

/** Physical quantities from the ratings. Speeds in m/s, acceleration in m/s², turn rate in rad/s, times in s. */
export function physicsOf(ratings) {
  const r = (key) => (ratings[key] ?? 70) / 99;
  const sprintSpeed = lerp(4.6, 8.8, r('pace'));      // youth: rating 70 about 26 km/h, 99 about 32 km/h
  const jumpHeight = lerp(0.3, 0.9, r('jumping'));
  return {
    sprintSpeed,
    jogSpeed: 0.62 * sprintSpeed,                       // running without the shift key
    acceleration: lerp(4.0, 9.5, r('acceleration')),
    braking: lerp(7.0, 13.0, r('agility')),
    turnRate: lerp(6.0, 15.0, r('agility')),
    jumpHeight,
    jumpSpeed: Math.sqrt(2 * GRAVITY * jumpHeight),     // take-off speed for this jump height
    gravity: GRAVITY,
    sprintSeconds: lerp(5.0, 22.0, r('stamina')),       // how long a full breath lasts in a sprint
    recoverSeconds: lerp(14.0, 6.0, r('stamina')),      // how long full recovery takes standing/jogging
    shotSpeed: lerp(11.0, 26.0, r('shooting')),
    touch: lerp(0.35, 0.95, r('dribbling')),            // ball control: how close the ball stays to the foot (0 = far away, 1 = at the foot)
  };
}
