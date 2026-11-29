/**
 * The card that floats above a tile of the round's map (docs/design-system.md § 5.3, "The hover card"): the check's
 * title at once, and its facts and the tickets it opened from the read the card sends when it opens.
 *
 * One card serves the page. It shows 250ms after the pointer rests on a tile, or at once when Tab reaches one; it hides
 * 150ms after the pointer leaves the tile and the card, and at once on Esc or when the page scrolls.
 */
import { useCallback, useEffect, useLayoutEffect, useRef, useState, type CSSProperties, type FocusEvent, type KeyboardEvent as ReactKeyboardEvent, type MouseEvent, type ReactNode, type RefObject } from 'react'
import { createPortal } from 'react-dom'

import { useLanguage } from '../i18n/language'
import { fmtShort } from '../lib/format'
import { pathOf } from '../lib/pages'
import { useProject } from '../lib/ProjectContext'
import type { MapTile, TileCardFacts } from '../lib/types'
import type { Origin } from '../lib/wayBack'
import { Badge } from './Badge'
import { Icon } from './Icon'
import { KindIcon } from './KindMark'
import { OpenLink } from './OpenLink'

/** How long the pointer rests on a tile before the card shows, and how long after leaving before it hides, in milliseconds. */
const SHOW_AFTER_MS = 250
const HIDE_AFTER_MS = 150
/** The gap between the card and its tile, and the room the card keeps from the window's edge. */
const GAP = 10
const EDGE = 12

/** The tile the card is about: its facts, where it stands on the map, and the element the card floats above. */
export interface CardTarget { tile: MapTile; where: string; anchor: HTMLElement }

/** Return the tile an event of the container came from: any element with `data-code`. */
const tileOf = (e: { target: EventTarget }) => (e.target as HTMLElement).closest<HTMLElement>('[data-code]')

/**
 * Return the handlers to put on the map's container and the target of the card now.
 *
 * The container hears the tiles by delegation: a tile is any element with `data-code` under it, and `find` turns its
 * code into the tile and its place on the map.
 */
function useTileCard(find: (code: string) => { tile: MapTile; where: string } | undefined) {
  const [target, setTarget] = useState<CardTarget | null>(null)
  const timers = useRef<{ show: number; hide: number }>({ show: 0, hide: 0 })
  const shown = useRef(false)
  const clear = () => {
    window.clearTimeout(timers.current.show)
    window.clearTimeout(timers.current.hide)
  }
  const hide = useCallback((now = false) => {
    clear()
    const done = () => {
      shown.current = false
      setTarget(null)
    }
    if (now) done()
    else timers.current.hide = window.setTimeout(done, HIDE_AFTER_MS)
  }, [])
  const show = (el: HTMLElement, after: number) => {
    const found = find(el.dataset.code ?? '')
    if (!found) return
    clear()
    const open = () => {
      shown.current = true
      setTarget({ ...found, anchor: el })
    }
    if (after === 0) open()
    else timers.current.show = window.setTimeout(open, after)
  }
  useEffect(() => {
    const away = () => hide(true)
    const escape = (e: KeyboardEvent) => { if (e.key === 'Escape') away() }
    document.addEventListener('scroll', away, true)
    document.addEventListener('keydown', escape)
    return () => {
      document.removeEventListener('scroll', away, true)
      document.removeEventListener('keydown', escape)
      clear()
    }
  }, [hide])
  return {
    target,
    /** Keep the card while the pointer is on it. */
    keep: () => window.clearTimeout(timers.current.hide),
    leave: () => hide(),
    /** Hide the card at once: a tile's menu opens over it. */
    hideNow: () => hide(true),
    handlers: {
      onMouseOver: (e: MouseEvent) => { const el = tileOf(e); if (el) show(el, shown.current ? 0 : SHOW_AFTER_MS) },
      onMouseOut: (e: MouseEvent) => { if (tileOf(e)) hide() },
      onFocus: (e: FocusEvent) => { const el = tileOf(e); if (el) show(el, 0) },
      onBlur: (e: FocusEvent) => { if (tileOf(e)) hide() },
    },
  }
}

/** Where the card stands: its left and top edges, which side of its tile it is on, and where its notch points. */
interface Place { left: number; top: number; side: 'above' | 'below'; notch: number }

/**
 * Return where to put the card: above its tile, or under it when there is no room, with its notch pointing at the tile.
 *
 * @param content - what the card holds beyond its title: the card is placed again when it changes, since the facts that
 * come after it opens make it taller, and a card above its tile would grow down over it.
 */
function useFloating(card: RefObject<HTMLDivElement | null>, anchor: HTMLElement, content: unknown): Place | null {
  const [place, setPlace] = useState<Place | null>(null)
  useLayoutEffect(() => {
    const el = card.current
    if (!el) return
    const r = anchor.getBoundingClientRect()
    const above = r.top - el.offsetHeight - GAP - 2 > 70
    const left = Math.max(EDGE, Math.min(window.innerWidth - el.offsetWidth - EDGE, r.left + r.width / 2 - el.offsetWidth / 2))
    setPlace({ left, top: above ? r.top - el.offsetHeight - GAP : r.bottom + GAP, side: above ? 'above' : 'below', notch: r.left + r.width / 2 - left })
  }, [anchor, card, content])
  return place
}

/**
 * The card.
 *
 * @param target - the tile it is about; the card draws nothing without one.
 * @param origin - the getter `useHere` returns for the page, which a link in the card carries as the way back.
 * @param keep - called when the pointer enters the card, so it stays.
 * @param leave - called when the pointer leaves the card.
 */
function TileCard({ target, origin, sameKind, acts, keep, leave }: { target: CardTarget | null; origin: () => Origin; sameKind: boolean; acts: boolean; keep: () => void; leave: () => void }) {
  if (!target) return null
  return createPortal(<Card target={target} origin={origin} sameKind={sameKind} acts={acts} keep={keep} leave={leave} />, document.body)
}

/**
 * The container of a map of tiles, with the card that floats above whichever tile the pointer or the focus rests on.
 *
 * The card's state lives here, and `children` is an element the parent made, so showing or hiding the card renders the
 * card alone and not the map under it.
 *
 * @param find - turns a tile's code into the tile and its place on the map.
 * @param origin - the getter `useHere` returns for the page, which a link in the card carries as the way back.
 * @param onMenu - a right click on a tile, or the context-menu key or Shift+F10 on it, opens the tile's menu (the round's
 * map); the card's foot says so.
 */
export function TileCardHost({ find, origin, sameKind = false, className, onMenu, children }: {
  find: (code: string) => { tile: MapTile; where: string } | undefined; origin: () => Origin; className: string; children: ReactNode
  /** The tiles stand on an open check's strip: the card's link to the check keeps the way back. */
  sameKind?: boolean
  onMenu?: (tile: HTMLElement, x: number, y: number) => void
}) {
  const card = useTileCard(find)
  const menu = onMenu && {
    onContextMenu: (e: MouseEvent) => {
      const el = tileOf(e)
      if (!el) return
      e.preventDefault()
      e.stopPropagation()
      card.hideNow()
      onMenu(el, e.clientX, e.clientY)
    },
    onKeyDown: (e: ReactKeyboardEvent<HTMLElement>) => {
      const el = tileOf(e)
      if (!el || !(e.key === 'ContextMenu' || (e.shiftKey && e.key === 'F10'))) return
      e.preventDefault()
      const box = el.getBoundingClientRect()
      card.hideNow()
      onMenu(el, box.right, box.bottom)
    },
  }
  return (
    <div className={className} {...card.handlers} {...menu}>
      {children}
      <TileCard target={card.target} origin={origin} sameKind={sameKind} acts={onMenu !== undefined} keep={card.keep} leave={card.leave} />
    </div>
  )
}

/** Return a tile's card facts, read once when the card opens; null until they come, or when the read failed. */
function useFacts(code: string): TileCardFacts | null {
  const { api } = useProject()
  const [facts, setFacts] = useState<TileCardFacts | null>(null)
  useEffect(() => {
    let open = true
    setFacts(null)
    // a refusal or a broken server is shown by the client's own toast (apiClient.ts): the card keeps its title
    api.tileCard(code).then((answer) => { if (open) setFacts(answer) }, () => undefined)
    return () => { open = false }
  }, [api, code])
  return facts
}

/** The card's body, once there is a tile to float above. */
function Card({ target, origin, sameKind, acts, keep, leave }: { target: CardTarget; origin: () => Origin; sameKind: boolean; acts: boolean; keep: () => void; leave: () => void }) {
  const { tile, where, anchor } = target
  const { slug, label, nameOf } = useProject()
  const { t, lang } = useLanguage()
  const ref = useRef<HTMLDivElement>(null)
  const facts = useFacts(tile.code)
  const place = useFloating(ref, anchor, facts)
  const holder = tile.mine ? t('round.card.mine') : tile.pool ? t('check.inPool') : facts?.holder ? t('round.card.heldBy', { name: facts.holder }) : null
  const meta = [where, facts && nameOf(label('check_types', facts.check_type)), holder, facts?.tested ? `${fmtShort(facts.tested.at, lang)} · ${facts.tested.by}` : null]
  const tickets = facts?.tickets ?? []
  return (
    <div ref={ref} className={`tile-card ${place ? '' : 'placing'}`} role="tooltip" onMouseEnter={keep} onMouseLeave={leave} data-side={place?.side}
      style={{ '--left': `${place?.left ?? 0}px`, '--top': `${place?.top ?? 0}px`, '--notch-x': `${place?.notch ?? 0}px` } as CSSProperties}>
      <OpenLink className="tc-top" to={pathOf('check', { slug, code: tile.code })} here={origin} sameKind={sameKind} tabIndex={-1}>
        <span className="code">{tile.code}</span>
        {tile.mine && <span className="mine-star in-key" aria-hidden>★</span>}
        <span className="grow" />
        {tile.result && <Badge kind="results" code={tile.result} />}
      </OpenLink>
      <div className="tc-title">{tile.title}</div>
      <div className="tc-meta">{meta.filter(Boolean).join(' · ')}</div>
      {facts?.note && <div className="tc-note"><Icon name="ti-note" /><span>{facts.note}</span></div>}
      {tickets.length > 0 && (
        <div className="tc-out">
          <small>{t('round.card.cameOut')}</small>
          {tickets.map((tk) => (
            <OpenLink key={tk.code} className="tc-tk" to={pathOf('ticket', { slug, code: tk.code })} here={origin} tabIndex={-1}>
              <span className="arr" aria-hidden>{tk.parent_code ? '↳' : ''}</span><KindIcon kind={tk.kind} /><span className="code">{tk.code}</span>
              <span className="t">{tk.title}</span><Badge kind="ticket_statuses" code={tk.status} />
            </OpenLink>
          ))}
        </div>
      )}
      <div className="tc-foot">{t(tickets.length ? (acts ? 'round.card.footTicketsActs' : 'round.card.footTickets') : (acts ? 'round.card.footActs' : 'round.card.foot'))}</div>
    </div>
  )
}
