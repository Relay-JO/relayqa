/**
 * Every closed ticket (docs/design-system.md § 9.1), the old ones too: nothing is deleted.
 *
 * The first 100 come with the page's own read, newest closed first; "More" reads the 100 after the last one shown. The kind
 * and the four filters are the board's, kept in the address and narrowing what has been read, with no request. The way back
 * to the board is the bar's tab.
 */
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import { BoardFilters } from '../components/BoardFilters'
import { ClosedTicketsList } from '../components/ClosedTicketsList'
import { Icon } from '../../../components/Icon'
import { KIND_ICON, TAB_LABEL } from '../../../components/KindMark'
import { TicketCard } from '../components/TicketCard'
import { useLanguage } from '../../../i18n/language'
import { KINDS, filterOf, passes, queryOf, type BoardFilter } from '../lib/board'
import { pathOf } from '../../../lib/pages'
import { useProject } from '../../../lib/ProjectContext'
import { readSaved, save } from '../../../lib/storage'
import type { BoardCard } from '../../../lib/types'
import { useLoad } from '../../../lib/useLoad'
import { useHere, useRestoredScroll, useReturned } from '../../../lib/wayBack'

/** The key under which a browser remembers how the closed tickets are shown. */
const VIEW_KEY = 'closedView'

/** The closed tickets' page. */
export function TicketsClosedPage() {
  const { api, slug } = useProject()
  const { t } = useLanguage()
  const [params, setParams] = useSearchParams()
  const filter = filterOf(params)
  const first = useLoad('GET /api/p/{slug}/tickets/closed', { path: { slug } })
  useRestoredScroll(first.data !== null)
  const was = useReturned()?.was
  const here = useHere({ key: 'tickets.allClosedTitle' }, 'ti-archive')
  // the pages after the first, which "More" read: their cards and the cursor of the page after them
  const [later, setLater] = useState<{ cards: BoardCard[]; next: number | null }>({ cards: [], next: null })
  const [loading, setLoading] = useState(false)
  const [failed, setFailed] = useState<string | null>(null)
  // a list, as the table has always been; the cards are the board's own card
  const [view, setView] = useState<'list' | 'cards'>(() => (readSaved(VIEW_KEY) === 'cards' ? 'cards' : 'list'))
  const pickView = (next: 'list' | 'cards') => {
    save(VIEW_KEY, next)
    setView(next)
  }
  const setFilter = (next: BoardFilter) => setParams(queryOf(next), { replace: true })

  const cards = first.data ? [...first.data.cards, ...later.cards] : []
  const next = later.cards.length ? later.next : first.data?.next_before_id ?? null
  const shown = cards.filter((c) => passes(c, filter))
  const ofKind = cards.filter((c) => passes(c, filter, false))

  /** Read the page after the last card shown and add it below. */
  async function more() {
    if (next === null) return
    setLoading(true)
    try {
      const page = await api.closedTickets(next)
      setLater({ cards: [...later.cards, ...page.cards], next: page.next_before_id })
      setFailed(null)
    } catch (refused) {
      setFailed((refused as Error).message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="board-page">
      <div className="page-head">
        <div className="grow">
          <Link className="btn sm ghost board-back" to={pathOf('tickets', { slug }, queryOf(filter))}><Icon name="ti-arrow-right" />{t('tickets.backToBoard')}</Link>
          <h1>{t('tickets.allClosedTitle')}</h1>
          <p className="sub">{t('tickets.allClosedLine')}</p>
        </div>
      </div>
      {first.error && <div className="error-box">{first.error}</div>}
      {!first.data && !first.error && <div className="loading">{t('common.loading')}</div>}
      {first.data && (
        <>
          <div className="board-show">
            <div className="board-seg" role="radiogroup" aria-label={t('ticket.kind')}>
              <button type="button" role="radio" aria-checked={filter.kind === 'all'} className={filter.kind === 'all' ? 'on' : ''}
                onClick={() => setFilter({ ...filter, kind: 'all' })}>{t('tickets.allKinds')}</button>
              {KINDS.map((k) => (
                <button key={k} type="button" role="radio" aria-checked={filter.kind === k} className={filter.kind === k ? 'on' : ''}
                  onClick={() => setFilter({ ...filter, kind: k })}>
                  <Icon name={KIND_ICON[k]} />{t(TAB_LABEL[k])} <b>{ofKind.filter((c) => c.kind === k).length}</b>
                </button>
              ))}
            </div>
            <div className="board-seg" role="radiogroup" aria-label={t('tickets.view')}>
              {(['list', 'cards'] as const).map((v) => (
                <button key={v} type="button" role="radio" aria-checked={view === v} className={view === v ? 'on' : ''} onClick={() => pickView(v)}>
                  <Icon name={v === 'list' ? 'ti-list' : 'ti-layout-grid'} />{t(v === 'list' ? 'tickets.viewList' : 'tickets.viewCards')}
                </button>
              ))}
            </div>
          </div>
          <BoardFilters filter={filter} onChange={setFilter} cards={cards} shown={shown.length} total={cards.length} />
          {shown.length === 0
            ? <div className="empty">{t('tickets.noneHere')}</div>
            : view === 'list' ? <ClosedTicketsList cards={shown} here={here} />
              : <div className="board-list">{shown.map((c) => <TicketCard key={c.code} card={c} here={here} was={was} />)}</div>}
          {failed && <div className="error-box">{failed}</div>}
          {next !== null && (
            <div className="actions"><button type="button" className="btn" disabled={loading} onClick={() => void more()}>{t('open.more')}</button></div>
          )}
        </>
      )}
    </div>
  )
}
