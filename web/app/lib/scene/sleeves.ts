// Sleeve length of a team's shirt (`looks.kit.teams.<team>.sleeves`, written by tools/kit_sheet.py from the team's facts) and which shirt of
// the template figure (tools/template_garments.py: Garment_shirt with short sleeves, Garment_shirtLong down to the wrist) a player wears.

export type Sleeves = 'short' | 'long'

/** Sleeve length of a kit sheet's shirt; short when the scene does not say (sheets imported before the flag existed are short-sleeved). */
export function sleevesOf(kit: { sleeves?: unknown } | null | undefined): Sleeves {
  return kit?.sleeves === 'long' ? 'long' : 'short'
}

/**
 * Garment meshes of a template figure to leave out for a sleeve length: the shirt of the other length, and with long sleeves the base layer
 * (it lies entirely under them). A model built before the long shirt existed keeps its short shirt and base layer.
 */
export function hiddenGarments(sleeves: Sleeves, meshes: Iterable<string>): Set<string> {
  const hasLong = new Set(meshes).has('Garment_shirtLong')
  if (sleeves === 'long' && hasLong) return new Set(['Garment_shirt', 'Garment_baseLayer'])
  return new Set(hasLong ? ['Garment_shirtLong'] : [])
}
