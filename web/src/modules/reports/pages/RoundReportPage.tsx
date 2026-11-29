/**
 * A round's report: what it found, as docs/design-system.md § 9.4 draw it, on a page of the full width.
 *
 * The head with "Compare", four tiles, and six tabs: the failed and the blocked checks (a ticket shows once, on its
 * row), the tickets opened that no row shows, fixed and regressions against the round before on the same environment,
 * the partial checks, and who recorded how many. One tab shows at a time, kept in the address, its list paged. The page
 * only reads; the server gathers it all in one call. The way back leads to the page it was opened from, and to the
 * round's card on the releases' page when it was opened by an address.
 */
import { Fragment, useState, type ReactNode } from 'react'
import { useLocation, useParams, useSearchParams } from 'react-router-dom'

import { BackLink } from '../../../components/BackLink'
import { Badge, StatusBadge } from '../../../components/Badge'
import { CheckCode } from '../../../components/CheckCode'
import { type Column } from '../../../components/DataTable'
import { Hint } from '../../../components/Hint'
import { Icon } from '../../../components/Icon'
import { TicketLink } from '../../../components/KindMark'
import { UnderOwner } from '../../../components/UnderOwner'
import { Who } from '../../../components/Who'
import { Empty } from '../../../components/Layout'
import { OpenLink } from '../../../components/OpenLink'
import { PagedTable } from '../../../components/PagedTable'
import { ProgressBar } from '../../../components/ProgressBar'
import { Tabs } from '../../../components/Tabs'
import { ReportTile } from '../components/ReportTile'
import { useLanguage } from '../../../i18n/language'
import { fmtDate, fmtShort } from '../../../lib/format'
import { pathOf } from '../../../lib/pages'
import { CHANGES } from '../../../lib/roundChanges'
import { ROOT_SIZES, type Paging } from '../../../lib/paging'
import { useProject } from '../../../lib/ProjectContext'
import type { ReportRow, RoundReport } from '../../../lib/types'
import { useLoad } from '../../../lib/useLoad'
import { useHere, useWayBack, type Origin } from '../../../lib/wayBack'

/** The columns of the failed table and of the blocked one; the language column is drawn only when the project has languages. */
function useRowColumns(rows: ReportRow[], blocked: boolean, here: () => Origin): Column<ReportRow>[] {
  const { t, lang } = useLanguage()
  const { slug } = useProject()
  const languages = rows.some((r) => r.product_language !== null)
  return [
    { key: 'code', header: t('rounds.col.check'), kind: 'code', cell: (r) => <CheckCode code={r.code} here={here} /> },
    {
      // the element with its note whole under it (a wrap cell is read whole), and a lifted block's line
      key: 'detail', header: t('report.col.detail'), kind: 'wrap',
      cell: (r) => (
        <>
          <bdi>{r.element}</bdi>
          {r.block_lifted && r.blocked_by && <div className="report-note">{t('report.lifted', { code: r.blocked_by })}</div>}
          {/* the block follows the tool's language, so a note typed in the other language aligns with the element; the text stays isolated */}
          {r.note && <div className="report-note"><bdi>{r.note}</bdi></div>}
        </>
      ),
    },
    ...(languages ? [{ key: 'language', header: t('report.col.language'), kind: 'auto' as const, cell: (r: ReportRow) => <bdi>{r.product_language}</bdi> }] : []),
    {
      key: 'result', header: t('check.result'), kind: 'badge',
      cell: (r) => (
        <>
          <Badge kind="results" code={r.result} />
          {r.severity && <> <Badge kind="severities" code={r.severity} /></>}
          {r.block_lifted && <Hint text={t('node.blockLiftedTitle')}><span className="badge t-purple dashed ms"><Icon name="ti-lock-open" />{t('node.blockLifted')}</span></Hint>}
        </>
      ),
    },
    blocked
      // the ticket that blocks a blocked check, unless its block lifted
      ? {
        key: 'ticket', header: t('report.col.ticket'), kind: 'auto' as const,
        cell: (r: ReportRow) => r.blocked_by && !r.block_lifted && (
          <span className="report-ticket"><OpenLink className="code" to={pathOf('ticket', { slug, code: r.blocked_by })} here={here}>{r.blocked_by}</OpenLink></span>
        ),
      }
      : {
        key: 'ticket', header: t('nav.tickets'), kind: 'auto' as const,
        cell: (r: ReportRow) => (r.tickets.length === 0 ? <span className="muted">{t('report.noTicket')}</span>
          : r.tickets.map((i) => <span key={i.code} className="report-ticket"><TicketLink code={i.code} kind={i.kind} here={here} /> <StatusBadge status={i.status} reason={i.close_reason} /></span>)),
      },
    {
      key: 'by', header: t('report.col.recordedBy'), kind: 'auto',
      cell: (r) => <span className="report-by"><Who name={r.tested.by} kind={r.tested.agent ? 'agent' : 'human'} /> {fmtShort(r.tested.at, lang)}</span>,
    },
  ]
}

/** The round report page. */
export function RoundReportPage() {
  const { slug } = useProject()
  const { t } = useLanguage()
  const roundId = Number(useParams().id)
  const way = useWayBack({ to: pathOf('releases', { slug }, { card: `rnd:${roundId}` }), label: t('nav.releases'), icon: 'ti-package', scroll: 0 }, `rnd:${roundId}`)
  const { data: report, error } = useLoad('GET /api/p/{slug}/rounds/{round_id}/report', { path: { slug, round_id: roundId } })
  return (
    <div className="report-page round-report">
      <BackLink {...way} />
      {error && <div className="error-box">{error}</div>}
      {report && <ReportBody report={report} />}
    </div>
  )
}

/** The head, under the way back: the title, its line and "Compare". */
function ReportHead({ round, here }: { round: RoundReport['round']; here: () => Origin }) {
  const { t, lang } = useLanguage()
  const { slug } = useProject()
  // each part is isolated, so a name typed in the other language than the page's keeps its place in the line
  const parts = [
    ...round.title.split(' · '),
    // a build reads left to right in both languages: isolated inside its part, as the rounds' menu does
    round.build ? t('dashboard.build', { build: `⁦${round.build}⁩` }) : null,
    // the title holds the environment, and an unnamed round's title its release as well
    round.name && round.release ? t('rounds.releaseLine', { name: round.release.name }) : null,
    round.closed_at
      ? t('report.whenClosed', { from: fmtDate(round.started_at, lang), to: fmtDate(round.closed_at, lang) })
      : t('report.when', { from: fmtDate(round.started_at, lang) }),
  ].filter((part): part is string => part !== null)
  return (
    <div className="page-head">
      <div className="grow">
        <h1>{t('report.title', { number: round.number })}</h1>
        <p className="sub">{parts.map((part, i) => <Fragment key={i}>{i > 0 && ' · '}<bdi>{part}</bdi></Fragment>)}</p>
      </div>
      <OpenLink className="btn report-compare" to={pathOf('roundCompare', { slug }, { b: round.id })} here={here}>
        <Icon name="ti-arrows-left-right" />{t('report.compare')}
      </OpenLink>
    </div>
  )
}

/** The report's tabs, in their order (design-system.md § 9.4). */
const TABS = ['failed', 'blocked', 'tickets', 'changes', 'partial', 'testers'] as const
/** One of the report's tabs. */
type ReportTab = typeof TABS[number]

/** Return the tab in the address (`failed` when none or unknown) and the way to change it, which replaces the entry
 *  and keeps its state: the way back lives there. */
function useReportTab(): [ReportTab, (tab: ReportTab) => void] {
  const [params, setParams] = useSearchParams()
  const state = useLocation().state
  const asked = params.get('tab')
  const tab = TABS.find((t) => t === asked) ?? 'failed'
  return [tab, (next) => setParams((p) => { p.set('tab', next); return p }, { replace: true, state })]
}

/** The report's tiles, its tabs and the list of the tab chosen, once the report has loaded. */
function ReportBody({ report }: { report: RoundReport }) {
  const { t } = useLanguage()
  const { label } = useProject()
  const { round, previous } = report
  const here = useHere({ key: 'report.title', params: { number: round.number } }, 'ti-report')
  const lifted = report.blocked.filter((r) => r.block_lifted).length
  const openTickets = report.opened_tickets.filter((i) => label('ticket_statuses', i.status)?.is_open).length
  // a ticket shows once: on the row of its check, on a regression's row, or as the blocker of a row
  const shown = new Set([
    ...[...report.failed, ...report.blocked].flatMap((r) => [...r.tickets.map((i) => i.code), ...(r.blocked_by ? [r.blocked_by] : [])]),
    ...report.regressions.flatMap((r) => (r.ticket ? [r.ticket.code] : [])),
  ])
  const unshown = report.opened_tickets.filter((i) => !shown.has(i.code))
  const changes = [...report.regressions, ...report.fixed]
  const [tab, setTab] = useReportTab()
  const [paging, setPaging] = useState<Paging>({ page: 0, per: ROOT_SIZES[0] })
  const failedColumns = useRowColumns(report.failed, false, here)
  const blockedColumns = useRowColumns(report.blocked, true, here)
  const rowKey = (r: ReportRow) => `${r.code}:${r.product_language ?? ''}`
  const none = t('report.nothing')
  const parts: { tab: ReportTab; icon: string; label: string; count: number; sub?: string | false | null; body: ReactNode }[] = [
    { tab: 'failed', icon: 'ti-x', label: t('report.failedTitle'), count: report.failed.length,
      body: <PagedTable rows={report.failed} rowKey={rowKey} columns={failedColumns} paging={paging} onPaging={setPaging} empty={none} /> },
    { tab: 'blocked', icon: 'ti-lock', label: t('report.blockedTitle'), count: report.blocked.length,
      body: <PagedTable rows={report.blocked} rowKey={rowKey} columns={blockedColumns} paging={paging} onPaging={setPaging} empty={none} /> },
    { tab: 'tickets', icon: 'ti-list-check', label: t('report.tab.tickets'), count: unshown.length, sub: t('report.openedNotShown'),
      body: (
        <PagedTable rows={unshown} rowKey={(i) => i.code} paging={paging} onPaging={setPaging} empty={none} columns={[
          { key: 'ticket', header: t('nav.tickets'), kind: 'long', cell: (i) => <><TicketLink code={i.code} kind={i.kind} here={here} /> <bdi>{i.title}</bdi></> },
          { key: 'status', header: t('report.col.status'), kind: 'badge', cell: (i) => <StatusBadge status={i.status} reason={i.close_reason} /> },
        ]} />
      ) },
    { tab: 'changes', icon: 'ti-arrows-exchange', label: t('report.fixedTitle'), count: changes.length, sub: previous && t('report.against', { number: previous.number }),
      body: !previous ? <Empty>{t('report.nothingToCompare')}</Empty> : (
        <PagedTable rows={changes} rowKey={(row) => row.code} paging={paging} onPaging={setPaging} empty={none} columns={[
          { key: 'code', header: t('rounds.col.check'), kind: 'code', cell: (row) => <CheckCode code={row.code} here={here} /> },
          { key: 'element', header: t('checks.col.element'), kind: 'text', cell: (row) => <bdi>{row.element}</bdi>, hover: (row) => row.element },
          {
            key: 'change', header: t('rounds.col.change'), kind: 'badge',
            cell: (row) => <span className={`badge t-${CHANGES[row.change].tone}`}>{t(CHANGES[row.change].explained ?? CHANGES[row.change].word)}</span>,
          },
          { key: 'ticket', header: t('nav.tickets'), kind: 'auto', cell: (row) => row.ticket && <TicketLink code={row.ticket.code} kind={row.ticket.kind} here={here} /> },
        ]} />
      ) },
    { tab: 'partial', icon: 'ti-progress', label: t('report.partialTitle'), count: report.partial.length,
      body: (
        <PagedTable rows={report.partial} rowKey={(p) => p.code} paging={paging} onPaging={setPaging} empty={none} columns={[
          { key: 'code', header: t('rounds.col.check'), kind: 'code', cell: (p) => <CheckCode code={p.code} here={here} /> },
          { key: 'element', header: t('checks.col.element'), kind: 'text', cell: (p) => <bdi>{p.element}</bdi>, hover: (p) => p.element },
          {
            key: 'left', header: '', kind: 'auto',
            cell: (p) => (
              <>
                {p.steps_recorded < p.steps_total && <span className="badge t-warning">{t('report.stepsOf', { done: p.steps_recorded, total: p.steps_total })}</span>}
                {report.languages_left[p.code] && <> <span className="badge t-warning">{t('report.languagesLeft', { languages: report.languages_left[p.code].join(t('common.listSep')) })}</span></>}
              </>
            ),
          },
        ]} />
      ) },
    { tab: 'testers', icon: 'ti-users', label: t('report.testersTitle'), count: report.testers.length,
      body: (
        <PagedTable rows={report.testers} rowKey={(p) => p.name} paging={paging} onPaging={setPaging} empty={none} columns={[
          {
            key: 'person', header: t('report.col.person'), kind: 'auto',
            cell: (p) => (p.agent ? <UnderOwner><Who name={p.name} kind="agent" /></UnderOwner> : p.name),
          },
          { key: 'results', header: t('report.col.results'), kind: 'num', cell: (p) => p.results },
        ]} />
      ) },
  ]
  const current = parts.find((p) => p.tab === tab)!
  return (
    <>
      <ReportHead round={round} here={here} />
      <div className="report-tiles">
        <ReportTile label={t('report.checked')} value={<>{round.counts.tested} <span className="muted small">/ {round.counts.total}</span></>}>
          <ProgressBar counts={round.counts} />
        </ReportTile>
        <ReportTile label={t('report.failedTitle')} value={round.counts.failed + round.counts.noted} tone="danger">{t('report.notesOf', { n: round.counts.noted })}</ReportTile>
        <ReportTile label={t('report.blockedTitle')} value={round.counts.blocked} tone="purple">{t('report.liftedOf', { n: lifted })}</ReportTile>
        <ReportTile label={t('report.ticketsTitle')} value={report.opened_tickets.length} tone="info">{t('report.openOf', { n: openTickets })}</ReportTile>
      </div>

      <Tabs label={t('report.title', { number: round.number })} className="task-tabs report-tabs" panelClassName="report-panel"
        chosen={tab} onPick={(next) => { setTab(next); setPaging({ page: 0, per: paging.per }) }}
        items={parts.map((p) => ({ id: p.tab, content: <><Icon name={p.icon} />{p.label}<b>{p.count}</b></> }))}>
        {current.sub && <p className="report-sub">{current.sub}</p>}
        {current.body}
      </Tabs>
    </>
  )
}
