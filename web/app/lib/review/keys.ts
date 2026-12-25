// Which key presses of the review page belong to the control that has the focus.

/** Controls that use keys themselves: they keep every key. */
const OWN_KEYS = '[role=combobox], [role=listbox], [role=slider], select, textarea'
/** Controls Enter activates. */
const ENTER_KEYS = 'button, a[href]'

/** True when the page must leave the key to the focused control. The number field keeps every key but Enter. */
export function keepsKey(target: Pick<Element, 'closest'> | null, key: string): boolean {
  if (!target) return false
  if (target.closest(OWN_KEYS)) return true
  if (key === ' ' && target.closest('[role=switch]')) return true // it keeps the focus after a click: only Space (and Enter, as a button) is its own
  return key === 'Enter' ? target.closest(ENTER_KEYS) !== null : target.closest('input') !== null
}
