// The shown deviation of the cloth from its skinned place, low-passed over the cloth mesh (025). The engine moves the coarse cloth mesh
// as a whole (the hem trails and swings, a wave of a few decimetres) but also buckles single edges where the skinned shape is shorter
// than the fabric's rest length (behind the hip when it bends): on a coarse mesh such a buckle is one or two edges wide and shows as a
// crease that flickers from step to step. Averaging each moving point's deviation with its neighbours' a few times keeps the swing and
// takes those buckles out; the held points keep no deviation, so the swing fades into the held fabric.

/** Neighbours of each point of a triangle mesh (compressed rows). */
export interface Neighbours {
  start: Uint32Array
  list: Uint32Array
}

const cache = new WeakMap<ArrayLike<number>, Neighbours>()

export function neighboursOf(indices: ArrayLike<number>, count: number): Neighbours {
  const cached = cache.get(indices)
  if (cached) return cached
  const sets = Array.from({ length: count }, () => new Set<number>())
  for (let f = 0; f < indices.length; f += 3) {
    const a = indices[f]!, b = indices[f + 1]!, c = indices[f + 2]!
    sets[a]!.add(b); sets[a]!.add(c); sets[b]!.add(a); sets[b]!.add(c); sets[c]!.add(a); sets[c]!.add(b)
  }
  const start = new Uint32Array(count + 1)
  sets.forEach((s, v) => { start[v + 1] = start[v]! + s.size })
  const list = new Uint32Array(start[count]!)
  sets.forEach((s, v) => { list.set([...s], start[v]!) })
  const made = { start, list }
  cache.set(indices, made)
  return made
}

/**
 * Smooths the deviations (three floats per point) of the `moving` points in place, `iterations` times: each becomes the mean of itself
 * and its neighbours. `scratch` holds as many floats as `offset`.
 */
export function smoothOffsets(offset: Float32Array, n: Neighbours, moving: ArrayLike<number>, iterations: number, scratch: Float32Array): void {
  for (let it = 0; it < iterations; it++) {
    scratch.set(offset)
    for (let k = 0; k < moving.length; k++) {
      const v = moving[k]!, from = n.start[v]!, to = n.start[v + 1]!
      let x = scratch[3 * v]!, y = scratch[3 * v + 1]!, z = scratch[3 * v + 2]!
      for (let e = from; e < to; e++) {
        const u = n.list[e]!
        x += scratch[3 * u]!; y += scratch[3 * u + 1]!; z += scratch[3 * u + 2]!
      }
      const w = 1 / (1 + to - from)
      offset[3 * v] = x * w; offset[3 * v + 1] = y * w; offset[3 * v + 2] = z * w
    }
  }
}
