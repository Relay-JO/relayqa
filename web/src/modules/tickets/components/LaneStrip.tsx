/**
 * The strip over an open ticket (docs/design-system.md § 9.3): one line after the way back, every control 30px high.
 * The project's switch All · Mine, compact; a short rule; a button of the open ticket's status, in its colour with its
 * count, whose menu lists the statuses in view; the ticket pair ‹ 2 of 18 ›, saying on hover where each move leads;
 * that status's tickets alone, as chips, the open one ringed in the middle; the search, small until used.
 *
 * A status of the menu opens its first ticket in view; a chip opens its ticket. Both keep the way back. The line hides
 * its scrollbar and the wheel scrolls it sideways, as the open check's does. The page's one read carries the lanes, so
 * nothing here sends a request.
 */
import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

import { useLanguage } from '../../../i18n/language'
import { pathOf } from '../../../lib/pages'
import { useProject } from '../../../lib/ProjectContext'
import { ticketMatches, type StripTicket, type TicketStripView } from '../../../lib/strip'
import { toneClass } from '../../../lib/tone'
import { useEdgeFade } from '../../../lib/useEdgeFade'
import { openFrom, type OpenState, type Origin } from '../../../lib/wayBack'
import { Icon } from '../../../components/Icon'
import { PopupMenu } from '../../../components/PopupMenu'
import { Hint } from '../../../components/Hint'
import { OpenLink } from '../../../components/OpenLink'
import { Position, StripPair } from '../../../components/RoundStrip'
import { ScopeButtons } from '../../../components/ScopeButtons'
import { SearchField } from '../../../components/SearchField'

/**
 * Draw the strip's line.
 *
 * @param here - the code of the ticket open now, ringed; its status is the button's.
 * @param origin - the getter `useHere` returns for the open ticket.
 */
export function LaneStrip({ view, here, origin }: { view: TicketStripView; here: string; origin: () => Origin }) {
  const { slug, label, nameOf } = useProject()
  const { t } = useLanguage()
  const navigate = useNavigate()
  const current = useLocation().state as Partial<OpenState> | null
  const button = useRef<HTMLButtonElement>(null)
  const [at, setAt] = useState<{ x: number; y: number } | null>(null)
  const [focused, setFocused] = useState(false)
  useLayoutEffect(() => {
    const box = document.querySelector('.ticket-strip-chips')
    const chip = box?.querySelector('.ticket-chip.here')
    if (!box || !chip) return
    const at = chip.getBoundingClientRect()
    const middle = box.getBoundingClientRect()
    box.scrollLeft += (at.left + at.width / 2) - (middle.left + middle.width / 2)
  }, [here, view.typed, view.scope])
  useEdgeFade('.ticket-strip-chips', [here, view.typed, view.scope])
  // the line hides its scrollbar so its chips share one edge with the controls: the wheel scrolls it sideways
  useEffect(() => {
    const box = document.querySelector<HTMLElement>('.ticket-strip-chips')
    if (!box) return undefined
    const onWheel = (e: WheelEvent) => {
      if (Math.abs(e.deltaY) <= Math.abs(e.deltaX) || box.scrollWidth <= box.clientWidth) return
      e.preventDefault()
      box.scrollLeft += getComputedStyle(box).direction === 'rtl' ? -e.deltaY : e.deltaY
    }
    box.addEventListener('wheel', onWheel, { passive: false })
    return () => box.removeEventListener('wheel', onWheel)
  }, [])
  // a ticket outside the board's set (closed long ago) stands in no lane: no status of the strip is its own
  const own = view.all.find((x) => x.code === here)?.status
  const searched = view.all.filter((x) => ticketMatches(x, view.typed))
  const statuses = [...new Set(view.shown.map((x) => x.status))]
  const chips = view.shown.filter((x) => x.status === own)
  const tone = (status: StripTicket['status']) => toneClass(label('ticket_statuses', status)?.tone)
  const name = (status: StripTicket['status']) => nameOf(label('ticket_statuses', status)) ?? status
  const to = (code: string) => pathOf('ticket', { slug, code })

  /** Open the menu under the button, its start edge on the button's. */
  const open = () => {
    const box = button.current!.getBoundingClientRect()
    const rtl = getComputedStyle(button.current!).direction === 'rtl'
    setAt({ x: rtl ? box.right : box.left, y: box.bottom + 4 })
  }

  /** Open a status's first ticket in view, the open one for its own, keeping the way back as a chip does. */
  const openStatus = (status: StripTicket['status']) => {
    const first = chips.length > 0 && status === own ? here : view.shown.find((x) => x.status === status)!.code
    navigate(to(first), { state: openFrom(origin(), current, true) })
  }

  return (
    <div className="ticket-strip">
      <ScopeButtons scope={view.scope === 'mine' ? 'mine' : 'all'} only={['all', 'mine']} onPick={view.setScope} compact
        counts={{ all: searched.length, mine: searched.filter((x) => x.mine).length, pool: 0 }} />
      <span className="strip-rule" aria-hidden />
      {statuses.length > 0 && (
        <button ref={button} type="button" className={`ticket-status ${chips.length ? tone(own!) : 'none'}`}
          aria-haspopup="menu" aria-expanded={at !== null} onClick={open}>
          {chips.length ? name(own!) : t('strip.statuses')}<b>{chips.length || statuses.length}</b>
          <Icon name="ti-chevron-down" />
        </button>
      )}
      {at && <PopupMenu {...at} heading={t('strip.statuses')} plain opener={button.current} onClose={() => setAt(null)}
        acts={statuses.map((status) => ({
          icon: 'ti-point', tone: tone(status), label: name(status),
          count: view.shown.filter((x) => x.status === status).length, onSelect: () => openStatus(status),
        }))} />}
      <span className="strip-moves">
        <StripPair prev={view.moves.prev} next={view.moves.next} page="ticket" origin={origin}
          labels={[t('open.previous'), t('open.next')]} icons={['ti-chevron-right', 'ti-chevron-left']}>
          {view.place && <Position {...view.place} />}
        </StripPair>
      </span>
      <div className="ticket-strip-chips edge-fade">
        {chips.length === 0 ? <small className="muted">{t(view.shown.length ? 'strip.noneInStatus' : 'strip.noTicket')}</small>
          : chips.map((x) => (
            <Hint key={x.code} text={x.title}>
              <OpenLink className={`ticket-chip ${tone(x.status)} ${x.code === here ? 'here' : ''}`} to={to(x.code)} here={origin} sameKind
                aria-current={x.code === here ? 'page' : undefined}>{x.code}</OpenLink>
            </Hint>
          ))}
      </div>
      <div className={`strip-find ${focused || view.typed ? 'on' : ''}`} onFocus={() => setFocused(true)} onBlur={() => setFocused(false)}>
        <SearchField label={t('strip.searchTickets')} typed={view.typed} onType={view.setTyped} />
      </div>
    </div>
  )
}
