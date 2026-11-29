/**
 * The security log in the list's frame, a page at a time with the pager (docs/design-system.md § 9.1): when, what,
 * who, from which address, and what else is known.
 *
 * The project's log, "My sign-ins" and the admin's whole log are this list over three sources. A page asked while another
 * is on its way wins: the older answer is dropped when it comes.
 *
 * @param heading - the frame's name.
 * @param holds - what the frame's head says the log holds, from its total.
 * @param showProject - a column for the project each event belongs to (the admin's whole log).
 * @param own - the person's own sign-ins: who did it is the person, and the detail is theirs to know, so both columns
 *   are left out.
 * @param onFirstPage - called with each first page loaded: the admin's log keeps the projects it names.
 */
import { useEffect, useRef, useState } from 'react'

import { useLanguage } from '../../../i18n/language'
import { fmtDateTime } from '../../../lib/format'
import { ROOT_SIZES, type Paging } from '../../../lib/paging'
import { detailText } from '../lib/securityDetail'
import type { SecurityEvent, SecurityLog } from '../../../lib/types'
import { DataTable, type Column } from '../../../components/DataTable'
import { ListFrame } from '../../../components/ListFrame'
import { Pager } from '../../../components/Pager'

/** The list over a source of pages: `load(offset, limit)` returns the page that starts after `offset` events. */
export function SecurityLogTable({ load, heading, holds, own = false, showProject = false, onFirstPage }: {
  load: (offset: number, limit: number) => Promise<SecurityLog>
  heading: string
  holds: (total: number) => string
  own?: boolean
  showProject?: boolean
  onFirstPage?: (page: SecurityLog) => void
}) {
  const { t, lang } = useLanguage()
  const [paging, setPaging] = useState<Paging>({ page: 0, per: ROOT_SIZES[0] })
  const [log, setLog] = useState<SecurityLog | null>(null)
  const [error, setError] = useState<string | null>(null)
  const asked = useRef(0)

  // a new source (the admin's project) starts again on the first page
  useEffect(() => {
    setPaging((now) => (now.page === 0 ? now : { ...now, page: 0 }))
  }, [load])

  useEffect(() => {
    const ask = ++asked.current
    load(paging.page * paging.per, paging.per).then((page) => {
      if (ask !== asked.current) return
      setLog(page)
      setError(null)
      if (paging.page === 0) onFirstPage?.(page)
    }, (refused: Error) => {
      if (ask === asked.current) setError(refused.message)
    })
  }, [load, paging, onFirstPage])

  const columns: Column<SecurityEvent>[] = [
    { key: 'at', header: t('securityLog.when'), kind: 'date', cell: (e) => <bdi>{fmtDateTime(e.at, lang)}</bdi> },
    { key: 'event', header: t('securityLog.event'), kind: 'fit', cell: (e) => (lang === 'ar' ? e.name_ar : e.name_en) },
    ...(showProject ? [{ key: 'project', header: t('nav.project'), kind: 'code' as const, cell: (e: SecurityEvent) => e.project_slug ?? '—' }] : []),
    ...(own ? [] : [{ key: 'done_by', header: t('securityLog.who'), kind: 'text' as const, cell: (e: SecurityEvent) => e.done_by_name ?? '—' }]),
    ...(own ? [] : [{
      key: 'detail', header: t('securityLog.detail'), kind: 'long' as const,
      cell: (e: SecurityEvent) => { const text = detailText(e, t); return text ? <bdi>{text}</bdi> : '—' }, hover: (e: SecurityEvent) => detailText(e, t),
    }]),
    { key: 'ip', header: t('securityLog.ip'), kind: 'code', cell: (e) => <span className="ltr">{e.ip ?? '—'}</span> },
  ]
  if (!log) return error ? <div className="error-box">{error}</div> : <div className="loading">{t('common.loading')}</div>
  return (
    <>
      {/* a page that fails to load leaves the page already read where it is */}
      {error && <div className="error-box">{error}</div>}
      <ListFrame heading={heading} holds={holds(log.total)}>
        {log.events.length === 0
          ? <div className="empty">{t('securityLog.empty')}</div>
          : <DataTable noHead rows={log.events} columns={columns} rowKey={(e) => e.id} />}
      </ListFrame>
      <Pager total={log.total} paging={paging} sizes={ROOT_SIZES} onChange={setPaging} />
    </>
  )
}
