/**
 * The round's map (docs/design-system.md § 9.2): the sections of the project, each a section that folds, its places as
 * rows on the tree's lines, a section's own checks first. A row is folded to one line, its bar of results and its count;
 * opened, it draws its checks as tiles, 4 rows at a time. Several rows may be open.
 *
 * The page's one read gives the sections and the first tiles of the row open on arrival. A row opened, a page moved or
 * the scope switched reads that row's tiles (`RowTiles`); a tile's hover card reads its facts. The show switch fades the
 * tiles it leaves out; Mine and Pool draw their own rows alone; a round over part of the tree draws only what it
 * holds, and stripes the checks it leaves out of a place it holds partly. A disabled section is drawn faded under All, as
 * a disabled branch is. The sections' folds are kept per project in the browser, as the scope is.
 */
import { useCallback, useMemo, useRef, useState, type CSSProperties } from 'react'
import { Link } from 'react-router-dom'

import { useLanguage } from '../i18n/language'
import { pathOf } from '../lib/pages'
import { useProject } from '../lib/ProjectContext'
import { useReload } from '../lib/stale'
import { readSaved, save } from '../lib/storage'
import { toneClass } from '../lib/tone'
import type { MapBranch, MapSection, MapTile, Round, TilePage } from '../lib/types'
import { PAGE_ROWS, usePlaceWindow, type WindowQuery } from '../lib/usePlaceWindow'
import { useWidth } from '../lib/useWidth'
import type { Origin } from '../lib/wayBack'
import { Hint } from './Hint'
import { Icon } from './Icon'
import { MapActsProvider, MapFormView, MapMore, useMapActs, type MapPlace } from './MapActs'
import type { TreeScope } from './Layout'
import { PrerequisiteBadge } from './PrerequisiteBadge'
import { ResultBar } from './ResultBar'
import { Tile } from './Tile'
import { TileCardHost } from './TileCardHost'

/** What the show row's second switch keeps: every tile, the unchecked ones, or the ones with a problem. */
export type Show = 'all' | 'unchecked' | 'problems'

/** The results that are a problem; a check with an open ticket is one too. */
const PROBLEM_RESULTS = ['fail', 'unclear', 'blocked']

/** Return whether the show switch keeps a tile. */
export function keeps(show: Show, tile: MapTile): boolean {
  if (show === 'unchecked') return tile.result === null
  if (show === 'problems') return tile.dot !== null || (tile.result !== null && PROBLEM_RESULTS.includes(tile.result))
  return true
}

/** A row of a section as the map lays it out: the row, whether it is disabled, and where the tree's lines run. */
interface Laid { row: MapBranch; disabled: boolean; parent: string | null; last: boolean; through: boolean }

/** Return whether the round leaves a place wholly out: it has checks and the round holds none. */
const leftOut = (hasRound: boolean, place: { total: number; in_round: number }) => hasRound && place.total > 0 && place.in_round === 0

/** Return whether a place is outside what the round chose: a disabled place inside it is drawn, one outside is not (08e). */
const outOfScope = (hasRound: boolean, place: { total: number; in_scope: number }) => hasRound && place.total > 0 && place.in_scope === 0

/** Return how many of a row's checks the scope keeps. */
const inScope = (scope: TreeScope, row: MapBranch) => (scope === 'all' ? row.total : scope === 'mine' ? row.mine : row.pool)

/**
 * Lay a section's rows out: a row under a disabled section or branch is disabled with it, and a row the round leaves
 * wholly out is not laid, so the tree's lines run over the rows that are drawn. A disabled row is drawn when the round
 * chose it (08e).
 * Under Mine or Pool a row with none of the scope's checks is not laid, unless a sub-branch under it holds one, so the
 * tree's line reaches it.
 */
function layOut(section: MapSection, hasRound: boolean, scope: TreeScope = 'all'): Laid[] {
  let branchOff = false
  let branchTitle: string | null = null
  const rows = section.rows
  const subHolds = (i: number) => {
    for (let j = i + 1; j < rows.length && rows[j].depth === 2; j++) if (inScope(scope, rows[j]) > 0) return true
    return false
  }
  const kept = rows.flatMap((row, i) => {
    if (row.depth === 1 && !row.own) {
      branchOff = !row.is_active
      branchTitle = row.title
    }
    const disabled = !section.is_active || !row.is_active || (row.depth === 2 && branchOff)
    const holds = scope === 'all' || inScope(scope, row) > 0 || (row.depth === 1 && !row.own && subHolds(i))
    return !outOfScope(hasRound, row) && holds ? [{ row, disabled, parent: row.depth === 2 ? branchTitle : null }] : []
  })
  return kept.map((line, i) => {
    const sub = line.row.depth === 2
    const after = kept.slice(i + 1)
    return {
      ...line,
      last: sub ? after[0]?.row.depth !== 2 : !after.some((next) => next.row.depth === 1),
      through: sub && after.some((next) => next.row.depth === 1),
    }
  })
}

/** The mark that says how much of a place the round holds, when it holds it partly: "in the round 1 of 2". */
function RoundPart({ inRound, total }: { inRound: number; total: number }) {
  const { t } = useLanguage()
  if (total === 0 || inRound === total) return null
  return <span className="map-part">{t('round.map.partOf', { n: inRound, total })}</span>
}

/** The mark of a section's own row: a folder with an arrow up and three dots, which reads as "the section itself", the root above its branches. */
function OwnMark() {
  const { t } = useLanguage()
  return (
    <Hint text={t('round.map.own')}>
      <span className="own-mark" role="img" aria-label={t('round.map.own')}><Icon name="ti-folder-up" /><Icon name="ti-dots" /></span>
    </Hint>
  )
}

/** Return the key under which the sections a project's person folded are kept. */
const foldKey = (slug: string) => `mapFolds.${slug}`

/** Hold the ids of the sections the person folded in the open project, kept in the browser per project. */
function useFolds(slug: string): { folded: number[]; toggle: (id: number) => void; set: (ids: number[]) => void } {
  const [folded, setFolded] = useState<number[]>(() => (readSaved(foldKey(slug)) ?? '').split('.').filter(Boolean).map(Number))
  const set = (ids: number[]) => {
    save(foldKey(slug), ids.join('.'))
    setFolded(ids)
  }
  return { folded, set, toggle: (id) => set(folded.includes(id) ? folded.filter((i) => i !== id) : [...folded, id]) }
}

/** What a map needs to know about the page around it. */
export interface RoundMapProps {
  sections: MapSection[]
  /** The round is in view: with none, the counts and the results are empty. */
  hasRound: boolean
  /** How many of the round's checks the viewer holds, and how many no one holds. */
  mine: number
  pool: number
  scope: TreeScope
  show: Show
  /** The viewer's next check, ringed. */
  next: string | null
  /** The check the way back returned from, ringed for a moment. */
  was: string | undefined
  /** The row open on arrival and its first tiles, from the page's one read. */
  open: TilePage | null
  /** The getter `useHere` returns for the page. */
  origin: () => Origin
  /** The round in view, whose acts the map's menus offer, and its starter's id. */
  round: Round | null
  startedById: number | null
}

/** Draw the map. */
export function RoundMap({ sections, hasRound, mine, pool, scope, show, next, was, open, origin, round, startedById }: RoundMapProps) {
  const { slug } = useProject()
  const { t, tn } = useLanguage()
  const { folded, toggle, set } = useFolds(slug)
  // the rows open, the round's on arrival; the seed is that row's first tiles until it folds: opened again it reads its
  // own, as a write may have changed them since
  const [opened, setOpened] = useState<number[]>(() => (open ? [open.node_id] : []))
  const [seed, setSeed] = useState(open)
  const flip = (id: number) => {
    if (seed?.node_id === id) setSeed(null)
    setOpened(opened.includes(id) ? opened.filter((i) => i !== id) : [...opened, id])
  }
  const laid = sections.map((section) => ({ section, rows: layOut(section, hasRound) }))
  // the sections the round holds, which the head counts whatever the scope
  const holding = laid.filter(({ section }) => !leftOut(hasRound, section))
  // the map draws only what the round holds: a section wholly out is not drawn,
  // unless it is disabled inside what the round chose, which is drawn faded as a disabled branch is; under
  // Mine or Pool it holds no tile
  const scoped = scope === 'all' ? laid : sections.map((section) => ({ section, rows: layOut(section, hasRound, scope) }))
  const drawn = scoped.filter(({ section, rows }) => !outOfScope(hasRound, section) && (scope === 'all' || rows.some(({ row }) => inScope(scope, row) > 0)))
  const live = laid.flatMap((d) => d.rows).filter((r) => !r.disabled).reduce((n, r) => n + r.row.total, 0)
  const held = laid.flatMap((d) => d.rows).filter((r) => !r.disabled).reduce((n, r) => n + r.row.in_round, 0)
  const allFolded = drawn.length > 0 && drawn.every(({ section }) => folded.includes(section.id))

  return (
    <MapActsProvider round={round} startedById={startedById} origin={origin}>
    <div className="round-map">
      <div className="map-head">
        <Icon name="ti-list-tree" /><b>{t('round.map.sections')}</b>
        <span className="muted">{hasRound && holding.length < laid.length
          ? tn('round.map.inSections', holding.length, { checks: tn('count.checks', held), total: laid.length })
          : <>{tn('count.checks', live)}{hasRound && held < live ? ` · ${t('round.map.inRound', { n: held })}` : ''}</>}</span>
        {hasRound && scope !== 'all' && <span className="map-shown">{t(scope === 'mine' ? 'round.map.shownMine' : 'round.map.shownPool', { n: scope === 'mine' ? mine : pool, total: held })}</span>}
        <span className="grow" />
        <button type="button" className="btn sm ghost" onClick={() => set(allFolded ? [] : drawn.map(({ section }) => section.id))}>
          <Icon name={allFolded ? 'ti-fold-down' : 'ti-fold'} />{t(allFolded ? 'round.map.openAll' : 'round.map.foldAll')}
        </button>
      </div>
      {hasRound && scope !== 'all' && drawn.length === 0 && <p className="muted map-none">{t(scope === 'mine' ? 'round.map.noneMine' : 'round.map.nonePool')}</p>}
      {drawn.map(({ section, rows }) => (
        <SectionBlock key={section.id} section={section} rows={rows} shut={folded.includes(section.id)} hasRound={hasRound}
          onToggle={() => toggle(section.id)} opened={opened} onRow={flip} seed={seed} tileProps={{ scope, show, next, was, origin, hasRound }} />
      ))}
    </div>
    </MapActsProvider>
  )
}

/** What a tile needs from the page around it. */
interface TileContext { scope: TreeScope; show: Show; next: string | null; was: string | undefined; origin: () => Origin; hasRound: boolean }

/** One section: its head with the fold, and while it is open its rows. */
function SectionBlock({ section, rows, shut, hasRound, onToggle, opened, onRow, seed, tileProps }: {
  section: MapSection; rows: Laid[]; shut: boolean; hasRound: boolean; onToggle: () => void
  opened: number[]; onRow: (id: number) => void; seed: TilePage | null; tileProps: TileContext
}) {
  const { slug } = useProject()
  const { t, tn } = useLanguage()
  const { bindPlace } = useMapActs()
  const place: MapPlace | null = section.is_active
    ? { id: section.id, title: section.title, section: true, pool: section.pool, mine: section.mine }
    : null
  const handlers = place ? bindPlace(place) : null
  return (
    <section className={`round-section ${shut ? 'shut' : ''} ${section.is_active ? '' : 'dis'}`}>
      <div className="round-section-h" onContextMenu={handlers?.onContextMenu}>
        <button type="button" className="map-chev" aria-expanded={!shut} aria-label={t(shut ? 'round.map.unfold' : 'round.map.fold', { name: section.title })} onClick={onToggle}>
          <Icon name={shut ? 'ti-chevron-right' : 'ti-chevron-down'} />
        </button>
        <Link to={pathOf('node', { slug, id: section.id })} className="name" onKeyDown={handlers?.onKeyDown}><b>{section.title}</b></Link>
        <PrerequisiteBadge mark={section.prerequisites} />
        {!section.is_active && <span className="badge t-warning">{t('round.map.disabled')}</span>}
        <span className="muted">
          {tn('count.branches', section.branch_count)} · {!hasRound ? tn('count.checks', section.total) : !section.is_active ? '—' : t('round.map.checked', { tested: section.counts.tested, total: section.counts.total })}
        </span>
        {hasRound && section.is_active && <RoundPart inRound={section.in_round} total={section.total} />}
        {section.open_bugs > 0 && <span className="bug"><Icon name="ti-bug" /> {section.open_bugs}</span>}
        {place && <MapMore place={place} />}
      </div>
      <MapFormView where={{ at: 'section', id: section.id }} />
      {!shut && rows.map((laidRow) => (
        <BranchRow key={`${laidRow.row.id}-${laidRow.row.own}`} section={section} {...laidRow} {...tileProps}
          open={opened.includes(laidRow.row.id)} onFlip={() => onRow(laidRow.row.id)}
          seed={seed?.node_id === laidRow.row.id ? seed : null} />
      ))}
    </section>
  )
}

/** The line a read of tiles that failed leaves in their place, with a button that reads them again. */
export function TilesFailed({ onRetry }: { onRetry: () => void }) {
  const { t } = useLanguage()
  return (
    <p className="tiles-failed" role="alert">
      <Icon name="ti-alert-triangle" />{t('round.map.tilesFailed')}
      <button type="button" className="btn sm ghost" onClick={onRetry}><Icon name="ti-refresh" />{t('round.map.retry')}</button>
    </p>
  )
}

/**
 * One row: the place's name with its marks, and beside it its line: its bar of results, its open bugs, its count and an
 * arrow that opens and folds it; opened, its tiles under the line (the arrow alone, no "Fold").
 */
function BranchRow({ section, row, disabled, parent, last, through, open, onFlip, seed, ...tileProps }: Laid & TileContext & {
  section: MapSection; open: boolean; onFlip: () => void; seed: TilePage | null
}) {
  const { slug } = useProject()
  const { t } = useLanguage()
  const { hasRound, scope } = tileProps
  const name = row.own ? t('round.map.own') : row.title
  const count = !hasRound ? null : disabled ? '—' : scope === 'mine' ? t('round.map.yours', { n: row.mine }) : `${row.counts.tested}/${row.counts.total}`
  const { bindPlace } = useMapActs()
  const place: MapPlace | null = !row.own && !disabled ? { id: row.id, title: row.title, section: false, pool: row.pool, mine: row.mine } : null
  const handlers = place ? bindPlace(place) : null
  return (
    <div className={`round-branch ${row.depth === 2 ? 'sub' : ''} ${row.own ? 'own' : ''} ${disabled ? 'dis' : ''} ${open ? 'open' : ''} ${place ? 'acts' : ''}`}
      onContextMenu={handlers ? (e) => { if (!(e.target as HTMLElement).closest('.place-act')) handlers.onContextMenu(e) } : undefined}>
      {through && <span className="elbow l1 pass" aria-hidden />}
      <span className={`elbow ${row.depth === 2 ? 'l2' : 'l1'} ${last ? 'end' : ''}`} aria-hidden />
      <Link to={pathOf('node', { slug, id: row.own ? section.id : row.id })} className="lbl">
        <span>
          {/* the mark of the prerequisites the section's head already shows is not drawn again, only a row that needs more */}
          {row.own ? <OwnMark /> : row.title} {(row.prerequisites?.total ?? 0) > (section.prerequisites?.total ?? 0) && <PrerequisiteBadge mark={row.prerequisites} />}
          {disabled && <span className="badge t-warning">{t('round.map.disabled')}</span>}
          {!disabled && hasRound && <RoundPart inRound={row.in_round} total={row.total} />}
        </span>
      </Link>
      <div>
        <button type="button" className="row-line" aria-expanded={open} aria-label={t(open ? 'round.map.fold' : 'round.map.unfold', { name })} onClick={onFlip} onKeyDown={handlers?.onKeyDown}>
          <ResultBar counts={row.counts} />
          {row.counts.open_tickets > 0 ? <span className="bug"><Icon name="ti-bug" /> {row.counts.open_tickets}</span> : <span />}
          <small>{count ?? row.total}</small>
          <Icon name={open ? 'ti-chevron-up' : 'ti-chevron-down'} />
        </button>
        {place && <MapMore place={place} />}
        <MapFormView where={{ at: 'line', id: row.id }} />
        {open && <RowTiles section={section} row={row} parent={parent} disabled={disabled} seed={seed} {...tileProps} />}
        <MapFormView where={{ at: 'tiles', id: row.id }} />
      </div>
    </div>
  )
}

/** A page of a row is 4 rows of as many tiles as its width holds: a 52px tile and its 6px gap, inside a 6px edge that
 * keeps a tile's dot and star in view. */
const TILE_STEP = 58
const TILE_GAP = 6
const EDGE = 6

/**
 * An open row's tiles, in pages of 4 rows of the columns its width holds, a light slide between them, and under them the
 * line that says which are shown with the two controls at its end; a place with fewer tiles takes the rows it fills.
 *
 * It holds the tiles it read by their index in the place (`usePlaceWindow`), first the round's window when this is the
 * row open on arrival. A move of the switch reads the page of the first tile shown in the new scope; a write that reloads
 * the round reloads the page shown.
 */
function RowTiles({ section, row, parent, disabled, seed, scope, show, next, was, origin, hasRound }: TileContext & {
  section: MapSection; row: MapBranch; parent: string | null; disabled: boolean; seed: TilePage | null
}) {
  const { api, slug } = useProject()
  const { t } = useLanguage()
  const { openCheckMenu } = useMapActs()
  const view = useRef<HTMLDivElement>(null)
  const width = useWidth(view)
  const cols = Math.max(1, Math.floor(((width ?? 0) - 2 * EDGE + TILE_GAP) / TILE_STEP))
  const size = PAGE_ROWS * cols
  const read = useCallback((query: WindowQuery) => api.tilePage(row.id, { scope, ...query })
    .then((answer) => ({ offset: answer.offset, total: answer.total, rows: answer.tiles })), [api, row.id, scope])
  const { held, total, page, pages, go, failed, retry, reload } = usePlaceWindow<MapTile>({
    seed: seed && { offset: seed.offset, total: seed.total, rows: seed.tiles }, size, ready: width !== null, read,
    reset: [scope], opening: [was, next],
  })
  useReload('GET /api/p/{slug}/round', reload)

  const where = [section.title, parent, row.own ? t('round.map.own') : row.title].filter(Boolean).join(' › ')
  const places = useMemo(() => new Map([...held.values()].map((tile) => [tile.code, { tile, where }])), [held, where])
  const rtl = document.documentElement.dir === 'rtl'
  const lines = Math.min(PAGE_ROWS, Math.max(1, Math.ceil((total ?? 0) / cols)))

  /** Draw a page's tiles: a tile not yet read is drawn empty until its read answers. */
  const tilesOf = (p: number) => {
    const out = []
    for (let i = p * size; i < Math.min(total ?? 0, p * size + size); i++) {
      const tile = held.get(i)
      out.push(tile
        ? <Tile key={tile.code} size="map" code={tile.code} checkTitle={tile.title} result={hasRound && tile.in_round ? tile.result : null}
            partial={hasRound && tile.in_round && tile.partial} dot={tile.dot} to={pathOf('check', { slug, code: tile.code })} origin={origin}
            next={tile.code === next} was={tile.code === was} out={disabled || !tile.in_round}
            star={scope === 'all' && tile.mine} off={!keeps(show, tile)} />
        : <span key={`at-${i}`} className="tile map none" aria-hidden />)
    }
    return out
  }

  return (
    <TileCardHost className="row-tiles" find={(code) => places.get(code)} origin={origin}
      onMenu={(tile, x, y) => openCheckMenu(tile, { node: row.own ? section.id : row.id, formAt: row.id, branch: row.own ? section.title : row.title }, x, y)}>
      <div className="tiles-view" ref={view}>
        <div className="tiles-track" style={{ '--cols': cols, '--rows': lines, '--page': page * (rtl ? 1 : -1) } as CSSProperties}>
          {/* a page not shown is inert: Tab into it would scroll the hidden view and slide the page shown aside */}
          {Array.from({ length: pages }, (_, p) => (
            <div key={p} className="round-tiles" inert={p !== page}>{Math.abs(p - page) <= 1 && tilesOf(p)}</div>
          ))}
        </div>
      </div>
      {/* the controls stand on the line that says which tiles are shown, at its end */}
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
    </TileCardHost>
  )
}

/** The legend under the map: the result tones, unchecked, out of the round, an open ticket, the viewer's next check, and
 * under All the star. */
export function MapLegend({ scope }: { scope: TreeScope }) {
  const { t } = useLanguage()
  const { label, nameOf } = useProject()
  const shown = ['pass', 'fail', 'unclear', 'blocked'] as const
  return (
    <div className="round-key">
      {shown.map((result) => (
        <span key={result}><span className={`tile key ${toneClass(label('results', result)?.tone)}`} />{nameOf(label('results', result))}</span>
      ))}
      <span><span className="tile key none" />{t('round.page.showUnchecked')}</span>
      <span><span className="tile key out" />{t('round.legend.out')}</span>
      <span><span className="dot" />{t('round.legend.ticket')}</span>
      <span><span className="tile key next" />{t('round.legend.next')}</span>
      {scope === 'all' && <span><span className="mine-star in-key" aria-hidden>★</span>{t('round.legend.mine')}</span>}
    </div>
  )
}
