import { describe, expect, it } from 'vitest'
import { createBall, createMover, stepBall, stepMover } from './movement'
import type { Ball, Mover } from './movement'
import { DEFAULT_RATINGS, physicsOf } from './profile'

const ph = physicsOf(DEFAULT_RATINGS)
const bounds = { x: 56.5, z: 38 }
const DT = 1 / 60
const idle = { dx: 0, dz: 0, sprint: false, jump: false }

function run(m: Mover, seconds: number, input: Partial<typeof idle>, ball?: Ball) {
  for (let i = 0; i < Math.round(seconds / DT); i++) {
    stepMover(m, { ...idle, ...input }, ph, DT, bounds)
    if (ball) stepBall(ball, m, ph, DT, false, bounds)
  }
  return m
}

describe('stepMover', () => {
  it('stays at rest without input', () => {
    const m = run(createMover(3, -2), 2, {})
    expect([m.x, m.z, m.vx, m.vz]).toEqual([3, -2, 0, 0])
    expect(m.stamina).toBe(1)
  })

  it('jogs at 0.62 of the sprint speed and sprints at full speed with shift', () => {
    const jog = run(createMover(), 4, { dx: 1 })
    expect(Math.hypot(jog.vx, jog.vz)).toBeCloseTo(ph.jogSpeed, 3)
    const sprint = run(createMover(), 4, { dx: 1, sprint: true })
    expect(Math.hypot(sprint.vx, sprint.vz)).toBeCloseTo(ph.sprintSpeed, 3)
  })

  it('scales the top speed with the length of the input and ignores the length above 1', () => {
    expect(Math.hypot(run(createMover(), 4, { dx: 0.5 }).vx)).toBeCloseTo(0.5 * ph.jogSpeed, 3)
    expect(Math.hypot(run(createMover(), 4, { dx: 3, dz: 4 }).vx, 0)).toBeGreaterThan(0)
    const strong = run(createMover(), 4, { dx: 3, dz: 4 })
    expect(Math.hypot(strong.vx, strong.vz)).toBeCloseTo(ph.jogSpeed, 3)
  })

  it('accelerates at most with the acceleration of the player', () => {
    const m = run(createMover(), 0.5, { dx: 1 })
    expect(Math.hypot(m.vx, m.vz)).toBeLessThanOrEqual(ph.acceleration * 0.5 + 1e-6)
  })

  it('never leaves the walkable area', () => {
    const m = run(createMover(bounds.x - 1, bounds.z - 1), 6, { dx: 1, dz: 1, sprint: true })
    expect(m.x).toBe(bounds.x)
    expect(m.z).toBe(bounds.z)
    const back = run(createMover(-bounds.x + 1, 0), 6, { dx: -1, sprint: true })
    expect(back.x).toBe(-bounds.x)
  })

  it('drains the stamina in a sprint, falls back to jog speed when it is empty and recovers standing', () => {
    const m = createMover()
    run(m, ph.sprintSeconds + 2, { dx: 1, sprint: true })
    expect(m.stamina).toBeLessThanOrEqual(0.02 + 1e-3)
    for (let i = 0; i < 5 / DT; i++) {
      stepMover(m, { ...idle, dx: 1, sprint: true }, ph, DT, bounds)
      expect(m.stamina).toBeLessThan(0.1) // held shift keeps it empty, the figure is mostly at jog speed
    }
    expect(Math.hypot(m.vx, m.vz)).toBeLessThan(ph.sprintSpeed)
    run(m, ph.recoverSeconds + 1, {})
    expect(m.stamina).toBe(1)
  })

  it('does not sprint without direction', () => {
    const m = run(createMover(), 1, { sprint: true })
    expect(m.sprinting).toBe(false)
    expect(m.stamina).toBe(1)
  })

  it('turns towards the direction of motion no faster than the turn rate', () => {
    const m = createMover(0, 0, 0) // faces +z
    m.vx = 5
    stepMover(m, { ...idle, dx: 1 }, ph, DT, bounds)
    expect(m.heading).toBeGreaterThan(0)
    expect(m.heading).toBeLessThanOrEqual(ph.turnRate * DT + 1e-9)
    run(m, 1, { dx: 1 })
    expect(m.heading).toBeCloseTo(Math.PI / 2, 3)
  })

  it('jumps once from the ground to the jump height and lands', () => {
    const m = createMover()
    stepMover(m, { ...idle, jump: true }, ph, DT, bounds)
    expect(m.grounded).toBe(false)
    let top = 0
    for (let i = 0; i < 120 && !m.grounded; i++) {
      stepMover(m, { ...idle, jump: true }, ph, DT, bounds) // held jump does not start a second one in the air
      top = Math.max(top, m.y)
    }
    expect(top).toBeCloseTo(ph.jumpHeight, 1)
    expect(m.grounded).toBe(true)
    expect(m.y).toBe(0)
    expect(m.landed).toBeGreaterThan(0)
    run(m, 1, {})
    expect(m.landed).toBe(0)
  })

  it('keeps one third of the control in the air', () => {
    const m = createMover()
    m.grounded = false
    m.y = 1
    stepMover(m, { ...idle, dx: 1 }, ph, DT, bounds)
    expect(m.vx).toBeCloseTo(ph.acceleration * 0.33 * DT, 6)
  })
})

describe('stepBall', () => {
  it('rolls, slows down and bounces back from the edge with 40 percent of its speed', () => {
    const ball = createBall(bounds.x - 0.5, 0)
    ball.vx = 10
    const m = createMover(-20, 0)
    for (let i = 0; i < 60; i++) stepBall(ball, m, ph, DT, false, bounds)
    expect(ball.x).toBeLessThanOrEqual(bounds.x)
    expect(ball.vx).toBeLessThan(0)
    expect(Math.abs(ball.vx)).toBeLessThan(0.4 * 10)
  })

  it('falls to the ground and stays there', () => {
    const ball = createBall(0, 0)
    ball.y = 2
    const m = createMover(-20, 0)
    for (let i = 0; i < 300; i++) stepBall(ball, m, ph, DT, false, bounds)
    expect(ball.y).toBeCloseTo(0.11, 3)
  })

  it('shoots along the heading only within reach', () => {
    const near = createBall(0.8, 0) // heading +x
    stepBall(near, createMover(), ph, DT, true, bounds)
    expect(near.vx).toBeGreaterThan(ph.shotSpeed * 0.95)
    expect(near.vy).toBeGreaterThan(0)
    const far = createBall(3, 0)
    stepBall(far, createMover(), ph, DT, true, bounds)
    expect(far.vx).toBe(0)
  })

  it('carries the ball in front of the foot with good ball control and loses it with poor control', () => {
    const distanceAfterRun = (dribbling: number) => {
      const p = physicsOf({ ...DEFAULT_RATINGS, dribbling })
      const m = { ...createMover(0, 0), vx: p.jogSpeed } // already running, the ball just ahead of the foot
      const ball = { ...createBall(0.6, 0), vx: p.jogSpeed }
      for (let i = 0; i < 240; i++) {
        stepMover(m, { ...idle, dx: 1 }, p, DT, bounds)
        stepBall(ball, m, p, DT, false, bounds)
      }
      return ball.x - m.x
    }
    const good = distanceAfterRun(99)
    const poor = distanceAfterRun(0)
    expect(good).toBeGreaterThan(0)
    expect(good).toBeLessThan(0.75)
    expect(Math.abs(poor)).toBeGreaterThan(0.75)
  })
})
