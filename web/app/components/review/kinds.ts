/** The translated kinds of a spot, joined; a kind the catalogue does not know is shown as it is. */
export function useKindText(): (kinds: string[]) => string {
  const { t, te } = useI18n()
  return (kinds) => kinds.map((k) => (te(`review.kind.${k}`) ? t(`review.kind.${k}`) : k)).join(', ')
}
