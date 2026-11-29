/**
 * The tickets monitor (docs/design-system.md § 9.1): folded to one line (what is open, urgent, still, reopened and closed),
 * and opened to the table, a row per kind, with the bar of the tickets closed in the last 30 days.
 *
 * Every number sets the board's kind. The fold is kept in the browser, per project.
 */
import { useState } from 'react'

import { useLanguage } from '../../../i18n/language'
import { KINDS } from '../lib/board'
import { readSaved, save } from '../../../lib/storage'
import { useProject } from '../../../lib/ProjectContext'
import { toneClass } from '../../../lib/tone'
import type { KindMonitor, TicketKind } from '../../../lib/types'
import { DataTable } from '../../../components/DataTable'
import { Icon } from '../../../components/Icon'
import { KIND_ICON, TAB_LABEL } from '../../../components/KindMark'

/**
 * The tickets closed in the last 30 days: a piece of the bar per close reason, and their counts under it.
 *
 * Each reason is in its lookup's tone, "unclassified" faint.
 */
function ClosedBar({ closed: counts }: { closed: Record<string, number> }) {
  const { label, nameOf } = useProject()
  const { t } = useLanguage()
  const closed = Object.entries(counts)
  const total = closed.reduce((n, [, c]) => n + c, 0)
  if (!total) return <span className="muted small">{t('monitor.nothingYet')}</span>
  const name = (code: string) => (code === 'unclassified' ? t('monitor.unclassified') : nameOf(label('close_reasons', code)) ?? code)
  const segment = (code: string) => (code === 'unclassified' ? 'unclassified' : toneClass(label('close_reasons', code)?.tone))
  return (
    <>
      <div className="board-closed-bar">{closed.map(([code, n]) => <span key={code} className={segment(code)} style={{ width: `${(n * 100) / total}%` }} />)}</div>
      <div className="small muted">{closed.map(([code, n]) => `${n} ${name(code)}`).join(' · ')}</div>
    </>
  )
}

/** Return the key under which a browser remembers whether a project's monitor is open. */
const foldKey = (slug: string) => `monitor.${slug}`

/**
 * Draw the monitor.
 *
 * @param onKind - a number was followed: the board takes this kind.
 */
export function Monitor({ monitor, onKind }: { monitor: Record<string, KindMonitor>; onKind: (kind: TicketKind) => void }) {
  const { slug } = useProject()
  const { t, tn } = useLanguage()
  const [open, setOpen] = useState(() => readSaved(foldKey(slug)) === '1')
  const sum = (pick: (m: KindMonitor) => number) => KINDS.reduce((n, k) => n + pick(monitor[k]), 0)
  const num = (k: TicketKind, n: number, tone = '') => (
    <button type="button" className={`board-num ${n === 0 ? 'zero' : n && tone ? `tone-text ${tone}` : ''}`} onClick={() => onKind(k)}>{n}</button>
  )
  const toggle = () => {
    save(foldKey(slug), open ? '0' : '1')
    setOpen(!open)
  }
  return (
    <section className="board-monitor" aria-label={t('monitor.title')}>
      <button type="button" className="board-monitor-head" aria-expanded={open} onClick={toggle}>
        <Icon name="ti-chart-dots" /><b>{t('monitor.title')}</b>
        <span className="board-monitor-sum">{t('tickets.monitor.line', {
          open: sum((m) => m.open), urgent: sum((m) => m.urgent), stale: sum((m) => m.stale), reopened: sum((m) => m.reopened),
          closed: sum((m) => Object.values(m.closed).reduce((n, c) => n + c, 0)),
        }).split(/(\d+)/).map((part, i) => (i % 2 ? <b key={i}>{part}</b> : part))}</span>
        <span className="grow" /><Icon name={open ? 'ti-chevron-up' : 'ti-chevron-down'} />
      </button>
      {open && (
        <>
          <DataTable className="board-monitor-table" rows={[...KINDS]} rowKey={(k) => k} columns={[
            { key: 'kind', header: '', kind: 'fit', cell: (k) => <button type="button" className="board-kind-link" onClick={() => onKind(k)}><Icon name={KIND_ICON[k]} />{t(TAB_LABEL[k])}</button> },
            { key: 'open', header: t('monitor.open'), kind: 'num', cell: (k) => <>{num(k, monitor[k].open)}{monitor[k].urgent > 0 && <> <span className="badge t-danger">{t('tickets.urgent', { n: monitor[k].urgent })}</span></>}</> },
            { key: 'stale', header: t('monitor.stale'), kind: 'num', cell: (k) => <>{num(k, monitor[k].stale, 't-warning')}
              {monitor[k].stale_oldest && <span className="small muted"> {t('monitor.oldest', { code: monitor[k].stale_oldest.code, age: tn('count.days', monitor[k].stale_oldest.n) })}</span>}</> },
            { key: 'reopened', header: t('monitor.reopened'), kind: 'num', cell: (k) => <>{num(k, monitor[k].reopened, 't-danger')}
              {monitor[k].reopened_top && <span className="small muted"> {monitor[k].reopened_top.code} ×{monitor[k].reopened_top.n}</span>}</> },
            { key: 'fix', header: t('monitor.fixTime'), kind: 'num', cell: (k) => <b>{monitor[k].fix_days === null ? '—' : t('monitor.fixDays', { n: monitor[k].fix_days.toFixed(1) })}</b> },
            { key: 'closed', header: t('monitor.closed'), kind: 'progress', cell: (k) => <ClosedBar closed={monitor[k].closed} /> },
          ]} />
          <p className="small muted board-monitor-more">{t('monitor.more')}</p>
        </>
      )}
    </section>
  )
}
