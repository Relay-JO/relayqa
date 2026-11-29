/**
 * The strip over an open check (docs/design-system.md § 9.3): after the way back, the project's switch All · Mine · Pool,
 * a short rule, the moves, one line of the open check's branch, and a search at the strip's end.
 *
 * The moves: the map of the round's places, then « before the check pair ‹ 3 of 6 › and » after it, the branch's
 * moves; each says on hover where it leads, from the page's answer alone. The map's menu lists the sections and their
 * branches, a choice opening that place's first check. The line (`StripLine`) holds the branch's checks the switch keeps, read a window at a time.
 * The search, small until used, asks the server as the person types, and lists the checks it finds under the
 * field; a choice opens that check and keeps the way back.
 */
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

import { useLanguage } from '../i18n/language'
import { pathOf } from '../lib/pages'
import { useProject } from '../lib/ProjectContext'
import { matches } from '../lib/home'
import { heldBy, stripPlaces, type StripMove, type StripPlace } from '../lib/strip'
import type { MapSection, SearchHit } from '../lib/types'
import { openFrom, type OpenState, type Origin } from '../lib/wayBack'
import { Icon } from './Icon'
import { PopupMenu, type MenuAct } from './PopupMenu'
import { Hint } from './Hint'
import type { TreeScope } from './Layout'
import { OpenLink } from './OpenLink'
import { ResultBar } from './ResultBar'
import { ScopeButtons } from './ScopeButtons'
import { SearchField } from './SearchField'
import { groupLabel, StripLine, type StripLineState } from './StripLine'

/** The quiet, in milliseconds, after the last key before the strip's search is sent. */
const SEARCH_DELAY_MS = 250

/** How many places the map lists before it takes a search field over them. */
const FIND_PLACES_PAST = 12

/**
 * What the strip over the open check shows and where the moves lead (design-system.md § 9.3): the round's places, the line, the scope,
 * the search typed, the moves, and the open check's place in its branch. With no round in view `sections` is empty, the
 * moves are the server's, along the check's branch, and there are no branch moves.
 */
export interface StripView {
  sections: MapSection[]
  line: StripLineState
  scope: TreeScope
  setScope: (scope: TreeScope) => void
  typed: string
  setTyped: (typed: string) => void
  moves: { prev: StripMove; next: StripMove; prevBranch: StripMove | null; nextBranch: StripMove | null }
  /** "n of N" in the scope; null when the scope leaves the open check out. */
  position: { n: number; total: number } | null
  /** The open check's branch, and a read of a place's first check in the scope, for the map's choice. */
  node: number
  toPlace: (node: number) => () => Promise<string | null>
}

/** Return the act that follows a move read on the click: to the item it found, keeping the way back, as a link does. */
function useFollow(page: 'check' | 'ticket', origin: () => Origin) {
  const { slug } = useProject()
  const navigate = useNavigate()
  const current = useLocation().state as Partial<OpenState> | null
  return async (read: () => Promise<string | null>) => {
    const code = await read()
    if (code) navigate(pathOf(page, { slug, code }), { state: openFrom(origin(), current, true) })
  }
}

/** Draw "3 of 6", the number standing out. */
export function Position({ n, total }: { n: number; total: number }) {
  const { t } = useLanguage()
  // the words around the number, in the language's order
  const [before, after] = t('strip.position', { n: '{n}', total }).split('{n}')
  return <span>{before}<b>{n}</b>{after}</span>
}

/**
 * Draw one move of a strip, saying on hover where it leads. A move to a code is a link; one read on the click a button
 * that follows what it finds; none a button turned off.
 *
 * @param page - the page the move opens: a check or a ticket.
 * @param icon - its arrow, drawn for Arabic and turned in English.
 * @param origin - the getter `useHere` returns for the open item.
 */
function MoveButton({ move: { to, hint }, page, label, icon, origin }: {
  move: StripMove; page: 'check' | 'ticket'; label: string; icon: string; origin: () => Origin
}) {
  const { slug } = useProject()
  const follow = useFollow(page, origin)
  return (
    <Hint text={hint}>
      {typeof to === 'string'
        ? <OpenLink to={pathOf(page, { slug, code: to })} here={origin} sameKind aria-label={label}><Icon name={icon} /></OpenLink>
        : <button type="button" disabled={!to} aria-label={label} onClick={() => to && void follow(to)}><Icon name={icon} /></button>}
    </Hint>
  )
}

/**
 * Draw one pair of a strip's moves in one frame: the move before, the middle, the move after.
 *
 * @param labels - the moves' names, before and after.
 * @param icons - their arrows, drawn for Arabic and turned in English.
 */
export function StripPair({ prev, next, page, labels, icons, origin, children }: {
  prev: StripMove; next: StripMove; page: 'check' | 'ticket'; labels: [string, string]; icons: [string, string]
  origin: () => Origin; children?: ReactNode
}) {
  return (
    <span className="strip-pair">
      <MoveButton move={prev} page={page} label={labels[0]} icon={icons[0]} origin={origin} />
      {children}
      <MoveButton move={next} page={page} label={labels[1]} icon={icons[1]} origin={origin} />
    </span>
  )
}

/**
 * Draw the map of the round's places: a button whose menu lists each section the scope
 * keeps with how many checks it keeps there, then its branches, each with its bar of results and "tested/total" ("n
 * yours" under Mine); the open place lit; past 70% of the window the list scrolls, opened on the open place. Past 12
 * places a field over the list keeps the places whose whole path holds each typed word, in any order. A choice opens that
 * place's first check; a section's own checks are the section's own choice. The list is the page's answer: it reads
 * nothing.
 */
function PlacesMap({ view, origin }: { view: StripView; origin: () => Origin }) {
  const { t } = useLanguage()
  const follow = useFollow('check', origin)
  const button = useRef<HTMLButtonElement>(null)
  const [at, setAt] = useState<{ x: number; y: number } | null>(null)
  const [typed, setTyped] = useState('')
  const kept = stripPlaces(view.sections, view.scope)
  const findable = kept.length > FIND_PLACES_PAST
  // each typed word, in any order, somewhere in the place's whole path: "Purchasing bulk" is that section's bulk branches
  const words = typed.split(/\s+/).filter(Boolean)
  const holdsWords = (place: StripPlace) => words.every((word) => matches(`${place.section.title} › ${groupLabel(place)}`, word))
  // the menu opens on the open place, wherever it stands in a long round
  useEffect(() => {
    const menu = document.querySelector<HTMLElement>('.places-menu')
    const here = menu?.querySelector<HTMLElement>('.here')
    if (at && menu && here) menu.scrollTop = here.offsetTop - menu.clientHeight / 2
  }, [at])
  const groups = view.sections.map((section): MenuAct[] => {
    const places = kept.filter((place) => place.section.id === section.id && holdsWords(place))
    if (places.length === 0) return []
    const go = (node: number) => () => void follow(view.toPlace(node))
    const own = places.find(({ row }) => row.own)
    const count = places.reduce((n, { row }) => n + heldBy(row, view.scope), 0)
    return [
      { icon: 'ti-folder', label: section.title, count, onSelect: go(places[0].row.id), className: `sec ${own?.row.id === view.node ? 'here' : ''}` },
      ...places.filter(({ row }) => !row.own).map((place) => ({
        icon: 'ti-point', label: groupLabel(place), onSelect: go(place.row.id), className: place.row.id === view.node ? 'here' : undefined,
        aside: <><ResultBar counts={place.row.counts} /><b className="ctx-count">
          {view.scope === 'mine' ? t('round.map.yours', { n: place.row.mine }) : `${place.row.counts.tested}/${place.row.counts.total}`}</b></>,
      })),
    ]
  }).filter((group) => group.length > 0)
  const acts = groups.flatMap((group, i): MenuAct[] => (i > 0 ? ['rule', ...group] : group))
  /** Open the menu under the button, its start edge on the button's. */
  const open = () => {
    setTyped('')
    const box = button.current!.getBoundingClientRect()
    setAt({ x: getComputedStyle(button.current!).direction === 'rtl' ? box.right : box.left, y: box.bottom + 4 })
  }
  return (
    <span className="strip-pair">
      <Hint text={t('strip.placesHint')}>
        <button ref={button} type="button" aria-label={t('strip.places')} aria-haspopup="menu" aria-expanded={at !== null} onClick={open}>
          <Icon name="ti-sitemap" />
        </button>
      </Hint>
      {at && <PopupMenu {...at} heading={t('strip.places')} plain acts={acts} opener={button.current} onClose={() => setAt(null)}
        className="places-menu" head={findable && <div className="places-find">
          <SearchField label={t('strip.findPlace')} typed={typed} onType={setTyped} />
          {acts.length === 0 && <small>{t('strip.noPlace')}</small>}
        </div>} />}
    </span>
  )
}

/**
 * Draw the open check's moves: while a round is in view the map, then the check pair with the branch's « before it and
 * » after it; the check pair alone with none.
 */
function StripMoves({ view, origin }: { view: StripView; origin: () => Origin }) {
  const { t } = useLanguage()
  const { prevBranch, nextBranch } = view.moves
  return (
    <span className="strip-moves">
      {view.sections.length > 0 && <PlacesMap view={view} origin={origin} />}
      {prevBranch && <span className="strip-pair">
        <MoveButton move={prevBranch} page="check" label={t('strip.prevBranch')} icon="ti-chevrons-right" origin={origin} />
      </span>}
      <StripPair prev={view.moves.prev} next={view.moves.next} page="check" origin={origin}
        labels={[t('open.previous'), t('open.next')]} icons={['ti-chevron-right', 'ti-chevron-left']}>
        {view.position ? <Position {...view.position} /> : <span>{t('strip.outside', { scope: t(`scope.${view.line.scope}` as const) })}</span>}
      </StripPair>
      {nextBranch && <span className="strip-pair">
        <MoveButton move={nextBranch} page="check" label={t('strip.nextBranch')} icon="ti-chevrons-left" origin={origin} />
      </span>}
    </span>
  )
}

/**
 * Draw the strip's switch, moves, line and search; the check pair alone with no round in view.
 *
 * @param here - the code of the check open now.
 * @param next - the code of the person's next check, ringed.
 * @param running - the round in view runs: the switch shows only then.
 * @param origin - the getter `useHere` returns for the open check.
 */
export function RoundStrip({ view, here, next, running, origin }: {
  view: StripView; here: string; next: string | null; running: boolean; origin: () => Origin
}) {
  if (view.sections.length === 0) return <StripMoves view={view} origin={origin} />
  const sum = (key: 'in_round' | 'mine' | 'pool') => view.sections.reduce((n, section) => n + section[key], 0)
  return (
    <>
      {running && <>
        <ScopeButtons scope={view.scope} hints="checks" onPick={view.setScope} compact
          counts={{ all: sum('in_round'), mine: sum('mine'), pool: sum('pool') }} />
        <span className="strip-rule" aria-hidden />
      </>}
      <StripMoves view={view} origin={origin} />
      <StripLine sections={view.sections} line={view.line} here={here} next={next} origin={origin} />
      <StripSearch typed={view.typed} onType={view.setTyped} origin={origin} />
    </>
  )
}

/**
 * The strip's search: the field, small until used, and under it the checks of the project the server finds, as the bar's
 * search lists them.
 */
function StripSearch({ typed, onType, origin }: { typed: string; onType: (text: string) => void; origin: () => Origin }) {
  const { api, slug } = useProject()
  const { t } = useLanguage()
  const [hits, setHits] = useState<SearchHit[] | null>(null)
  const [open, setOpen] = useState(false)
  const [focused, setFocused] = useState(false)
  const text = typed.trim()

  useEffect(() => {
    if (!text) { setHits(null); return undefined }
    // an older answer that lands after a newer search is dropped
    let current = true
    const timer = window.setTimeout(() => {
      api.search(text).then((found) => { if (current) setHits(found.checks) }, () => { if (current) setHits([]) })
    }, SEARCH_DELAY_MS)
    return () => { current = false; window.clearTimeout(timer) }
  }, [api, text])

  return (
    <div className={`strip-find ${focused || typed ? 'on' : ''}`}>
      <label className="project-search">
        <Icon name="ti-search" />
        <input type="search" value={typed} autoComplete="off" placeholder={t('strip.searchChecks')} aria-label={t('strip.searchChecks')}
          onChange={(e) => { onType(e.target.value); setOpen(true) }} onFocus={() => { setOpen(true); setFocused(true) }}
          onBlur={() => setFocused(false)}
          onKeyDown={(e) => { if (e.key === 'Escape') setOpen(false) }} />
      </label>
      {open && text && hits && (
        <div className="strip-hits" role="listbox" aria-label={t('strip.searchChecks')}>
          {hits.length === 0 && <p className="strip-hits-none">{t('strip.noCheck')}</p>}
          {hits.map((hit) => (
            <OpenLink key={hit.code} role="option" aria-selected={false} to={pathOf('check', { slug, code: hit.code })}
              here={origin} sameKind onClick={() => setOpen(false)}>
              <span className="code">{hit.code}</span><span className="grow">{hit.element}</span>
              <small>{hit.crumbs.map((crumb) => crumb.title).join(' › ')}</small>
            </OpenLink>
          ))}
        </div>
      )}
    </div>
  )
}
