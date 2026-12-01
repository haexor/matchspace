// Physical materials of the template figure (fx=1): knitted fabric with a fine stitch relief and sheen, skin with a soft reddish rim.
// The stitch relief is a normal map made here (own work, no asset); it lies on texture coordinates of its own (uv1), projected from the
// rest pose of each garment, so it needs nothing from the build and does not touch the coordinates of the kit sheet (uv).
import * as THREE from 'three'

// Tile of the knit: STITCHES × STITCHES loops over TILE metres (a stitch about 2.5 mm, as the mesh fabric of football shirts)
export const KNIT = { size: 128, stitches: 8, tile: 0.02, normalScale: 0.35 }
// sheen: a plain colour gets a sheen of its own colour lifted towards white; a kit sheet (colour per texel) a weak grey one, as a white
// sheen over its whole surface made a green shirt look milky
const FABRIC = { roughness: 0.82, sheen: 0.6, sheenRoughness: 0.55, sheenLift: 0.35, sheetSheen: 0.35, sheetSheenColor: 0.3 }
const SKIN = { roughness: 0.52, specularIntensity: 0.45, sheen: 0.35, sheenRoughness: 0.45, sheenColor: new THREE.Color(0.75, 0.32, 0.26) }

/**
 * Height of the knit at (u, v) in [0, 1) of one stitch (0..1): a jersey loop is a V of two slanted legs; between the rows a groove.
 */
export function stitchHeight(u: number, v: number): number {
  const width = 0.17
  let h = 0
  for (const side of [-1, 1]) {
    // leg from the top outer corner to the bottom middle, distance across it
    const along = v, centre = 0.5 + side * 0.3 * (1 - along)
    const d = Math.abs(u - centre) / width
    if (d < 1) h = Math.max(h, Math.cos(d * Math.PI / 2) ** 2)
  }
  const groove = Math.min(v, 1 - v) / 0.12
  return h * Math.min(1, groove)
}

/** Normal map (RGBA bytes, tangent space) of a knit tile from the stitch height, by central differences; wraps around. */
export function knitNormals(size = KNIT.size, stitches = KNIT.stitches, depth = 2.5): Uint8Array<ArrayBuffer> {
  const height = new Float32Array(size * size)
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const u = (x / size) * stitches, v = (y / size) * stitches
      height[y * size + x] = stitchHeight(u - Math.floor(u), v - Math.floor(v))
    }
  }
  const at = (x: number, y: number) => height[((y + size) % size) * size + ((x + size) % size)]!
  const data = new Uint8Array(size * size * 4)
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      // depth: slope of the relief per unit of height change across two pixels
      const n = new THREE.Vector3(-(at(x + 1, y) - at(x - 1, y)) * depth, -(at(x, y + 1) - at(x, y - 1)) * depth, 1).normalize()
      const o = (y * size + x) * 4
      data[o] = Math.round((n.x * 0.5 + 0.5) * 255)
      data[o + 1] = Math.round((n.y * 0.5 + 0.5) * 255)
      data[o + 2] = Math.round((n.z * 0.5 + 0.5) * 255)
      data[o + 3] = 255
    }
  }
  return data
}

let knitTexture: THREE.DataTexture | null = null
/** The shared knit normal map (read from texture coordinates uv1). */
export function knitMap(): THREE.DataTexture {
  if (!knitTexture) {
    knitTexture = new THREE.DataTexture(knitNormals(), KNIT.size, KNIT.size, THREE.RGBAFormat)
    knitTexture.wrapS = knitTexture.wrapT = THREE.RepeatWrapping
    knitTexture.magFilter = THREE.LinearFilter
    knitTexture.minFilter = THREE.LinearMipmapLinearFilter
    knitTexture.generateMipmaps = true
    knitTexture.anisotropy = 4
    knitTexture.channel = 1
    knitTexture.needsUpdate = true
  }
  return knitTexture
}

/**
 * Texture coordinates of the knit (n × 2, in tiles) from rest positions and normals (n × 3, metres): box projection along the dominant
 * axis of the normal, so the stitches keep their size on trunk, sleeves and legs.
 */
export function boxUv(positions: ArrayLike<number>, normals: ArrayLike<number>, tile = KNIT.tile): Float32Array {
  const n = positions.length / 3, uv = new Float32Array(n * 2)
  for (let i = 0; i < n; i++) {
    const [x, y, z] = [positions[3 * i]!, positions[3 * i + 1]!, positions[3 * i + 2]!]
    const [ax, ay, az] = [Math.abs(normals[3 * i]!), Math.abs(normals[3 * i + 1]!), Math.abs(normals[3 * i + 2]!)]
    const [u, v] = ax >= ay && ax >= az ? [z, y] : ay >= az ? [x, z] : [x, y]
    uv[2 * i] = u / tile
    uv[2 * i + 1] = v / tile
  }
  return uv
}

/** Adds the knit coordinates (uv1) to a garment geometry once. */
export function withKnitUv(geometry: THREE.BufferGeometry): THREE.BufferGeometry {
  const { position, normal, uv1 } = geometry.attributes
  if (!uv1) geometry.setAttribute('uv1', new THREE.BufferAttribute(boxUv(position.array, normal.array), 2))
  return geometry
}

/** Knitted fabric: the colour (or kit sheet map), the stitch relief and a sheen a little lighter than the fabric. */
export function fabricMaterial(
  { color = 0xffffff, map = null, vertexColors = false }: { color?: THREE.ColorRepresentation, map?: THREE.Texture | null, vertexColors?: boolean } = {},
): THREE.MeshPhysicalMaterial {
  const base = new THREE.Color(color)
  return new THREE.MeshPhysicalMaterial({
    color: base, map, vertexColors, roughness: FABRIC.roughness, metalness: 0,
    normalMap: knitMap(), normalScale: new THREE.Vector2(KNIT.normalScale, KNIT.normalScale),
    sheen: map ? FABRIC.sheetSheen : FABRIC.sheen, sheenRoughness: FABRIC.sheenRoughness,
    sheenColor: map ? new THREE.Color().setScalar(FABRIC.sheetSheenColor) : base.clone().lerp(new THREE.Color(1, 1, 1), FABRIC.sheenLift),
  })
}

/** Skin of the template (from its glTF material): its colour texture, its normal and roughness maps (tools/template_skin.py; without a
 *  roughness map a fixed roughness), a little gloss and a reddish sheen at grazing angles (light under the skin). */
export function skinMaterial(source: THREE.MeshStandardMaterial): THREE.MeshPhysicalMaterial {
  return new THREE.MeshPhysicalMaterial({
    map: source.map, color: source.color.clone(), normalMap: source.normalMap ?? null, normalScale: source.normalScale.clone(),
    roughnessMap: source.roughnessMap ?? null, roughness: source.roughnessMap ? 1 : SKIN.roughness, metalness: 0,
    specularIntensity: SKIN.specularIntensity, sheen: SKIN.sheen, sheenRoughness: SKIN.sheenRoughness, sheenColor: SKIN.sheenColor.clone(),
  })
}
