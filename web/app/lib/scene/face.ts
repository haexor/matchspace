// The player's face image of the template figure (tools/face_atlas.py, `looks.face.<player>`): its address, the decoded image shared by
// every stage of the session, and the textures of one stage. A texture belongs to the stage whose renderer uploaded it: that renderer
// hangs a `dispose` listener on it which its own teardown does not remove, so each stage makes its own textures from the shared image and
// disposes them when it closes.
import * as THREE from 'three'

/** Loads and decodes the image at `url`. */
export type FaceImageLoad = (url: string) => Promise<TexImageSource>

/**
 * `load` with a cache: each url is fetched and decoded once and shared by every caller; a failed load is forgotten, so the next caller
 * (a later figure or stage) tries again.
 */
export function faceImageCache(load: FaceImageLoad): FaceImageLoad {
  const images = new Map<string, Promise<TexImageSource>>()
  return (url) => {
    let image = images.get(url)
    if (!image) {
      const loading = load(url)
      image = loading
      images.set(url, loading)
      loading.catch(() => { if (images.get(url) === loading) images.delete(url) })
    }
    return image
  }
}

const imageLoader = new THREE.ImageLoader()
// ponytail: the decoded face images stay for the whole session (one small image per player of the scenes opened); a page that cycles
// through many scenes would need an eviction here
/** The face images of the session (versioned urls, `faceUrl`: a changed image is a new entry). */
export const faceImage = faceImageCache((url) => imageLoader.loadAsync(url))

/** The face textures of one stage, made from the shared images. */
export interface FaceTextures {
  /**
   * The texture of the face image at `url`, one per stage and url, shared by the stage's figures. Resolves null when the stage closed
   * before the image arrived (nothing is attached to it then); rejects when the image cannot be loaded.
   */
  get: (url: string) => Promise<THREE.Texture | null>
  /** Resolves once every texture asked for so far has arrived or failed (and was attached by the callers that asked first). */
  settled: () => Promise<void>
  /** Closes the stage: disposes every texture made for it (which removes its renderer's listeners from them). */
  dispose: () => void
}

/** Face textures for one stage; `image` gives the decoded image of a url (default: the session's cache). */
export function stageFaceTextures(image: FaceImageLoad = faceImage): FaceTextures {
  const textures = new Map<string, THREE.Texture>()
  const pending = new Set<Promise<unknown>>()
  let closed = false
  async function load(url: string): Promise<THREE.Texture | null> {
    const source = await image(url)
    if (closed) return null
    let texture = textures.get(url)
    if (!texture) {
      texture = new THREE.Texture(source)
      texture.flipY = false // texture coordinates of glTF count from the top, as the rectangle does
      texture.colorSpace = THREE.SRGBColorSpace
      texture.needsUpdate = true
      textures.set(url, texture)
    }
    return texture
  }
  return {
    get(url) {
      const promise = load(url)
      pending.add(promise)
      const forget = () => { pending.delete(promise) }
      promise.then(forget, forget)
      return promise
    },
    async settled() {
      while (pending.size) await Promise.allSettled([...pending])
    },
    dispose() {
      closed = true
      for (const texture of textures.values()) texture.dispose()
      textures.clear()
    },
  }
}

/**
 * Address of a face image: `file` (relative to the scene folder `base`) with its content `version` (written by tools/face_atlas.py) as
 * `?v=`, so that a rewritten image is not taken from a cache while an unchanged one keeps its entry. Without a version (scenes written
 * before it existed) the bare file.
 */
export function faceUrl(base: string, file: string, version?: unknown): string {
  return typeof version === 'string' && version !== '' ? `${base}${file}?v=${encodeURIComponent(version)}` : `${base}${file}`
}

/** The standard face of the template body (tools/template_faces.py, morph targets `face_<name>`; 019 owner decision 3): the named one at
 *  full weight, every other standard face at zero. False when the body has no such morph target (a figure built before them). */
export function setStandardFace(mesh: { morphTargetDictionary?: Record<string, number>, morphTargetInfluences?: number[] }, name: string): boolean {
  const dict = mesh.morphTargetDictionary, weights = mesh.morphTargetInfluences
  const index = dict?.[`face_${name}`]
  if (!dict || !weights || index === undefined) return false
  for (const [key, i] of Object.entries(dict)) if (key.startsWith('face_')) weights[i] = 0
  weights[index] = 1
  return true
}

/** Largest change of a channel of the face's skin (factor either way): a measured tone far beyond it is a measurement that went wrong. */
export const FACE_SHIFT_LIMIT = 8

/**
 * Factor per linear channel that brings the skin of an image-AI face (`skin`, the face's own skin colour) to the skin tone measured in
 * the video (`target`; tools/looks_calibrate.py `looks.skinVideo`): the image AI makes every player equally light, the video does not
 * (owner decision 2026-12-02). (1, 1, 1) without a target or a skin colour.
 */
export function faceShift(target: THREE.Color | null | undefined, skin: THREE.Color | null | undefined): THREE.Vector3 {
  if (!target || !skin) return new THREE.Vector3(1, 1, 1)
  const f = (t: number, s: number) => Math.min(FACE_SHIFT_LIMIT, Math.max(1 / FACE_SHIFT_LIMIT, t / Math.max(s, 1e-4)))
  return new THREE.Vector3(f(target.r, skin.r), f(target.g, skin.g), f(target.b, skin.b))
}

/**
 * GLSL: `faceSkinShift(colour)` scales a face pixel by `faceShift` as far as it is of the face's skin colour: by the distance of its
 * chromaticity (rgb / sum) to the skin's, full below FACE_SKIN_NEAR, none above FACE_SKIN_FAR, so the whites of the eyes and the teeth keep their colour and
 * the lips follow only in part. Uniforms `faceSkin` (linear) and `faceShift`.
 */
// Distance of chromaticity to the face's skin below which a pixel is skin (031 S03: the pale patches of cheeks and forehead lie at 0.1 to 0.2 and were
// shifted only in part, which left light blotches on dark skin; before: 0.06 and 0.2)
export const FACE_SKIN_NEAR = 0.10, FACE_SKIN_FAR = 0.28
export const FACE_SHIFT_GLSL = `
uniform vec3 faceSkin;
uniform vec3 faceShift;
vec3 faceSkinShift(vec3 colour) {
  vec3 c = colour / max(colour.r + colour.g + colour.b, 1e-4);
  vec3 s = faceSkin / max(faceSkin.r + faceSkin.g + faceSkin.b, 1e-4);
  float skinLike = 1.0 - smoothstep(${FACE_SKIN_NEAR.toFixed(2)}, ${FACE_SKIN_FAR.toFixed(2)}, length(c - s));
  return colour * mix(vec3(1.0), faceShift, skinLike);
}`
