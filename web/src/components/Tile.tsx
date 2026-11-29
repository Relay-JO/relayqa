/**
 * A check as a tile of the map (docs/design-system.md § 9.2): the last three digits of its code, coloured by its
 * counted result, an empty frame when it has none.
 *
 * Two sizes: `strip` on the open page's strip, `map` on the round's map. A ring marks
 * the next check (`next`), the one in view (`here`) and the one the way back returned from (`was`); a mark corner says
 * it is partial. It is a link into the check when `to` is given. On the map it also carries the marks of the round's page:
 * a dot while the check has an open ticket (purple while one awaits a retest, info while one needs info), the viewer's
 * star, fading when the scope or the show switch leaves it out, and stripes across when the round does not hold it.
 */
import { useLanguage } from '../i18n/language'
import { lookupName, lookupOf } from '../lib/lookups'
import { toneClass } from '../lib/tone'
import type { MapTile } from '../lib/types'
import { useLookups } from '../lib/useLookups'
import type { Origin } from '../lib/wayBack'
import { OpenLink } from './OpenLink'

/** What a tile takes: its check and result, its size and its rings, and where it leads when it is a link. */
export interface TileProps extends Pick<MapTile, 'code' | 'result' | 'partial'> {
  size: 'strip' | 'map'
  next?: boolean
  here?: boolean
  was?: boolean
  /** The address of the check; with it the tile is a link. */
  to?: string
  /** The getter `useHere` returns for the page the tile stands on, which the link carries as the way back. */
  origin?: () => Origin
  /** Runs before the link navigates (a round to enter first); it navigates only on `true`. */
  before?: () => Promise<boolean>
  /** The tile stands on an open check's strip: the link moves between checks and keeps the way back. */
  sameKind?: boolean
  /** The check's title, which the tile's accessible name carries after its code (the map). */
  checkTitle?: string
  /** The tone of the mark an open ticket gives the tile. */
  dot?: 'retest' | 'info' | 'open' | null
  /** The check is the viewer's: a star in the corner. */
  star?: boolean
  /** The scope or the show switch leaves the tile out: it fades. */
  off?: boolean
  /** The round does not hold the check (out of its scope, or under a disabled place): striped. */
  out?: boolean
}

/** Draw a tile. */
export function Tile({ code, result, partial, size, next, here, was, to, origin, before, sameKind, checkTitle, dot, star, off, out }: TileProps) {
  const { lang, t } = useLanguage()
  const { data: lookups } = useLookups()
  const value = result ? lookupOf(lookups, 'results', result) : null
  const classes = ['tile', size, result ? toneClass(value?.tone) : 'none', next && 'next', here && 'here', was && 'was', partial && 'part',
    off && 'off', out && 'out'].filter(Boolean).join(' ')
  const label = [code, checkTitle, lookupName(value, lang) ?? (checkTitle ? t('round.page.showUnchecked') : undefined)].filter(Boolean).join(' · ')
  const marks = <>{code.slice(-3)}{dot && <span className={`tk ${dot}`} aria-hidden />}{star && <span className="mine-star" aria-hidden>★</span>}</>
  if (to && origin) return <OpenLink to={to} here={origin} before={before} sameKind={sameKind} className={classes} aria-label={label} data-code={code}>{marks}</OpenLink>
  return <span className={classes} aria-label={label} data-code={code}>{marks}</span>
}
