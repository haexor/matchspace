// The cloth switch of the viewer (025 T027): the address (`cloth=0|1`) over the viewer's stored choice over on; never on where the
// quality level does not offer the cloth (QualityEffects.cloth).

export const CLOTH_KEY = 'matchspace.cloth'

/** Whether the cloth is on. */
export function resolveCloth({ offered, address, stored }: { offered: boolean, address: boolean | null, stored: boolean | null }): boolean {
  return offered && (address ?? stored ?? true)
}

/** The stored choice, null when there is none (or no storage). */
export function loadStoredCloth(storage: Pick<Storage, 'getItem'> | null): boolean | null {
  const value = storage?.getItem(CLOTH_KEY)
  return value === '1' ? true : value === '0' ? false : null
}

/** Keeps the choice for this viewer; throws when it cannot be stored. */
export function saveStoredCloth(storage: Pick<Storage, 'setItem'> | null, on: boolean): void {
  if (!storage) throw new Error('no local storage')
  storage.setItem(CLOTH_KEY, on ? '1' : '0')
}
