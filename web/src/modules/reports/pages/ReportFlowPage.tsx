/** The tickets' flow (design-system.md § 9.4): six cards on where tickets wait, how long they take and how often a fix comes back. */
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'

import { Badge, StatusBadge } from '../../../components/Badge'
import { Icon } from '../../../components/Icon'
import { TicketLink } from '../../../components/KindMark'
import { PagedTable } from '../../../components/PagedTable'
import { HBar, LineChart, PairBars, Share } from '../components/ReportCharts'
import { PeriodFilter, PlaceFilters, ReportsFrame, usePeriod } from '../components/ReportsFrame'
import { useLanguage } from '../../../i18n/language'
import { fmtDay } from '../../../lib/format'
import { ROOT_SIZES, type Paging } from '../../../lib/paging'
import { toneColour } from '../../../lib/tone'
import { numberOf } from '../../../lib/pages'
import { useProject } from '../../../lib/ProjectContext'
import type { FlowReport } from '../../../lib/types'
import { useReport } from '../lib/useReport'
import { useHere } from '../../../lib/wayBack'

/** A ticket's status; the report lists the open ones alone. */
type Status = FlowReport['statuses'][number]['status']

/** Read the report with the filters in the address, and draw it in the reports' frame. */
export function ReportFlowPage() {
  const [query] = useSearchParams()
  const picked = { release_id: numberOf(query.get('release')), environment_id: numberOf(query.get('environment')), days: usePeriod() }
  const { data, error, file } = useReport('GET /api/p/{slug}/reports/flow', 'flow', picked)
  const filters = (
    <>
      <PlaceFilters choices={data?.choices} />
      <PeriodFilter />
    </>
  )
  // the report says too little before a ticket closes in the period: no body and no file
  const enough = data && data.closed_count > 0
  return (
    <ReportsFrame filters={filters} file={enough ? file : undefined}>
      {error && <div className="error-box">{error}</div>}
      {data && (enough ? <FlowBody report={data} /> : <NoClose />)}
    </ReportsFrame>
  )
}

/** The line drawn in place of the report while no ticket closed in the period. */
function NoClose() {
  const { t } = useLanguage()
  return (
    <div className="report-empty">
      <Icon name="ti-arrows-exchange" />
      <b>{t('reports.flow.fewTitle')}</b>
      <span>{t('reports.flow.fewLine')}</span>
    </div>
  )
}

/** The six cards, once a ticket closed in the period. */
function FlowBody({ report }: { report: FlowReport }) {
  const { t, lang } = useLanguage()
  const { label, nameOf } = useProject()
  const weeks = report.weeks
  const labels = weeks.map((w, i) => (i === weeks.length - 1 ? t('reports.thisWeek') : fmtDay(w.start, lang)))
  const statusName = (code: Status) => nameOf(label('ticket_statuses', code)) ?? code
  const open = report.statuses.reduce((sum, s) => sum + s.open_now, 0)
  const longest = Math.max(...report.severities.map((s) => s.p90_days))
  const most = Math.max(...report.statuses.map((s) => s.open_now))
  return (
    <div className="report-grid">
      <section className="report-card">
        <div className="ch"><h3>{t('reports.flow.open')} <span className="big">{open}</span></h3><small>{t('reports.flow.openSub')}</small></div>
        <PairBars a={weeks.map((w) => w.opened)} b={weeks.map((w) => w.closed)} labels={labels}
          colourA="var(--text-faint)" colourB="var(--success)" nameA={t('reports.flow.opened')} nameB={t('reports.flow.closed')} />
      </section>
      <section className="report-card">
        <div className="ch">
          <h3>{t('reports.flow.back')} <span className="big tone-text t-danger">{report.came_back_percent === null ? '—' : `${report.came_back_percent}%`}</span></h3>
          <small>{t('reports.flow.backOf', { a: report.came_back, b: report.judged })}</small>
        </div>
        <LineChart values={weeks.map((w) => w.came_back_percent)} labels={labels} unit="%" />
      </section>
      <section className="report-card wide">
        <div className="ch"><h3>{t('reports.flow.time')}</h3><small>{t('reports.flow.timeSub')}</small></div>
        <Share parts={report.statuses.map((s) => ({ label: statusName(s.status), percent: s.share_percent, colour: toneColour(label('ticket_statuses', s.status)?.tone) }))} />
      </section>
      <section className="report-card">
        <div className="ch"><h3>{t('reports.flow.bySeverity')}</h3><small>{t('reports.flow.inDays')}</small></div>
        {report.severities.length === 0
          ? <p className="muted small">{t('reports.flow.noFix')}</p>
          : report.severities.map((s) => (
            <HBar key={s.severity} label={nameOf(label('severities', s.severity))} value={s.p90_days} most={longest}
              shown={`${s.median_days} · ${s.p90_days}`} />
          ))}
      </section>
      <section className="report-card">
        <div className="ch"><h3>{t('reports.flow.openNow')}</h3></div>
        {report.statuses.map((s) => <HBar key={s.status} label={statusName(s.status)} value={s.open_now} most={most} shown={s.open_now} />)}
      </section>
      <section className="report-card wide">
        <div className="ch"><h3>{t('reports.flow.oldest')}</h3></div>
        <Oldest report={report} />
      </section>
    </div>
  )
}

/** The oldest open tickets, paged past 10. */
function Oldest({ report }: { report: FlowReport }) {
  const { t, tn } = useLanguage()
  const here = useHere({ key: 'reports.flow' }, 'ti-arrows-exchange')
  const [paging, setPaging] = useState<Paging>({ page: 0, per: ROOT_SIZES[0] })
  return (
    <PagedTable rows={report.oldest} rowKey={(r) => r.code} paging={paging} onPaging={setPaging} empty={t('report.nothing')} columns={[
      { key: 'ticket', header: t('nav.tickets'), kind: 'code', cell: (r) => <TicketLink code={r.code} kind={r.kind} here={here} /> },
      { key: 'title', header: t('reports.col.title'), kind: 'text', cell: (r) => <bdi>{r.title}</bdi>, hover: (r) => r.title },
      { key: 'status', header: t('report.col.status'), kind: 'auto', cell: (r) => <StatusBadge status={r.status} /> },
      { key: 'severity', header: t('filters.severity'), kind: 'auto', cell: (r) => <Badge kind="severities" code={r.severity} /> },
      { key: 'age', header: t('reports.col.age'), kind: 'auto', cell: (r) => tn('count.days', r.age_days) },
    ]} />
  )
}
