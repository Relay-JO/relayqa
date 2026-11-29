/** The checks' stability (design-system.md § 9.4): seven pattern tiles, the matrix of the last 5 results, and two lists under it. */
import { useState, type CSSProperties } from 'react'
import { useSearchParams } from 'react-router-dom'

import { CheckCode } from '../../../components/CheckCode'
import { DataTable } from '../../../components/DataTable'
import { Hint } from '../../../components/Hint'
import { Icon } from '../../../components/Icon'
import { PagedTable } from '../../../components/PagedTable'
import { Pager } from '../../../components/Pager'
import { ChartLegend, HBar } from '../components/ReportCharts'
import { PlaceFilters, ReportsFrame } from '../components/ReportsFrame'
import type { MessageKey } from '../../../i18n/en'
import { useLanguage } from '../../../i18n/language'
import { fmtDay } from '../../../lib/format'
import { pageOf, ROOT_SIZES, type Paging } from '../../../lib/paging'
import { numberOf } from '../../../lib/pages'
import { useProject } from '../../../lib/ProjectContext'
import type { StabilityReport } from '../../../lib/types'
import { useReport } from '../lib/useReport'
import { useHere } from '../../../lib/wayBack'

/** A pattern a check shows, from the wire. */
type Pattern = StabilityReport['checks'][number]['pattern']
/** A cell's result, from the wire; null for a round with none. */
type Outcome = StabilityReport['checks'][number]['strips'][number]['cells'][number]

/** The patterns gravest first, as the server orders them, each with its tone (design-system.md § 9.4). */
const PATTERNS: readonly { pattern: Pattern; tone: string }[] = [
  { pattern: 'fix_did_not_hold', tone: 't-danger' },
  { pattern: 'broke_after_stable', tone: 't-danger' },
  { pattern: 'chronic_failure', tone: 't-warning' },
  { pattern: 'swing', tone: 't-warning' },
  { pattern: 'differs_by_environment', tone: 't-info' },
  { pattern: 'conflict_in_round', tone: 't-info' },
  { pattern: 'unclear_again', tone: 't-neutral' },
]

/** A result's colour in a cell (design-system.md § 9.4); a round with no result takes the "not checked" colour. */
const CELL_COLOURS: Record<NonNullable<Outcome>, string> = {
  pass: 'var(--success)',
  note: 'var(--warning)',
  fail: 'var(--danger)',
  blocked: 'var(--purple)',
  unclear: 'var(--info)',
  na: 'var(--text-faint)',
}
/** The colour of a round with no result for the check. */
const NO_RESULT = 'var(--border-light)'

/** The legend under the matrix: the six colours of design-system.md § 2.4. */
const LEGEND: readonly { colour: string; label: MessageKey }[] = [
  { colour: CELL_COLOURS.pass, label: 'reports.legend.pass' },
  { colour: CELL_COLOURS.note, label: 'reports.legend.note' },
  { colour: CELL_COLOURS.fail, label: 'reports.legend.fail' },
  { colour: CELL_COLOURS.blocked, label: 'reports.legend.blocked' },
  { colour: CELL_COLOURS.unclear, label: 'reports.legend.unclear' },
  { colour: NO_RESULT, label: 'reports.legend.none' },
]

/** The five columns by position, oldest at the start side: no round number, since each environment has its own. */
const COLUMNS: readonly MessageKey[] = [
  'reports.stability.before4', 'reports.stability.before3', 'reports.stability.before2', 'reports.stability.before1',
  'reports.stability.latest',
]

/** Return the picked pattern in the address, or null for none and for anything else. */
function patternOf(value: string | null): Pattern | null {
  return PATTERNS.find((p) => p.pattern === value)?.pattern ?? null
}

/** A page of the matrix, with the request it belongs to: a new filter or pattern starts again on the first page. */
interface MatrixPaging extends Paging { asked: string }

/** Read the report with the filters and the pattern in the address and a page of checks, and draw it in the reports' frame. */
export function ReportStabilityPage() {
  const [query] = useSearchParams()
  const releaseId = numberOf(query.get('release'))
  const environmentId = numberOf(query.get('environment'))
  const pattern = patternOf(query.get('pattern'))
  const asked = `${releaseId}/${environmentId}/${pattern}`
  const [kept, setPaging] = useState<MatrixPaging>({ asked, page: 0, per: ROOT_SIZES[0] })
  const paging = kept.asked === asked ? kept : { ...kept, asked, page: 0 }
  // a new filter or pattern starts again on the first page, and stays there when the one before comes back
  if (paging !== kept) setPaging(paging)
  const { data, error, file } = useReport('GET /api/p/{slug}/reports/stability', 'stability',
    { release_id: releaseId, environment_id: environmentId, pattern: pattern ?? undefined },
    { offset: paging.page * paging.per, limit: paging.per })
  // a page past the end (its checks left the list since the pager was drawn) goes to the last one there is
  const last = data ? Math.max(0, Math.ceil(data.total / paging.per) - 1) : 0
  if (paging.page > last) setPaging({ ...paging, page: last })
  const shown = data && (data.enough || releaseId !== undefined)
  return (
    <ReportsFrame filters={<PlaceFilters choices={data?.choices} />} file={shown ? file : undefined}>
      {error && <div className="error-box">{error}</div>}
      {/* a release passes in few rounds: its patterns show however many, with the count above them */}
      {data && (shown
        ? <StabilityBody report={data} picked={pattern} paging={paging} onPaging={(next) => setPaging({ ...next, asked })} />
        : <TooFew count={data.closed_rounds} />)}
    </ReportsFrame>
  )
}

/** The line drawn in place of the report while no environment has 5 closed rounds. */
function TooFew({ count }: { count: number }) {
  const { t, tn } = useLanguage()
  return (
    <div className="report-empty">
      <Icon name="ti-activity" />
      <b>{t('reports.stability.fewTitle', { n: tn('count.rounds', count) })}</b>
      <span>{t('reports.stability.fewLine')}</span>
    </div>
  )
}

/** The tiles, the page of the matrix the server sent, and the two lists, once an environment has 5 closed rounds. */
function StabilityBody({ report, picked, paging, onPaging }: {
  report: StabilityReport; picked: Pattern | null; paging: Paging; onPaging: (paging: Paging) => void
}) {
  const { t, tn } = useLanguage()
  const [query, setQuery] = useSearchParams()
  const pick = (pattern: Pattern) => {
    const next = new URLSearchParams(query)
    if (pattern === picked) next.delete('pattern')
    else next.set('pattern', pattern)
    setQuery(next, { replace: true })
  }
  return (
    <div className="report-grid">
      {!report.enough && (
        <p className="muted small wide">{t('reports.stability.fewInRelease', { n: tn('count.rounds', report.closed_rounds) })}</p>
      )}
      <div className="report-patterns wide">
        {PATTERNS.map(({ pattern, tone }) => (
          <button key={pattern} type="button" className={`report-pat${pattern === picked ? ' on' : ''}`} aria-pressed={pattern === picked}
            onClick={() => pick(pattern)}>
            <b className={`tone-text ${tone}`}>{report.counts[pattern] ?? 0}</b>
            <span>{t(`reports.pattern.${pattern}`)}</span>
          </button>
        ))}
      </div>
      <section className="report-card wide">
        <div className="ch"><h3>{t('reports.stability.matrix')}</h3><small>{t('reports.stability.gravestFirst')}</small></div>
        {report.total === 0 ? <p className="muted small">{t('report.nothing')}</p> : (
          <>
            <Matrix rows={report.checks} />
            <ChartLegend legend={LEGEND.map((l) => ({ label: t(l.label), colour: l.colour }))} />
            <Pager total={report.total} paging={paging} sizes={ROOT_SIZES} onChange={onPaging} />
          </>
        )}
      </section>
      <section className="report-card">
        <div className="ch"><h3>{t('reports.stability.upkeep')}</h3><small>{t('reports.stability.upkeepSub')}</small></div>
        <Upkeep report={report} />
      </section>
      <section className="report-card">
        <div className="ch">
          <h3>{t('reports.stability.untaken')} <span className="big">{report.untaken_total}</span></h3>
          <small>{t('reports.stability.untakenSub')}</small>
        </div>
        <Untaken report={report} />
      </section>
    </div>
  )
}

/** A line of the matrix: one check on one environment; the check's code and pattern on its first line alone. */
interface MatrixLine { check: StabilityReport['checks'][number]; strip: StabilityReport['checks'][number]['strips'][number]; first: boolean }

/** The page of checks the server sent, each with a line an environment: paged by check, so a page never splits a check's lines (design-system.md § 9.4). */
function Matrix({ rows }: { rows: StabilityReport['checks'] }) {
  const { t } = useLanguage()
  const { label, nameOf } = useProject()
  const here = useHere({ key: 'reports.stability' }, 'ti-activity')
  const lines: MatrixLine[] = rows.flatMap((check) => check.strips.map((strip, i) => ({ check, strip, first: i === 0 })))
  const nameOfCell = (cell: Outcome) => (cell ? nameOf(label('results', cell)) ?? cell : t('reports.legend.none'))
  return (
    <DataTable rows={lines} className="report-matrix" rowKey={(l) => `${l.check.code}-${l.strip.environment}`} columns={[
      { key: 'check', header: t('rounds.col.check'), kind: 'code', cell: (l) => l.first && <CheckCode code={l.check.code} here={here} /> },
      { key: 'environment', header: t('reports.environment'), kind: 'auto', cell: (l) => <bdi>{l.strip.environment ?? t('reports.noEnvironment')}</bdi> },
      ...COLUMNS.map((key, j) => ({
        key, header: t(key), kind: 'fit' as const, cell: (l: MatrixLine) => (
          <Hint text={nameOfCell(l.strip.cells[j])}>
            <span className="report-cell" style={{ '--part': colourOf(l.strip.cells[j]) } as CSSProperties} />
          </Hint>
        ),
      })),
      { key: 'pattern', header: t('reports.stability.pattern'), kind: 'auto', cell: (l) => l.first && <PatternBadge pattern={l.check.pattern} /> },
    ]} />
  )
}

/** Return a cell's colour: its result's, or "not checked" for a round with none. */
function colourOf(cell: Outcome): string {
  return cell ? CELL_COLOURS[cell] : NO_RESULT
}

/** A pattern's name in its tone. */
function PatternBadge({ pattern }: { pattern: Pattern }) {
  const { t } = useLanguage()
  const tone = PATTERNS.find((p) => p.pattern === pattern)?.tone
  return <span className={`badge ${tone}`}>{t(`reports.pattern.${pattern}`)}</span>
}

/** The checks whose text changed most, a bar each, paged past 10. */
function Upkeep({ report }: { report: StabilityReport }) {
  const { t, tn } = useLanguage()
  const { label, nameOf } = useProject()
  const here = useHere({ key: 'reports.stability' }, 'ti-activity')
  const [paging, setPaging] = useState<Paging>({ page: 0, per: ROOT_SIZES[0] })
  if (report.upkeep.length === 0) return <p className="muted small">{t('report.nothing')}</p>
  const { from, to } = pageOf(report.upkeep.length, paging)
  const most = Math.max(...report.upkeep.map((u) => u.versions))
  return (
    <>
      {report.upkeep.slice(from, to).map((u) => (
        <HBar key={u.code} value={u.versions} most={most} shown={tn('reports.stability.versions', u.versions)} label={
          <><CheckCode code={u.code} here={here} />{u.reason && <small className="muted"> {nameOf(label('change_reasons', u.reason))}</small>}</>
        } />
      ))}
      <Pager total={report.upkeep.length} paging={paging} sizes={ROOT_SIZES} onChange={setPaging} />
    </>
  )
}

/** The checks no round took in 120 days, the first 50, paged past 10. */
function Untaken({ report }: { report: StabilityReport }) {
  const { t, lang } = useLanguage()
  const here = useHere({ key: 'reports.stability' }, 'ti-activity')
  const [paging, setPaging] = useState<Paging>({ page: 0, per: ROOT_SIZES[0] })
  return (
    <PagedTable rows={report.untaken} rowKey={(r) => r.code} paging={paging} onPaging={setPaging} empty={t('report.nothing')} columns={[
      { key: 'code', header: t('rounds.col.check'), kind: 'code', cell: (r) => <CheckCode code={r.code} here={here} /> },
      { key: 'detail', header: t('report.col.detail'), kind: 'text', cell: (r) => <bdi>{r.element}</bdi>, hover: (r) => r.element },
      { key: 'last', header: t('reports.stability.lastResult'), kind: 'auto',
        cell: (r) => (r.last_tested_at ? fmtDay(r.last_tested_at, lang) : t('reports.stability.never')) },
    ]} />
  )
}
