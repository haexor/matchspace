import { THEME_KEY } from '~/lib/theme'

/** The interface theme: `dark` is true for the dark theme. The head script (lib/theme.ts) has already set the class on <html>
 *  from the stored choice; setDark changes it and stores the new choice in this browser. */
export function useTheme() {
  const dark = useState('theme-dark', () => document.documentElement.classList.contains('dark'))
  function setDark(value: boolean) {
    dark.value = value
    document.documentElement.classList.toggle('dark', value)
    try {
      localStorage.setItem(THEME_KEY, value ? 'dark' : 'light')
    } catch {
      // storage blocked: the choice holds for this page only
    }
  }
  return { dark: readonly(dark), setDark }
}
