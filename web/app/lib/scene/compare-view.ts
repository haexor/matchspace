// Camera angles of /compare: around the figure, relative to the way it runs (or looks, when it stays on the spot).

/** free: the page's default camera, the user orbits; the others stand relative to the figure's heading over the range. */
export const COMPARE_VIEWS = ['free', 'front', 'left', 'right', 'back', 'top'] as const
export type CompareView = (typeof COMPARE_VIEWS)[number]

/** Travel over the range (metres) from which its direction is the heading; below it the figure turns or stands. */
export const TRAVEL_FOR_HEADING = 1

const DISTANCE = 4.2
const EYE = 1.3
const LOOK_AT = 0.9
const TOP_HEIGHT = 5
const TOP_BACK = 0.8

interface Flat { x: number, z: number }
export interface CompareCamera {
  position: { x: number, y: number, z: number }
  target: { x: number, y: number, z: number }
}

/**
 * The figure's heading in radians (atan2(x, z), as the match camera's): the direction of travel from the first to the last frame of
 * the range when it is at least TRAVEL_FOR_HEADING long, else the way the head looks (nose minus head) at the first frame, else 0.
 */
export function figureHeading(travel: Flat | null, face: Flat | null): number {
  if (travel && Math.hypot(travel.x, travel.z) >= TRAVEL_FOR_HEADING) return Math.atan2(travel.x, travel.z)
  if (face && Math.hypot(face.x, face.z) > 1e-3) return Math.atan2(face.x, face.z)
  return 0
}

/**
 * Where the camera stands for `view` around a figure at the origin facing `heading`: front looks at its face, back at its back, left
 * and right at its sides (its own left and right), top from above and a little behind. free is the page's default, whatever the heading.
 */
export function compareCamera(view: CompareView, heading: number): CompareCamera {
  const target = { x: 0, y: LOOK_AT, z: 0 }
  if (view === 'free') return { position: { x: 0, y: EYE, z: DISTANCE }, target }
  const fx = Math.sin(heading), fz = Math.cos(heading)    // forward
  const lx = fz, lz = -fx                                  // the figure's left (forward turned a quarter to the left, y up)
  if (view === 'top') return { position: { x: -fx * TOP_BACK, y: TOP_HEIGHT, z: -fz * TOP_BACK }, target: { ...target, y: 0.5 } }
  const [dx, dz] = view === 'front' ? [fx, fz] : view === 'back' ? [-fx, -fz] : view === 'left' ? [lx, lz] : [-lx, -lz]
  return { position: { x: dx * DISTANCE, y: EYE, z: dz * DISTANCE }, target }
}
