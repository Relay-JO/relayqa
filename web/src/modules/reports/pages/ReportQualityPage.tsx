/** The project and its quality (design-system.md § 9.4): one sentence, four tiles, the results of each round, three lists. */
import { useState, type ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'

import { CheckCode } from '../../../components/CheckCode'
import { Hint } from '../../../components/Hint'
import { Icon } from '../../../components/Icon'
import { TicketLink } from '../../../components/KindMark'
import { OpenLink } from '../../../components/OpenLink'
import { PagedTable } from '../../../components/PagedTable'
import { Tabs } from '../../../components/Tabs'
import { ChartLegend, StackBars } from '../components/ReportCharts'
import { PlaceFilters, ReportFilter, ReportsFrame } from '../components/ReportsFrame'
import { ReportTile } from '../components/ReportTile'
import { useLanguage } from '../../../i18n/language'
import { numberOf, pathOf } from '../../../lib/pages'
import { ROOT_SIZES, type Paging } from '../../../lib/paging'
import { useProject } from '../../../lib/ProjectContext'
import { ROUND_COUNTS, roundBefore } from '../lib/reports'
import type { QualityReport, QualityRound } from '../../../lib/types'
import { useReport } from '../lib/useReport'
import { useHere } from '../../../lib/wayBack'

/** The report's lists, in their order. */
const LISTS = ['rounds', 'regressions', 'after'] as const
/** One of the report's lists. */
type QualityList = typeof LISTS[number]

/** The parts of a round's bar, bottom up, with the tokens they are drawn in (design-system.md § 9.4). */
const PARTS = [
  { key: 'passed', colour: 'var(--success)', label: 'reports.legend.pass' },
  { key: 'noted', colour: 'var(--warning)', label: 'reports.legend.note' },
  { key: 'failed', colour: 'var(--danger)', label: 'reports.legend.fail' },
  { key: 'blocked', colour: 'var(--purple)', label: 'reports.legend.blocked' },
  { key: 'not_checked', colour: 'var(--border-light)', label: 'reports.legend.none' },
] as const

/** Read the report with the filters in the address, and draw it in the reports' frame. */
export function ReportQualityPage() {
  const { t, tn } = useLanguage()
  const [query] = useSearchParams()
  // a count the report does not offer reads as the default, as an unknown tab does
  const rounds = ROUND_COUNTS.find((n) => n === numberOf(query.get('rounds'))) ?? ROUND_COUNTS[0]
  const picked = { release_id: numberOf(query.get('release')), environment_id: numberOf(query.get('environment')), rounds }
  const { data, error, file } = useReport('GET /api/p/{slug}/reports/quality', 'quality', picked)
  const filters = (
    <>
      <PlaceFilters choices={data?.choices} />
      <ReportFilter name={t('reports.rounds')} param="rounds" fallback="8"
        choices={ROUND_COUNTS.map((n) => ({ value: String(n), label: tn('reports.lastRounds', n) }))} />
    </>
  )
  // the report says too little before 3 closed rounds: no body and no file
  const enough = data && data.rounds.length >= 3
  return (
    <ReportsFrame filters={filters} file={enough ? file : undefined}>
      {error && <div className="error-box">{error}</div>}
      {data && (enough ? <QualityBody report={data} /> : <TooFew count={data.rounds.length} />)}
    </ReportsFrame>
  )
}

/** The line drawn in place of the report while fewer than 3 rounds are closed. */
function TooFew({ count }: { count: number }) {
  const { t, tn } = useLanguage()
  return (
    <div className="report-empty">
      <Icon name="ti-chart-line" />
      <b>{t('reports.quality.fewTitle', { n: tn('count.rounds', count) })}</b>
      <span>{t('reports.quality.fewLine')}</span>
    </div>
  )
}

/** Return the sentence's form: against the round before on the same environment, or `noRate` with none to compare. */
function formOf(last: QualityRound, before: QualityRound | undefined): 'up' | 'down' | 'same' | 'noRate' {
  if (!before || last.pass_rate === null || before.pass_rate === null) return 'noRate'
  if (last.pass_rate > before.pass_rate) return 'up'
  return last.pass_rate < before.pass_rate ? 'down' : 'same'
}

/** Return the list in the address (`rounds` when none or unknown) and the way to change it. */
function useQualityList(): [QualityList, (list: QualityList) => void] {
  const [params, setParams] = useSearchParams()
  const asked = params.get('list')
  const list = LISTS.find((l) => l === asked) ?? 'rounds'
  return [list, (next) => setParams((p) => { p.set('list', next); return p }, { replace: true })]
}

/** The sentence, the tiles, the chart and the lists, once there are rounds enough. */
function QualityBody({ report }: { report: QualityReport }) {
  const { t, tn } = useLanguage()
  const rounds = report.rounds
  const last = rounds[rounds.length - 1]
  const before = roundBefore(rounds)
  const diff = before && last.pass_rate !== null && before.pass_rate !== null ? last.pass_rate - before.pass_rate : 0
  const form = formOf(last, before)
  return (
    <>
      <p className="report-answer">{t(`reports.quality.answer.${form}`, { rate: last.pass_rate ?? 0, regressions: last.regressions })}</p>
      <div className="report-tiles">
        <ReportTile label={t('reports.quality.tile.rate')} value={last.pass_rate === null ? '—' : `${last.pass_rate}%`}>
          {diff > 0 ? tn('reports.quality.tile.higher', diff) : diff < 0 ? tn('reports.quality.tile.lower', -diff) : null}
        </ReportTile>
        <ReportTile label={t('reports.quality.tile.regressions')} value={last.regressions} tone="danger">
          {before && t('reports.quality.tile.was', { n: before.regressions })}
        </ReportTile>
        <ReportTile label={t('reports.quality.tile.tickets')} value={last.opened_tickets} tone="info">
          {before && t('reports.quality.tile.was', { n: before.opened_tickets })}
        </ReportTile>
        <ReportTile label={t('reports.quality.tile.after')} value={report.found_after_release_total}>
          {report.found_after_release_approximate > 0
            && <Approximate label={t('reports.approximateCount', { n: report.found_after_release_approximate })} />}
        </ReportTile>
      </div>
      <RoundsChart rounds={rounds} />
      <QualityLists report={report} />
    </>
  )
}

/** The tag of an approximate row, or of the tile with how many of its count are approximate; its reason in the tooltip. */
function Approximate({ label }: { label?: string }) {
  const { t } = useLanguage()
  return <Hint text={t('reports.approximateHint')}><span className="report-tag">{label ?? t('reports.approximate')}</span></Hint>
}

/** The results of each round, oldest first, every label printed. */
function RoundsChart({ rounds }: { rounds: QualityRound[] }) {
  const { t, tn } = useLanguage()
  const legend = PARTS.map((p) => ({ label: t(p.label), colour: p.colour }))
  return (
    <section className="report-card report-section">
      <div className="ch"><h3>{t('reports.quality.chart')}</h3><small>{tn('reports.lastRounds', rounds.length)}</small></div>
      <StackBars height={230} bars={rounds.map((r) => ({
        key: r.id,
        parts: PARTS.map((p) => ({ value: r[p.key], colour: p.colour })),
        label: [
          t('reports.roundAxis', { n: r.number }),
          <bdi key="environment">{r.environment ?? t('reports.noEnvironment')}</bdi>,
          r.release ? t('reports.releaseAxis', { name: r.release }) : t('reports.noRelease'),
        ],
        description: [t('reports.roundAxis', { n: r.number }), r.environment ?? t('reports.noEnvironment'),
          ...PARTS.map((p, i) => `${legend[i].label} ${r[p.key]}`)].join(' · '),
      }))} />
      <ChartLegend legend={legend} />
    </section>
  )
}

/** The three lists under the chart, one shown at a time, kept in the address. */
function QualityLists({ report }: { report: QualityReport }) {
  const { t, tn } = useLanguage()
  const { slug } = useProject()
  const here = useHere({ key: 'reports.quality' }, 'ti-chart-line')
  const [list, setList] = useQualityList()
  const [paging, setPaging] = useState<Paging>({ page: 0, per: ROOT_SIZES[0] })
  const last = report.rounds[report.rounds.length - 1]
  const none = t('report.nothing')
  /** A muted line under a list the server cut at its first rows. */
  const firstOf = (shown: number, total: number) => total > shown && <p className="muted small">{t('reports.firstOf', { shown, n: total })}</p>
  const lists: { list: QualityList; icon: string; label: string; count: number; body: ReactNode }[] = [
    { list: 'rounds', icon: 'ti-history', label: t('reports.quality.list.rounds'), count: report.rounds.length,
      body: (
        <PagedTable rows={[...report.rounds].reverse()} rowKey={(r) => r.id} paging={paging} onPaging={setPaging} empty={none} columns={[
          { key: 'round', header: t('reports.col.round'), kind: 'auto',
            cell: (r) => <OpenLink className="row-link" to={pathOf('roundReport', { slug, id: r.id })} here={here}>{t('reports.roundAxis', { n: r.number })}</OpenLink> },
          { key: 'release', header: t('reports.release'), kind: 'auto', cell: (r) => r.release ? <bdi>{r.release}</bdi> : '—' },
          { key: 'environment', header: t('reports.environment'), kind: 'auto', cell: (r) => r.environment ? <bdi>{r.environment}</bdi> : '—' },
          { key: 'rate', header: t('reports.col.passRate'), kind: 'num', cell: (r) => r.pass_rate === null ? '—' : `${r.pass_rate}%` },
          { key: 'failed', header: t('reports.col.failed'), kind: 'num', cell: (r) => r.failed },
          { key: 'blocked', header: t('reports.col.blocked'), kind: 'num', cell: (r) => r.blocked },
          { key: 'tickets', header: t('reports.col.tickets'), kind: 'num', cell: (r) => r.opened_tickets },
          { key: 'regressions', header: t('reports.col.regressions'), kind: 'num', cell: (r) => r.regressions },
          { key: 'days', header: t('reports.col.days'), kind: 'auto', cell: (r) => tn('count.days', r.days) },
        ]} />
      ) },
    { list: 'regressions', icon: 'ti-trending-down', label: t('reports.quality.list.regressions'), count: last.regressions,
      body: (
        <>
          <PagedTable rows={report.regressions} rowKey={(r) => r.code} paging={paging} onPaging={setPaging} empty={none} columns={[
            { key: 'code', header: t('rounds.col.check'), kind: 'code', cell: (r) => <CheckCode code={r.code} here={here} /> },
            { key: 'detail', header: t('report.col.detail'), kind: 'text', cell: (r) => <bdi>{r.element}</bdi>, hover: (r) => r.element },
            { key: 'section', header: t('reports.col.section'), kind: 'auto', cell: (r) => r.section && <bdi>{r.section}</bdi> },
            { key: 'round', header: t('reports.col.round'), kind: 'auto', cell: (r) => t('reports.roundAxis', { n: r.round_number }) },
            { key: 'environment', header: t('reports.environment'), kind: 'auto', cell: (r) => r.environment ? <bdi>{r.environment}</bdi> : '—' },
          ]} />
          {firstOf(report.regressions.length, last.regressions)}
        </>
      ) },
    { list: 'after', icon: 'ti-bug', label: t('reports.quality.list.after'), count: report.found_after_release_total,
      body: (
        <>
          <PagedTable rows={report.found_after_release} rowKey={(r) => r.code} paging={paging} onPaging={setPaging} empty={none} columns={[
            { key: 'ticket', header: t('nav.tickets'), kind: 'code', cell: (r) => <TicketLink code={r.code} kind={r.kind} here={here} /> },
            { key: 'title', header: t('reports.col.title'), kind: 'text', cell: (r) => <bdi>{r.title}</bdi>, hover: (r) => r.title },
            { key: 'section', header: t('reports.col.section'), kind: 'auto', cell: (r) => r.section && <bdi>{r.section}</bdi> },
            { key: 'release', header: t('reports.release'), kind: 'auto', cell: (r) => <bdi>{r.release}</bdi> },
            { key: 'after', header: t('reports.col.after'), kind: 'auto',
              cell: (r) => <>{tn('reports.quality.daysAfter', r.days_after)}{r.approximate && <> <Approximate /></>}</> },
          ]} />
          {firstOf(report.found_after_release.length, report.found_after_release_total)}
        </>
      ) },
  ]
  const current = lists.find((l) => l.list === list)!
  return (
    <Tabs label={t('reports.quality')} className="task-tabs report-tabs" panelClassName="report-panel" chosen={list}
      onPick={(next) => { setList(next); setPaging({ page: 0, per: paging.per }) }}
      items={lists.map((l) => ({ id: l.list, content: <><Icon name={l.icon} />{l.label}<b>{l.count}</b></> }))}>
      {current.body}
    </Tabs>
  )
}
