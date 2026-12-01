// The look status line of the single-player page: what the figure is made of, as a tree of catalogue keys.

/** Where the face and skin of the figure come from. */
export type LookSource = 'none' | 'video' | 'videoAndPhoto'

export interface StatusPart {
  key: string
  params?: Record<string, string | StatusPart>
}

export interface StatusInput {
  id: string
  source: LookSource
  /** Clothing as shells from the kit sheet (false: from the body texture). */
  kit: boolean
  tpose: boolean
  /** The pose of the frame is not (yet) available. */
  poseMissing: boolean
  /** The standard face shown instead of an individual one (looks.js standardFaceOf), null otherwise. */
  standardFace?: string | null
}

export function playerStatus({ id, source, kit, tpose, poseMissing, standardFace }: StatusInput): StatusPart {
  const body: StatusPart = source === 'none'
    ? { key: kit ? 'player.status.noLookKit' : 'player.status.noLookBody', params: { id } }
    : {
        key: 'player.status.withLook',
        params: {
          id,
          source: { key: source === 'videoAndPhoto' ? 'player.status.source.videoAndPhoto' : 'player.status.source.video' },
          clothing: { key: kit ? 'player.status.clothing.kit' : 'player.status.clothing.bodyTexture' },
        },
      }
  const look: StatusPart = standardFace ? { key: 'player.status.standardFace', params: { status: body, face: standardFace } } : body
  if (tpose) return { key: 'player.status.tpose', params: { status: look } }
  return poseMissing ? { key: 'player.status.poseLoading' } : look
}

/** The text of a status tree in the current language. */
export function renderStatus(part: StatusPart, t: (key: string, params?: Record<string, string>) => string): string {
  const params = Object.fromEntries(
    Object.entries(part.params ?? {}).map(([name, value]) => [name, typeof value === 'string' ? value : renderStatus(value, t)]),
  )
  return t(part.key, params)
}
