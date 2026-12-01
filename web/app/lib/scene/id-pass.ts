// The `ids` pass of the fidelity report (tools/fidelity_report.py, contracts/viewer.md of specs/019): every figure and the ball drawn in a
// flat colour that names the entity and the body region, so that the report can cut the render into silhouettes and regions exactly.
// The materials are clones of the figure's own with only the colour output replaced, so the hair cards' alpha test and the body's
// `cover` discard (template.ts) cut exactly as in the normal picture. Everything else of the scene is hidden for the pass and restored after.
import * as THREE from 'three'

export const REGIONS = ['other', 'skin', 'hair', 'shirt', 'shorts', 'socks', 'boots'] as const
export type RegionName = typeof REGIONS[number]
/** `r` of the ball; a figure has `r` = entity index + 1, the background 0. */
export const BALL_CODE = 255

/** Body region of a figure mesh by its name (template figure: Body, Hair_*, Eyebrows, Garment_*; previous figure: Kit_*). */
export function regionOf(name: string): RegionName {
  if (name === 'Body' || name.startsWith('Body')) return 'skin'
  if (name.startsWith('Hair_') || name.startsWith('Eyebrows')) return 'hair'
  const garment = /^(?:Garment|Kit)_([a-z]+)/.exec(name)?.[1]
  if (garment?.startsWith('shirt')) return 'shirt' // shirt and shirtLong
  if (garment === 'shorts') return 'shorts'
  if (garment === 'socks') return 'socks'
  if (garment === 'boots') return 'boots'
  return 'other'
}

/** Colour (0..255) of an entity index (or the ball) and a region. */
export function idColour(entity: number | 'ball', region: RegionName): [number, number, number] {
  const r = entity === 'ball' ? BALL_CODE : entity + 1
  if (r < 1 || r > BALL_CODE || (entity !== 'ball' && r === BALL_CODE)) throw new RangeError(`entity ${entity} has no id colour`)
  return [r, REGIONS.indexOf(region), 0]
}

export interface IdLegend {
  /** entities[r - 1] is the entity id of colour `r`. */
  entities: string[]
  /** regions[g] is the region of colour `g`. */
  regions: RegionName[]
}

export function legend(entityIds: readonly string[]): IdLegend {
  return { entities: [...entityIds], regions: [...REGIONS] }
}

/** Entity id and region of a decoded colour; null for the background or an unknown code. */
export function decode(colour: readonly [number, number, number], l: IdLegend): { entity: string, region: RegionName } | null {
  const [r, g] = colour
  if (r === 0) return null
  const entity = r === BALL_CODE ? 'ball' : l.entities[r - 1]
  const region = l.regions[g]
  return entity && region ? { entity, region } : null
}

/** Clone of `source` that draws the flat colour `rgb` (0..255) instead of its shading; discards and alpha test stay. */
export function flatMaterial(source: THREE.Material, rgb: readonly [number, number, number]): THREE.Material {
  const m = source.clone()
  const colour = new THREE.Vector3(rgb[0] / 255, rgb[1] / 255, rgb[2] / 255)
  m.onBeforeCompile = (shader, renderer) => {
    source.onBeforeCompile(shader, renderer)
    shader.uniforms.idColour = { value: colour }
    shader.fragmentShader = `uniform vec3 idColour;\n${shader.fragmentShader.replace(/\}\s*$/, '\tgl_FragColor = vec4( idColour, 1.0 );\n}\n')}`
  }
  m.customProgramCacheKey = () => `matchspace-ids|${source.customProgramCacheKey()}`
  Object.assign(m, { transparent: false, blending: THREE.NoBlending, depthWrite: true, fog: false, toneMapped: false, alphaToCoverage: false })
  return m
}

export interface IdFigure {
  /** Entity index (r = index + 1) or the ball. */
  entity: number | 'ball'
  root: THREE.Object3D
}

/** Puts the scene into the `ids` look for `figures` (only those drawn; blended meshes such as hair edges stay out); returns `restore`. */
export function applyIds(scene: THREE.Scene, figures: readonly IdFigure[]): () => void {
  const undo: Array<() => void> = []
  const keep = new Map<THREE.Object3D, IdFigure>()
  for (const f of figures) f.root.traverse((o) => keep.set(o, f))
  const made: THREE.Material[] = []
  scene.traverse((o) => {
    const drawable = o instanceof THREE.Mesh || o instanceof THREE.Line || o instanceof THREE.Points || o instanceof THREE.Sprite
    if (!drawable || !o.visible) return
    const figure = keep.get(o)
    const material = (o as THREE.Mesh).material
    if (!figure || Array.isArray(material) || !(material instanceof THREE.Material) || material.transparent) {
      o.visible = false
      undo.push(() => { o.visible = true })
      return
    }
    const flat = flatMaterial(material, idColour(figure.entity, figure.entity === 'ball' ? 'other' : regionOf(o.name)))
    made.push(flat)
    ;(o as THREE.Mesh).material = flat
    undo.push(() => { (o as THREE.Mesh).material = material })
  })
  const { background, fog } = scene
  scene.background = new THREE.Color(0, 0, 0)
  scene.fog = null
  return () => {
    for (const fn of undo.reverse()) fn()
    scene.background = background
    scene.fog = fog
    for (const m of made) m.dispose()
  }
}
