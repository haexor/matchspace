// Scene time → cloth steps (025 research R6). The cloth steps at a fixed rate with the scene time, not with the wall clock: a paused
// scene stands still, a frame step forward gives that frame's steps. Anything the cloth cannot follow (a seek, time going backwards, a
// scene change, switching on) resets it to the bound place, which is exactly what is shown without cloth, so a reset never looks broken.

/** Steps per second of scene time. */
export const RATE = 30
/** At most this many steps in one call. A frame longer than JUMP resets the cloth, so this cap does not apply to it. */
export const MAX_STEPS = 3
/** s: a forward jump of the scene time beyond this is a seek and resets the cloth. */
export const JUMP = 0.1

export interface ClothClock {
  /** Scene time of the last call, null before the first. */
  last: number | null
  /** Scene time not yet stepped (s, below one step). */
  carry: number
  /** Set from outside to reset at the next call (switching on, scene change, a player entering). */
  pendingReset: boolean
}

export const clothClock = (): ClothClock => ({ last: null, carry: 0, pendingReset: false })

/**
 * How far the cloth moves for the scene time `time` (s): `reset` places it on the bound kit, otherwise `steps` fixed steps of 1/RATE.
 * `playing` does not change the rule (a paused scene does not move its time); it is passed for clarity at the call site and future use.
 */
export function advance(clock: ClothClock, time: number, playing: boolean): { steps: number, reset: boolean } {
  void playing
  const last = clock.last
  clock.last = time
  if (last === null || clock.pendingReset || time < last || time - last > JUMP) {
    clock.pendingReset = false
    clock.carry = 0
    return { steps: 0, reset: true }
  }
  const due = clock.carry + (time - last)
  const steps = Math.floor(due * RATE + 1e-9)
  clock.carry = steps > MAX_STEPS ? 0 : due - steps / RATE
  return { steps: Math.min(steps, MAX_STEPS), reset: false }
}
