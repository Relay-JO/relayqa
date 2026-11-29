/**
 * The tickets' board (docs/design-system.md § 9.1): a tab for each status with its cards in a grid of 12 a page, the
 * scope and the kind in one row of filters, the scope showing only its own cards, and the monitor folded to one line.
 *
 * One read answers every open ticket, the closed of 30 days and the deferred. The scope, the kind and the four filters narrow
 * that answer on the page, so none of them sends a request. The tab, the kind and the filters live in the address
 * (`?status=`, `?kind=`, `?priority=`, `?severity=`, `?section=`, `?by=`), so the way back from a ticket returns to the same
 * board; the scope is the frame's, shared with the round's page.
 */
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import { BoardFilters, FilterCount, KindSelect } from '../components/BoardFilters'
import { Icon } from '../../../components/Icon'
import { useLayout } from '../../../components/Layout'
import { Monitor } from '../components/Monitor'
import { Pager } from '../../../components/Pager'
import { ScopeButtons } from '../../../components/ScopeButtons'
import { Tabs } from '../../../components/Tabs'
import { TicketCard } from '../components/TicketCard'
import { useLanguage } from '../../../i18n/language'
import { KINDS, filterOf, inScope, passes, queryOf, tabOf, tabsOf, type BoardFilter, type BoardTab } from '../lib/board'
import { pathOf } from '../../../lib/pages'
import { CARD_SIZES, pageOf, type Paging } from '../../../lib/paging'
import { useProject } from '../../../lib/ProjectContext'
import { toneClass } from '../../../lib/tone'
import type { Board, BoardCard, TicketKind } from '../../../lib/types'
import { useLoad } from '../../../lib/useLoad'
import { useHere, useRestoredScroll, useReturned, type Origin } from '../../../lib/wayBack'

/** Return the page that holds the card the way back returned from, else the first. */
function pagingAt(cards: BoardCard[], was: string | undefined): Paging {
  return { page: Math.max(0, Math.floor(cards.findIndex((c) => c.code === was) / CARD_SIZES[0])), per: CARD_SIZES[0] }
}

/**
 * The filters' row, the tabs and the chosen tab's cards, paged; mounted once the board is read, so the way back can open on
 * the page holding its card.
 *
 * @param tab - the tab the address names.
 * @param was - the code the way back returned from.
 */
function BoardBody({ data, filter, tab, onFilter, onTab, was, here }: {
  data: Board
  filter: BoardFilter
  tab: BoardTab
  onFilter: (next: BoardFilter) => void
  onTab: (tab: BoardTab) => void
  was: string | undefined
  here: () => Origin
}) {
  const { slug, label, nameOf } = useProject()
  const { t } = useLanguage()
  const { scope, setScope } = useLayout()
  const cards = data.cards
  const open = cards.filter((c) => !!label('ticket_statuses', c.status)?.is_open)
  const shown = open.filter((c) => passes(c, filter))
  const scoped = cards.filter((c) => passes(c, filter) && inScope(c, scope))
  const tabs = tabsOf(scope, scoped)
  const current = tabs.includes(tab) ? tab : tabs[0]
  const inTab = scoped.filter((c) => c.status === current)
  const deferred = current === 'closed' ? scoped.filter((c) => c.status === 'deferred') : []
  // the kinds' counts: the open cards in the scope under the four filters
  const ofKind = open.filter((c) => passes(c, filter, false) && inScope(c, scope))
  const kindCounts = Object.fromEntries(KINDS.map((k) => {
    const mine = ofKind.filter((c) => c.kind === k)
    return [k, { open: mine.length, urgent: mine.filter((c) => c.priority === 'urgent').length }]
  })) as Record<TicketKind, { open: number; urgent: number }>

  // a scope, a filter or a tab sends the grid to its first page, keeping the size chosen
  const listKey = `${scope}|${current}|${JSON.stringify(queryOf(filter))}`
  const [saved, setSaved] = useState(() => ({ key: listKey, ...pagingAt(inTab, was) }))
  const paging: Paging = saved.key === listKey ? saved : { page: 0, per: saved.per }
  const { from, to } = pageOf(inTab.length, paging)

  const lookup = (status: string) => label('ticket_statuses', status)
  const nameOfTab = (status: BoardTab) => (status === 'closed' ? t('tickets.closedLane') : nameOf(lookup(status)) ?? status)
  const draw = (card: BoardCard) => <TicketCard key={card.code} card={card} here={here} was={was} star={scope === 'all'} />

  return (
    <>
      <BoardFilters filter={filter} onChange={onFilter} cards={cards}>
        <ScopeButtons scope={scope} onPick={setScope}
          counts={{ all: shown.length, mine: shown.filter((c) => c.mine).length, pool: shown.filter((c) => c.pool).length }} />
        <span className="board-rule" aria-hidden />
        <KindSelect kind={filter.kind} counts={kindCounts} onChange={(kind) => onFilter({ ...filter, kind })} />
      </BoardFilters>
      <Tabs label={t('tickets.statuses')} className="task-tabs board-tabs" chosen={current} onPick={onTab}
        items={tabs.map((status) => ({
          id: status,
          className: `${toneClass(lookup(status)?.tone)} ${status === 'closed' ? 'board-tab-closed' : ''}`,
          content: <>{nameOfTab(status)}<b>{scoped.filter((c) => c.status === status).length}</b></>,
        }))}
        // the tabs' line ends with "shown n of N" and "Clear": the filters' row stays as it is (design-system.md § 9.1)
        wrapRow={(row) => (
          <div className="board-tabs-line">
            {row}
            <FilterCount filter={filter} onChange={onFilter} shown={shown.length} total={open.length} />
          </div>
        )}>
        {current === 'closed' && (
          <div className="board-sub">
            <span className="muted small">{t('tickets.last30')}</span>
            <Link className="board-all" to={pathOf('ticketsClosed', { slug }, queryOf(filter))}><Icon name="ti-archive" />{t('tickets.allClosed')}</Link>
          </div>
        )}
        {inTab.length === 0
          ? <span className="muted small board-none">{t('tickets.noneHere')}</span>
          : <div className="board-grid">{inTab.slice(from, to).map(draw)}</div>}
        <Pager total={inTab.length} paging={paging} sizes={CARD_SIZES} word="pager.cards" onChange={(next) => setSaved({ key: listKey, ...next })} />
        {deferred.length > 0 && (
          <>
            <h3 className={`board-deferred ${toneClass(lookup('deferred')?.tone)}`}>{t('tickets.deferred')}<b>{deferred.length}</b></h3>
            <div className="board-grid">{deferred.map(draw)}</div>
          </>
        )}
        <p className="muted small board-note">{t('tickets.orderNote')}</p>
      </Tabs>
    </>
  )
}

/** The tickets page. */
export function TicketsPage() {
  const { slug, boot } = useProject()
  const { t } = useLanguage()
  const { openTicketModal } = useLayout()
  const [params, setParams] = useSearchParams()
  const filter = filterOf(params)
  const tab = tabOf(params)
  const { data, error } = useLoad('GET /api/p/{slug}/board', { path: { slug } })
  useRestoredScroll(data !== null)
  const was = useReturned()?.was
  const here = useHere({ key: 'nav.tickets' }, 'ti-list-check')
  /** Take another kind, other filters or another tab, in the address, and replace the entry: the way back returns to this board. */
  const write = (next: BoardFilter, to: BoardTab) => setParams({ ...queryOf(next), ...(to !== 'new' && { status: to }) }, { replace: true })

  return (
    <div className="board-page">
      <div className="page-head">
        <div className="grow">
          <h1>{t('nav.tickets')}</h1>
          {data && <p className="sub">{t('tickets.boardLine', { open: data.scope_counts.all, project: `⁨${boot.project.name}⁩`, mine: data.scope_counts.mine })}</p>}
        </div>
        {/* the new ticket starts on the chosen kind, a bug when the board shows them all */}
        <button className="btn primary" onClick={() => openTicketModal({ kind: filter.kind === 'all' ? 'bug' : filter.kind, nodeId: null })}>
          <Icon name="ti-plus" />{t('nav.addTicket')}
        </button>
      </div>
      {error && <div className="error-box">{error}</div>}
      {!data && !error && <div className="loading">{t('common.loading')}</div>}
      {data && (
        <>
          <Monitor monitor={data.monitor} onKind={(kind) => write({ ...filter, kind }, tab)} />
          <BoardBody data={data} filter={filter} tab={tab} was={was} here={here}
            onFilter={(next) => write(next, tab)} onTab={(to) => write(filter, to)} />
        </>
      )}
    </div>
  )
}
