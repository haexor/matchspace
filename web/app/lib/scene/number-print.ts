// The printed back number of a team's kit (019 US2, T043): its vertical place, its height and its colour on the kit sheet's back box,
// as tools/team_text.py --number measured them from the video (`looks.kit.teams.<team>.number`). Without a valid measurement the
// constants the viewer always used stand in, and the colour follows the fabric's lightness (light print on a dark shirt).

export interface NumberPrint {
  /** Vertical centre as a share of the back box's height. */
  centre: number
  /** Digit height as a share of the back box's height. */
  height: number
  /** Print colour (#rrggbb) measured in the video; null: chosen by the fabric. */
  colour: string | null
  source: 'video' | 'default'
}

export const DEFAULT_PRINT: NumberPrint = { centre: 0.46, height: 0.34, colour: null, source: 'default' }

const HEX = /^#[0-9a-f]{6}$/i

/** The number print of a team from its measured block; anything missing or out of range gives the defaults. */
export function numberPrint(measured: unknown): NumberPrint {
  if (!measured || typeof measured !== 'object') return DEFAULT_PRINT
  const m = measured as Record<string, unknown>
  const centre = m.centre, height = m.height, colour = m.colour
  if (typeof centre !== 'number' || typeof height !== 'number' || !(centre > 0.1 && centre < 0.9) || !(height > 0.05 && height < 0.7)) return DEFAULT_PRINT
  return { centre, height, colour: typeof colour === 'string' && HEX.test(colour) ? colour.toLowerCase() : null, source: 'video' }
}

/** Fill colour of the digits: the measured one, otherwise light on a dark fabric and dark on a light one (luminance 0..255). */
export function printColour(print: NumberPrint, fabricLuminance: number): string {
  return print.colour ?? (fabricLuminance > 150 ? '#1a1a1a' : '#f4f4f4')
}
