// Movement of a controlled player on the pitch: acceleration, turning, sprint with stamina, jump and a simple ball.
// Pure calculation (no graphics): state in, input in, new state. The values come from ./profile (adjustable per player).
import type { Physics } from './profile'

export interface Mover {
  x: number
  z: number
  vx: number
  vz: number
  /** Direction the figure faces, rad about y; local +z (forward) maps to (sin, cos). */
  heading: number
  /** Height above the ground (jump). */
  y: number
  vy: number
  grounded: boolean
  /** Step phase, 0 to 2π. */
  phase: number
  /** Airborne fraction, eased towards 0 or 1. */
  air: number
  /** Breath left, 0 to 1. */
  stamina: number
  sprinting: boolean
  /** Knee bend after landing, 0 to 1, decays on the ground. */
  landed: number
}

export interface MoveInput {
  /** Desired direction in world coordinates (length 0 to 1). */
  dx: number
  dz: number
  sprint: boolean
  jump: boolean
}

/** Half extents of the walkable area (m). */
export interface Bounds {
  x: number
  z: number
}

export interface Ball {
  x: number
  y: number
  z: number
  vx: number
  vy: number
  vz: number
  roll: number
}

export const BALL_RADIUS = 0.11

export function createMover(x = 0, z = 0, heading = Math.PI / 2): Mover {
  return { x, z, vx: 0, vz: 0, heading, y: 0, vy: 0, grounded: true, phase: 0, air: 0, stamina: 1, sprinting: false, landed: 0 }
}

const wrap = (a: number) => Math.atan2(Math.sin(a), Math.cos(a))

/**
 * One time step. In the air it only continues with a third of the acceleration (the take-off fixes the direction).
 */
export function stepMover(m: Mover, input: MoveInput, ph: Physics, dt: number, bounds: Bounds): Mover {
  const length = Math.hypot(input.dx, input.dz)
  const want = Math.min(1, length)
  const sprint = input.sprint && m.stamina > 0.02 && want > 0.1
  const top = want * (sprint ? ph.sprintSpeed : ph.jogSpeed)
  const ux = want > 0 ? input.dx / length : 0
  const uz = want > 0 ? input.dz / length : 0
  const tx = ux * top
  const tz = uz * top
  const speedUp = (tx * tx + tz * tz) > (m.vx * m.vx + m.vz * m.vz) ? ph.acceleration : ph.braking
  const control = m.grounded ? 1 : 0.33
  const dvx = tx - m.vx
  const dvz = tz - m.vz
  const dv = Math.hypot(dvx, dvz)
  const step = Math.min(dv, speedUp * control * dt)
  if (dv > 1e-6) {
    m.vx += dvx / dv * step
    m.vz += dvz / dv * step
  }
  m.x = Math.min(bounds.x, Math.max(-bounds.x, m.x + m.vx * dt))
  m.z = Math.min(bounds.z, Math.max(-bounds.z, m.z + m.vz * dt))
  const speed = Math.hypot(m.vx, m.vz)
  if (speed > 0.4) {
    const turn = wrap(Math.atan2(m.vx, m.vz) - m.heading)
    m.heading = wrap(m.heading + Math.sign(turn) * Math.min(Math.abs(turn), ph.turnRate * dt))
  }
  // Jump
  if (input.jump && m.grounded) {
    m.vy = ph.jumpSpeed
    m.grounded = false
  }
  if (!m.grounded) {
    m.vy -= ph.gravity * dt
    m.y += m.vy * dt
    if (m.y <= 0) {
      m.y = 0
      m.landed = Math.min(1, -m.vy / 4)
      m.vy = 0
      m.grounded = true
    }
  } else {
    m.landed = Math.max(0, m.landed - dt * 4)
  }
  m.air += ((m.grounded ? 0 : 1) - m.air) * Math.min(1, dt * 12)
  // Stamina
  m.sprinting = sprint
  m.stamina = Math.min(1, Math.max(0, m.stamina + (sprint ? -dt / ph.sprintSeconds : dt / ph.recoverSeconds * (speed < ph.jogSpeed * 1.1 ? 1 : 0.4))))
  // Step phase: run faster, change faster
  const norm = Math.min(1.25, speed / ph.sprintSpeed)
  m.phase = (m.phase + dt * 2 * Math.PI * (speed < 0.2 ? 0 : 0.8 + 1.3 * norm)) % (2 * Math.PI)
  return m
}

export function createBall(x = 0, z = 0): Ball {
  return { x, z, y: BALL_RADIUS, vx: 0, vz: 0, vy: 0, roll: 0 }
}

/** Ball: rolls and slows down, bounces on the ground, is taken along in front of the foot while running (ball control `ph.touch`) and shot in the viewing direction with `shoot`. */
export function stepBall(b: Ball, m: Mover, ph: Physics, dt: number, shoot: boolean, bounds: Bounds): Ball {
  const dx = b.x - m.x
  const dz = b.z - m.z
  const dist = Math.hypot(dx, dz)
  const fx = Math.sin(m.heading)
  const fz = Math.cos(m.heading)
  const ahead = dist > 1e-6 ? (dx * fx + dz * fz) / dist : 0
  const speed = Math.hypot(m.vx, m.vz)
  if (shoot && dist < 1.1 && m.y < 0.5) {
    b.vx = fx * ph.shotSpeed
    b.vz = fz * ph.shotSpeed
    b.vy = 0.12 * ph.shotSpeed
  } else if (dist < 0.75 && ahead > 0.2 && speed > 0.5 && m.y < 0.4) {
    // Ball in front of the foot: it runs along, close in front with high ball control (0.45 m), further away with low and jumps ahead
    const stick = ph.touch
    const target = 0.45 + (1 - stick) * 0.5
    const gx = m.x + fx * target
    const gz = m.z + fz * target
    b.vx += (gx - b.x) * 9 * dt * stick + (m.vx - b.vx) * Math.min(1, 6 * dt * stick)
    b.vz += (gz - b.z) * 9 * dt * stick + (m.vz - b.vz) * Math.min(1, 6 * dt * stick)
  } else if (dist < 0.42 && speed < 0.5) {
    const push = (0.42 - dist) * 6
    b.vx += (dx / Math.max(dist, 1e-3)) * push * dt * 10
    b.vz += (dz / Math.max(dist, 1e-3)) * push * dt * 10
  }
  b.vy -= 9.81 * dt
  b.y += b.vy * dt
  if (b.y <= BALL_RADIUS) {
    b.y = BALL_RADIUS
    b.vy = b.vy < -1 ? -b.vy * 0.5 : 0
  }
  const grounded = b.y <= 0.115
  const drag = grounded ? 0.55 : 0.05
  b.vx -= b.vx * drag * dt
  b.vz -= b.vz * drag * dt
  b.x += b.vx * dt
  b.z += b.vz * dt
  if (Math.abs(b.x) > bounds.x) {
    b.x = Math.sign(b.x) * bounds.x
    b.vx *= -0.4
  }
  if (Math.abs(b.z) > bounds.z) {
    b.z = Math.sign(b.z) * bounds.z
    b.vz *= -0.4
  }
  b.roll = Math.hypot(b.vx, b.vz)
  return b
}
