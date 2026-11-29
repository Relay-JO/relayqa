/**
 * The places of a section's or branch's page with their checks as cells (docs/design-system.md § 9.2).
 *
 * On a section, a table of its branches (progress, checks, failed, noted, partial and the place's own last test), each
 * branch folded to its row; on a branch, its own cells first, then each sub-branch's group. A section's own checks come
 * first, under "Right under the section". A place that is disabled, or that the round holds none of, is dimmed and says so.
 * Several places may be open, as on the round's map: a row opens and folds its own place alone, and its
 * checks come in 4 rows at most, with the
 * map's line and controls past them.
 */
import { useCallback, useRef, type KeyboardEvent, type ReactNode } from 'react'
import { Link } from 'react-router-dom'

import { useLanguage } from '../../../i18n/language'
import { fmtDay } from '../../../lib/format'
import { pathOf } from '../../../lib/pages'
import { useProject } from '../../../lib/ProjectContext'
import { useReload } from '../../../lib/stale'
import type { CheckRow, NodeDetail, PlaceChecks, PlaceChecksQuery, PlaceRow } from '../../../lib/types'
import { PAGE_ROWS, usePlaceWindow, type WindowQuery } from '../../../lib/usePlaceWindow'
import { useWidth } from '../../../lib/useWidth'
import { Icon } from '../../../components/Icon'
import type { TreeScope } from '../../../components/Layout'
import { PrerequisiteBadge } from '../../../components/PrerequisiteBadge'
import { ProgressBar } from '../../../components/ProgressBar'
import { TilesFailed } from '../../../components/RoundMap'

/** The counts a place's row shows: the place and what it carries, with the checks the round holds. */
interface PlaceGroup {
  place: PlaceRow
  /** The place is disabled, or sits under one that is. */
  disabled: boolean
  /** The round holds none of the place's checks. */
  out: boolean
  /** How many of its checks the scope keeps. */
  kept: number
}

/** Return how many of a place's checks the scope keeps. */
const keptOf = (scope: TreeScope, place: PlaceRow) => (scope === 'mine' ? place.mine : scope === 'pool' ? place.pool : place.checks)

/** Lay the places out in the order the server sends them (depth first); a place under a disabled one is disabled with it. */
function layOut(node: NodeDetail, scope: TreeScope, hasRound: boolean): PlaceGroup[] {
  const outOf = (place: PlaceRow) => hasRound && place.checks > 0 && place.in_scope === 0
  const groups: PlaceGroup[] = [{ place: node.own, disabled: !node.is_active, out: outOf(node.own), kept: keptOf(scope, node.own) }]
  // a place's depth is its parent's plus one, and the places come depth first, so the last place seen one level up is its parent
  const off = new Map<number, boolean>([[node.crumbs.length - 1, !node.is_active]])
  for (const place of node.children) {
    const disabled = !place.is_active || !!off.get(place.depth - 1)
    off.set(place.depth, disabled)
    groups.push({ place, disabled, out: !disabled && outOf(place), kept: keptOf(scope, place) })
  }
  return groups
}

/** Return whether a place after the one at `i`, before the next place at its depth or above, keeps a check. */
function belowKeeps(places: PlaceGroup[], i: number): boolean {
  const depth = places[i].place.depth
  for (const next of places.slice(i + 1)) {
    if (next.place.depth <= depth) return false
    if (next.kept > 0) return true
  }
  return false
}

/** A count as a badge in its tone, or a dash for none. */
function CountBadge({ n, tone }: { n: number; tone: string }) {
  return n ? <span className={`badge ${tone}`}>{n}</span> : <span className="muted">—</span>
}

/** Return the props that make a place's row open and fold its place, by a click or by Enter and Space. */
function toggles(open: boolean, onToggle: () => void) {
  return {
    role: 'button', tabIndex: 0, 'aria-expanded': open, onClick: onToggle,
    onKeyDown: (e: KeyboardEvent) => {
      if (e.target !== e.currentTarget || (e.key !== 'Enter' && e.key !== ' ')) return
      e.preventDefault()
      onToggle()
    },
  } as const
}

/** A place's row: its name as a link, behind the corner arrow that marks it a branch, with its marks, its bar and its counts. */
function PlaceLine({ place, disabled, out, compact, open, onToggle }: {
  place: PlaceRow; disabled: boolean; out: boolean; compact: boolean; open: boolean; onToggle: () => void
}) {
  const { slug } = useProject()
  const { t, lang } = useLanguage()
  const c = place.counts
  const none = disabled || out
  return (
    <div className={`place-brow ${compact ? 'compact' : ''}`} {...toggles(open, onToggle)}>
      {/* the name opens the place's own page; the rest of the row opens and folds its checks */}
      <Link to={pathOf('node', { slug, id: place.id })} className="place-bname" onClick={(e) => e.stopPropagation()}>
        <Icon name="ti-corner-down-left" />{place.title} <PrerequisiteBadge mark={place.prerequisites} />
        {disabled && <span className="badge t-warning">{t('common.disabled')}</span>}
        {out && <span className="place-out">{t('round.map.out')}</span>}
      </Link>
      <span><ProgressBar counts={c} /></span>
      <span>{none ? '—' : `${c.tested} / ${c.total}`}</span>
      {!compact && (
        <>
          <span>{none ? '—' : <CountBadge n={c.failed} tone="t-danger" />}</span>
          <span>{none ? '—' : <CountBadge n={c.noted} tone="t-warning" />}</span>
          <span>{none ? '—' : <CountBadge n={c.partial} tone="t-info" />}</span>
          <span>{none || !c.last_tested_at ? '—' : fmtDay(c.last_tested_at, lang)}</span>
        </>
      )}
    </div>
  )
}

/** The cards' grid: `repeat(auto-fill, minmax(190px, 1fr))` with a 10px gap (place.css). */
const CARD_MIN = 190
const CARD_GAP = 10

/**
 * An open place's checks as cards, in pages of 4 rows of the columns its width holds, and past them the map's line that
 * says which are shown with its two controls. It reads its rows by the act (`usePlaceWindow`): the place opened, a page
 * moved, a chip or a scope picked; first the page's own window when this is the place open on arrival.
 *
 * @param seed - the window the page's read carried, when this place is the one open on arrival.
 * @param opening - the codes the first page shown should hold: the check the person came back from, the next to test.
 * @param cells - draws the rows as cells; the page owns what the cells need.
 */
export function PlaceCells({ node, place, chip, scope, seed, opening, cells }: {
  node: NodeDetail; place: PlaceRow; chip: string; scope: TreeScope; seed: PlaceChecks | null
  opening: (string | null | undefined)[]; cells: (rows: CheckRow[]) => ReactNode
}) {
  const { api } = useProject()
  const { t } = useLanguage()
  const view = useRef<HTMLDivElement>(null)
  const width = useWidth(view)
  const size = PAGE_ROWS * Math.max(1, Math.floor(((width ?? 0) + CARD_GAP) / (CARD_MIN + CARD_GAP)))
  const read = useCallback((query: WindowQuery) => api.placeChecks(node.id, { place: place.id, chip: chip as PlaceChecksQuery['chip'], scope, ...query }),
    [api, node.id, place.id, chip, scope])
  const { held, total, page, pages, go, failed, retry, reload } = usePlaceWindow<CheckRow>({
    seed, size, ready: width !== null, read, reset: [chip, scope], opening,
  })
  useReload('GET /api/p/{slug}/nodes/{node_id}', reload)
  const rows: CheckRow[] = []
  for (let i = page * size; i < Math.min(total ?? 0, page * size + size); i++) {
    const row = held.get(i)
    if (row) rows.push(row)
  }
  const rtl = document.documentElement.dir === 'rtl'
  return (
    <>
      <div className="place-cells" ref={view}>{cells(rows)}</div>
      {/* the map's line and controls, past the 4 rows */}
      {total !== null && pages > 1 && (
        <div className="tiles-foot">
          <span className="tiles-where">{t('round.map.range', { from: page * size + 1, to: Math.min(total, page * size + size), total })}</span>
          <button type="button" className="tiles-go back" disabled={page === 0} aria-label={t('round.map.pageBefore')} onClick={() => go(-1)}>
            <Icon name={rtl ? 'ti-chevrons-right' : 'ti-chevrons-left'} />
          </button>
          <button type="button" className="tiles-go fwd" disabled={page >= pages - 1} aria-label={t('round.map.pageAfter')} onClick={() => go(1)}>
            <Icon name={rtl ? 'ti-chevrons-left' : 'ti-chevrons-right'} />
          </button>
        </div>
      )}
      {failed && <TilesFailed onRetry={retry} />}
    </>
  )
}

/**
 * Draw the node page's places, each folded to its row but the open ones, which draw `body(place)` under their row.
 *
 * @param open - the ids of the places open; a branch's own checks, with no row, are always drawn.
 * @param onOpen - a row was pressed: the page opens that place, or folds it when it is open.
 * @param scope - Mine and Pool narrow the places: one with none of their checks, and no place under it with one, is not
 * drawn.
 */
export function BranchTable({ node, open, onOpen, body, scope }: {
  node: NodeDetail; open: ReadonlySet<number>; onOpen: (id: number) => void; body: (place: PlaceRow) => ReactNode; scope: TreeScope
}) {
  const { t } = useLanguage()
  const { boot } = useProject()
  const isSection = node.parent_id === null
  const [own, ...places] = layOut(node, scope, boot.round_in_view !== null)
  // a place stays while a place under it keeps a check, so the page still reads as the tree it is
  const kept = scope !== 'all' ? places.filter((group, i) => group.kept > 0 || belowKeeps(places, i)) : places
  const ownRow = isSection && places.length > 0
  return (
    <div className="place-branches">
      {isSection && places.length > 0 && (
        <div className="place-brow head">
          <span>{t('checkForm.node')}</span><span>{t('node.col.progress')}</span><span>{t('node.tab.checks')}</span>
          <span>{t('node.filter.fail')}</span><span>{t('common.note')}</span><span>{t('rounds.col.partial')}</span><span>{t('node.col.lastTested')}</span>
        </div>
      )}
      {own.kept > 0 && (
        <section className={`place-bsec own ${own.disabled ? 'dis' : ''} ${own.out ? 'out' : ''}`}>
          {ownRow && (
            <div className="place-brow own-row" {...toggles(open.has(node.own.id), () => onOpen(node.own.id))}>
              <span className="own-l">{t('round.map.own')}</span>
            </div>
          )}
          {(!ownRow || open.has(node.own.id)) && body(node.own)}
        </section>
      )}
      {kept.map(({ place, disabled, out, kept: n }) => (
        <section key={place.id} className={`place-bsec ${place.depth >= 2 ? 'sub' : ''} ${disabled ? 'dis' : ''} ${out ? 'out' : ''}`}>
          <PlaceLine place={place} disabled={disabled} out={out} compact={!isSection} open={open.has(place.id)} onToggle={() => onOpen(place.id)} />
          {open.has(place.id) && n > 0 && body(place)}
        </section>
      ))}
    </div>
  )
}
