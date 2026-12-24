// Keyboard shortcuts of the match viewer, decided without the DOM so that they can be tested.

export type KeyAction =
  | { type: 'toggle' }
  /** Jump by seconds of scene time. */
  | { type: 'seek', seconds: number }
  /** Pause and step by whole frames. */
  | { type: 'step', frames: number }

/** What the shortcut handler needs to know about the element that has the focus. */
export interface KeyTarget {
  tagName: string
  isContentEditable: boolean
  /** Role of the closest ancestor (or the element itself) that is a combobox, listbox, slider or switch; null otherwise. */
  role: string | null
}

export interface KeyEventLike {
  code: string
  key: string
  ctrlKey?: boolean
  metaKey?: boolean
  altKey?: boolean
}

const TEXT_TAGS = new Set(['INPUT', 'TEXTAREA', 'SELECT'])

/**
 * The action of a key press, or null when the page must leave the key alone: with the focus in a text field, a select
 * (combobox, listbox) the key belongs to that control. A slider keeps the arrow keys (they step it by one frame) but the
 * other shortcuts still work, so that Space plays after the timeline was clicked. A switch keeps Space, which turns it.
 */
export function keyAction(event: KeyEventLike, target: KeyTarget | null): KeyAction | null {
  if (event.ctrlKey || event.metaKey || event.altKey) return null
  if (target) {
    if (TEXT_TAGS.has(target.tagName.toUpperCase()) || target.isContentEditable) return null
    if (target.role === 'combobox' || target.role === 'listbox') return null
  }
  const onSlider = target?.role === 'slider'
  if (event.code === 'Space') return target?.role === 'switch' ? null : { type: 'toggle' }
  if (event.code === 'ArrowLeft') return onSlider ? null : { type: 'seek', seconds: -5 }
  if (event.code === 'ArrowRight') return onSlider ? null : { type: 'seek', seconds: 5 }
  if (event.key === ',') return { type: 'step', frames: -1 }
  if (event.key === '.') return { type: 'step', frames: 1 }
  return null
}
