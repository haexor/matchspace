import { toast } from 'vue-sonner'
import { loadAvatars } from '~/lib/scene/avatar'
import { createLooks } from '~/lib/scene/looks'
import { loadTemplate } from '~/lib/scene/template'
import type { AvatarFactory } from '~/lib/scene/template'
import type { PresetListing, SceneTeams } from '~/lib/scene/presets'
import { SceneLoadError, loadTrack, sceneBase } from '~/lib/scene/track'
import type { Track } from '~/lib/scene/track'
import type { FaceLayer, Figure, Layer } from '~/lib/query'
import type { Stage } from '~/composables/useThreeStage'

export type { AvatarFactory }
export type Looks = ReturnType<typeof createLooks>

export interface SceneAssetOptions {
  /** URL parameter far=1: open a scene although its quality gate failed. */
  allowFar: boolean
  /** Clothing as shells from the kit sheet (false: the old body texture). */
  kit: boolean
  layer: Layer
  /** Body model: the built template (falls back to the previous model, with a warning, while it is missing) or the previous one. */
  figure: Figure
  /** fx=0 of the address: plain materials instead of the physical skin and fabric of the template figure. */
  fx?: boolean
  /** Face layer of the address (query.ts FaceLayer); default 'ai'. */
  face?: FaceLayer
  /** The garments carry the cloth (feature 025, QualityEffects.cloth); the page's scene moves it. */
  cloth?: boolean
}

export interface SceneAssets {
  track: Track
  /** Directory url of the scene (`<baseURL>data/<match>/`). */
  base: string
  looks: Looks
  /**
   * The body model factory, ready once the model and the looks are loaded; null where the scene has no poses or a
   * warning toast reported that they could not be loaded. The match viewer draws skeletons meanwhile and need not wait;
   * the pages that show only figures await it.
   */
  avatars: Promise<AvatarFactory | null>
}

/**
 * Loads what every scene page needs: the track, the looks and the body model. A scene that cannot be loaded and a texture
 * that could not be loaded show as a toast (catalogue `scene.error.*`, `scene.warning.*`); call it in `setup`, `load` later
 * (it is the body of the `build` callback of useThreeStage) with the stage's `onDispose`: the body model factory belongs to that stage
 * and is released with it.
 */
export function useSceneAssets(match: string, options: SceneAssetOptions) {
  const { t } = useI18n({ useScope: 'global' })
  const baseURL = useRuntimeConfig().app.baseURL
  const route = useRoute()
  const router = useRouter()
  const failure = shallowRef<SceneLoadError | null>(null)

  const warn = (key: string, params: Record<string, string | number> = {}) => toast.error(t(`scene.warning.${key}`, params), { id: `scene-warning-${key}` })

  const models = `${baseURL}models/player/`

  /** The template presets (tools/template_build.py writes them next to the models); null when they are not built. */
  async function templatePresets(): Promise<PresetListing | null> {
    const response = await fetch(`${models}presets.json`, { cache: 'no-cache' }).catch(() => null)
    return response?.ok ? response.json() : null // loadTemplate refuses a listing whose default preset is not built
  }

  async function loadFigure(teams: SceneTeams, figures: readonly (string | null | undefined)[] = []): Promise<AvatarFactory> {
    const settings = { kit: options.kit, layer: options.layer }
    if (options.figure === 'template') {
      const presets = await templatePresets()
      if (presets) {
        try {
          return await loadTemplate({ presets, base: models, physical: options.fx ?? true, teams, figures, cloth: options.cloth ?? false, ...settings })
        } catch (err) {
          console.warn('template figure not loaded, the previous figure is used instead', err)
        }
      }
      warn('templateMissing')
    }
    return loadAvatars(`${models}player.glb`, settings)
  }

  async function load(onDispose: Stage['onDispose']): Promise<SceneAssets> {
    try {
      const base = sceneBase(baseURL, match)
      const track = await loadTrack(base, (url, init) => fetch(url, init), {
        allowFar: options.allowFar,
        onWarning: ({ chunk }) => warn('poseChunk', { chunk }),
      })
      const looks = createLooks(track.meta, base, (code) => warn(code), { face: options.face ?? 'ai' })
      const avatars = track.poses
        ? Promise.all([loadFigure(track.meta.teams ?? {}, track.entities.map((e) => (e.kind === 'player' ? e.figure : null))), looks.loadLooks()])
          .then(([factory]): AvatarFactory | null => {
            onDispose(() => factory.dispose?.()) // runs at once when the stage has already been torn down
            return factory
          })
          .catch((cause) => {
            console.error('the body model or the looks could not be loaded', cause) // the toast names no reason
            warn('modelMissing')
            return null
          })
        : Promise.resolve(null)
      return { track, base, looks, avatars }
    } catch (cause) {
      if (cause instanceof SceneLoadError) {
        failure.value = cause
        toast.error(t(`scene.error.${cause.code}`, cause.params), { id: 'scene-load' })
      }
      throw cause
    }
  }

  /** The scene was refused by its quality gate: the page offers `openAnyway` (a button with `scene.openAnyway`, no message line). */
  const canOpenAnyway = computed(() => failure.value?.code === 'tooFar' || failure.value?.code === 'ballJumps')

  /** Reloads the page with far=1. */
  function openAnyway() {
    window.location.assign(router.resolve({ path: route.path, query: { ...route.query, far: '1' } }).href)
  }

  return { load, canOpenAnyway, openAnyway }
}
