// Light or dark interface (DESIGN.md section 1). The choice is a switch in the page's bar and is kept in this browser; without a
// stored choice the interface is dark. The class `dark` on <html> switches haex-ui's tokens.

/** localStorage key of the choice: 'dark' or 'light'. */
export const THEME_KEY = 'matchspace-theme'

/** Dark unless the stored choice is light (no choice, or one that cannot be read, is dark). */
export function storedDark(stored: string | null): boolean {
  return stored !== 'light'
}

/** Runs in the page head before the app (nuxt.config.ts), so the first paint already has the chosen theme instead of flashing. */
export const THEME_HEAD_SCRIPT = `try{document.documentElement.classList.toggle('dark',localStorage.getItem('${THEME_KEY}')!=='light')}`
  + `catch(e){document.documentElement.classList.add('dark')}`
