// The number of players the cloth can carry on this machine (025 US3, T036): the cloth measures its cost per player and step, and the
// limit of players simulated (cloth-lod.ts) follows it, so the steps keep their rate (RATE) instead of being dropped when the CPU is slower
// (a power profile, a phone). It drops at once to what fits and rises one player at a time with room to spare, holding each change for
// HOLD_SECONDS so the cost measured after it settles before the next.
import { RATE } from './cloth-time'

/** ms per step the worker may spend: three quarters of the time between two steps, the rest is room for the CPU's other work. */
export const WORKER_STEP_MS = 0.75 * 1000 / RATE
/** ms per step the page's thread may spend (without a worker): the 8 ms of plan.md above which the worker is needed. */
export const PAGE_STEP_MS = 8
/** Weight of a new measurement in the smoothed cost. */
const SMOOTH = 0.2
/** s: a change of the limit stands at least this long. */
export const HOLD_SECONDS = 1
/** One more player is taken only when the cost with it stays below this share of the budget. */
const RAISE = 0.85
/** Players simulated however slow the machine (a slower cloth then, as before). */
const MIN_PLAYERS = 1

/** The smoothed cost after a new measurement. */
export const smoothed = (previous: number | null, sample: number): number =>
  previous === null ? sample : previous + SMOOTH * (sample - previous)

export class PlayerBudget {
  /** Players that may be simulated now. */
  limit: number
  private changed = -Infinity

  /** `most`: the limit at most (CLOTH_PLAYERS); Infinity stays Infinity (every player, as on the compare page). */
  constructor(private readonly most: number) {
    this.limit = most
  }

  /** The limit for a cost of `cost` ms per player and step (null: not measured yet) under `budget` ms per step, at `now` (s). */
  update(cost: number | null, budget: number, now: number): number {
    if (cost === null || !(cost > 0) || this.most === Infinity || now - this.changed < HOLD_SECONDS) return this.limit
    const fits = Math.max(MIN_PLAYERS, Math.min(this.most, Math.floor(budget / cost)))
    const next = fits < this.limit ? fits : this.limit < this.most && cost * (this.limit + 1) <= RAISE * budget ? this.limit + 1 : this.limit
    if (next !== this.limit) {
      this.limit = next
      this.changed = now
    }
    return this.limit
  }
}
