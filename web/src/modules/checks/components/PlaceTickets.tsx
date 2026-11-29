/**
 * A kind's tab on a section's or branch's page (docs/design-system.md § 9.2): the status chips, the priority and
 * severity filters, the tickets' lines, "Add ticket" and the way to all the project's tickets of the kind.
 *
 * The filters work over the open and deferred tickets the page loaded, with no request; the closed ones are
 * counted by the page and read when "Closed" or "All" is picked, 100 at a time.
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'

import { useLanguage } from '../../../i18n/language'
import { pathOf } from '../../../lib/pages'
import { useProject } from '../../../lib/ProjectContext'
import { useReload } from '../../../lib/stale'
import type { ClosedCount, PlaceClosedQuery, TicketKind, TicketRow } from '../../../lib/types'
import type { Origin } from '../../../lib/wayBack'
import { Badge, StatusBadge } from '../../../components/Badge'
import { HeldByCell } from '../../../components/HeldByCell'
import { Icon } from '../../../components/Icon'
import { TAB_LABEL } from '../../../components/KindMark'
import { Empty, useLayout } from '../../../components/Layout'
import { OpenLink } from '../../../components/OpenLink'
import { TicketFilters } from './TicketFilters'

/** A ticket's line: its priority and code, its title with its check and place, its severity, status and holder. */
function TicketLine({ row: r, origin }: { row: TicketRow; origin: () => Origin }) {
  const { slug } = useProject()
  const { t } = useLanguage()
  const parent = r.parent_code && (r.depth === 0 || r.status === 'closed')
    ? t('ticket.short.arose', { code: r.parent_code }) : null
  const where = [r.check_code, r.crumbs.map((c) => c.title).join(' › '), parent].filter(Boolean).join(' · ')
  return (
    <OpenLink to={pathOf('ticket', { slug, code: r.code })} here={origin} className="row">
      <Badge kind="priorities" code={r.priority} empty={t('common.unset')} />
      <span className="code">{r.code}</span>
      <span>{r.title}<small>{where}</small></span>
      <span><Badge kind="severities" code={r.severity} empty={t('common.unset')} /> <StatusBadge status={r.status} reason={r.close_reason} /></span>
      <span className="small"><HeldByCell held={r.held_by} /></span>
    </OpenLink>
  )
}

/**
 * A kind's closed tickets on the place, newest closed first, read by the act 100 at a time: the page's read holds none.
 * A change of a filter reads the first 100 again, and so does a write that makes the page stale.
 */
function ClosedLines({ nodeId, kind, priority, severity, origin }: {
  nodeId: number; kind: TicketKind; priority: string; severity: string; origin: () => Origin
}) {
  const { api } = useProject()
  const { t } = useLanguage()
  const [read, setRead] = useState<{ rows: TicketRow[]; next: number | null } | null>(null)
  const [loading, setLoading] = useState(false)
  const [failed, setFailed] = useState<string | null>(null)
  // a read answered after a newer one was sent, or after the tab was left, is dropped
  const asked = useRef(0)
  const fetchPage = useCallback(async (before: number | null, kept: TicketRow[]) => {
    const mine = ++asked.current
    setLoading(true)
    try {
      const page = await api.placeClosedTickets(nodeId, {
        kind, priority: (priority || undefined) as PlaceClosedQuery['priority'],
        severity: (severity || undefined) as PlaceClosedQuery['severity'], before_id: before ?? undefined,
      })
      if (mine !== asked.current) return
      setRead({ rows: [...kept, ...page.rows], next: page.next_before_id })
      setFailed(null)
    } catch (refused) {
      if (mine === asked.current) setFailed((refused as Error).message)
    } finally {
      if (mine === asked.current) setLoading(false)
    }
  }, [api, nodeId, kind, priority, severity])
  const first = useCallback(() => fetchPage(null, []), [fetchPage])
  useEffect(() => { void first() }, [first])
  useEffect(() => () => { asked.current++ }, [])
  useReload('GET /api/p/{slug}/nodes/{node_id}', first)
  return (
    <>
      {read?.rows.map((r) => <TicketLine key={r.id} row={r} origin={origin} />)}
      {!read && !failed && <div className="loading">{t('common.loading')}</div>}
      {failed && <div className="error-box">{failed}</div>}
      {read && read.next !== null && (
        <div className="actions"><button type="button" className="btn sm" disabled={loading} onClick={() => void fetchPage(read.next, read.rows)}>{t('open.more')}</button></div>
      )}
    </>
  )
}

/**
 * Draw one kind's tickets of the place.
 *
 * @param rows - the place's open and deferred tickets of this kind.
 * @param closed - the counts of the place's closed tickets, every kind.
 * @param nodeId - the place, which "Add ticket" opens the ticket form for.
 */
export function PlaceTickets({ rows, closed, kind, nodeId, origin }: { rows: TicketRow[]; closed: ClosedCount[]; kind: TicketKind; nodeId: number; origin: () => Origin }) {
  const { slug, label } = useProject()
  const { t } = useLanguage()
  const { openTicketModal } = useLayout()
  const [status, setStatus] = useState('open')
  const [priority, setPriority] = useState('')
  const [severity, setSeverity] = useState('')
  const isOpen = (r: TicketRow) => !!label('ticket_statuses', r.status)?.is_open
  // statuses are counted after priority and severity and before the status chip, as the server counts them on the tickets page
  const filtered = rows.filter((r) => (!priority || r.priority === priority) && (!severity || r.severity === severity))
  const byStatus: Record<string, number> = {}
  for (const r of filtered) byStatus[r.status] = (byStatus[r.status] ?? 0) + 1
  // the closed ones are counted by the page, under the same filters
  byStatus.closed = closed.filter((c) => c.kind === kind && (!priority || c.priority === priority) && (!severity || c.severity === severity))
    .reduce((n, c) => n + c.n, 0)
  const withClosed = (status === 'closed' || status === 'all') && byStatus.closed > 0
  const shown = filtered.filter((r) => (status === 'all' ? true : status === 'open' ? isOpen(r) : r.status === status))
  return (
    <>
      <TicketFilters kind={kind} status={status} onStatus={setStatus} priority={priority} onPriority={setPriority}
        severity={severity} onSeverity={setSeverity} counts={{ open: filtered.filter(isOpen).length, total: filtered.length + byStatus.closed, byStatus }} />
      <div className="place-tlist">
        {shown.length === 0 && !withClosed ? <Empty>{t('node.noTickets')}</Empty> : shown.map((r) => <TicketLine key={r.id} row={r} origin={origin} />)}
        {withClosed && <ClosedLines nodeId={nodeId} kind={kind} priority={priority} severity={severity} origin={origin} />}
      </div>
      <div className="place-tfoot">
        <button type="button" className="btn sm" onClick={() => openTicketModal({ kind, nodeId })}><Icon name="ti-plus" />{t('nav.addTicket')}</button>
        <Link className="more" to={pathOf('tickets', { slug }, { kind })}>{t('node.allOfProject', { what: t(TAB_LABEL[kind]) })}</Link>
      </div>
    </>
  )
}
