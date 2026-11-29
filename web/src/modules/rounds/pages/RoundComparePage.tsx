/**
 * The comparison of two rounds, on a page of the full width (docs/design-system.md § 9.4).
 *
 * The title and two selects that name each round by its number and title stand on one line, and a warning says when
 * their environments differ. A tab for each change shows one list at a time, opening on the regression, its list paged.
 * The page reads every check once; the two rounds and the tab live in the address (`?a=&b=&tab=`), and with no round
 * given the server compares the round in view with the one before it.
 */
import { useState } from 'react'
import { useLocation, useSearchParams } from 'react-router-dom'

import { BackLink } from '../../../components/BackLink'
import { Badge } from '../../../components/Badge'
import { Callout } from '../../../components/AuthShell'
import { CheckCode } from '../../../components/CheckCode'
import { Icon } from '../../../components/Icon'
import { TicketLink } from '../../../components/KindMark'
import { PagedTable } from '../../../components/PagedTable'
import { Select } from '../../../components/Select'
import { Tabs } from '../../../components/Tabs'
import { useLanguage } from '../../../i18n/language'
import { isolated } from '../../../lib/format'
import { numberOf, pathOf } from '../../../lib/pages'
import { CHANGE_ORDER, CHANGES, type Change } from '../../../lib/roundChanges'
import { ROOT_SIZES, type Paging } from '../../../lib/paging'
import { useProject } from '../../../lib/ProjectContext'
import type { CompareResult } from '../../../lib/types'
import { useLoad } from '../../../lib/useLoad'
import { useHere, useWayBack } from '../../../lib/wayBack'

/** The comparison page. */
export function RoundComparePage() {
  const { slug } = useProject()
  const { t } = useLanguage()
  const [params, setParams] = useSearchParams()
  const state = useLocation().state
  const a = numberOf(params.get('a'))
  const b = numberOf(params.get('b'))
  const tab = CHANGE_ORDER.find((change) => change === params.get('tab')) ?? 'regression'
  const [paging, setPaging] = useState<Paging>({ page: 0, per: ROOT_SIZES[0] })
  const way = useWayBack({ to: pathOf('releases', { slug }), label: t('nav.releases'), icon: 'ti-package', scroll: 0 }, 'compare')
  const here = useHere({ key: 'compare.title' }, 'ti-arrows-left-right')
  const { data, error } = useLoad('GET /api/p/{slug}/rounds/compare', { path: { slug }, query: { a, b, all: true } })

  /** Change the address: both rounds are named, so a reload compares what the person sees. The tab and the way back stay. */
  const choose = (next: { a?: number; b?: number }) => {
    if (!data) return
    const query: Record<string, string> = { a: String(next.a ?? data.round_a.id), b: String(next.b ?? data.round_b.id) }
    const asked = params.get('tab')
    if (asked) query.tab = asked
    setParams(query, { state })
    setPaging({ page: 0, per: paging.per })
  }

  /** Open a change's tab: the entry is replaced and keeps its state, where the way back lives. */
  const chooseTab = (next: Change) => {
    setParams((p) => { p.set('tab', next); return p }, { replace: true, state })
    setPaging({ page: 0, per: paging.per })
  }

  // a round's title holds names typed in either language: each part is isolated, so none scrambles the line around it
  const nameOf = (r: CompareResult['round_a']) => t('compare.roundOption', { number: r.number, title: r.title.split(' · ').map(isolated).join(' · ') })
  const options = (data?.rounds ?? []).map((r) => ({ value: String(r.id), label: nameOf(r) }))
  const rows = data?.rows ?? []
  return (
    <div className="report-page round-compare">
      <BackLink {...way} />
      <div className="page-head compare-head">
        <h1>{t('compare.title')}</h1>
        {data && (
          <>
            <span className="compare-rule" aria-hidden />
            <div className="compare-pick">
              <Select label={t('compare.a')} value={String(data.round_a.id)} options={options} onChange={(v) => choose({ a: Number(v) })} />
              <Icon name="ti-arrow-left" className="compare-arrow" />
              <Select label={t('compare.b')} value={String(data.round_b.id)} options={options} onChange={(v) => choose({ b: Number(v) })} />
            </div>
          </>
        )}
      </div>
      {error && <div className="error-box">{error}</div>}
      {data && (
        <>
          {!data.same_environment && (
            <Callout tone="warning">{t('compare.otherEnvironments', {
              a: isolated(data.environment_a ?? t('rounds.noEnvironment')), b: isolated(data.environment_b ?? t('rounds.noEnvironment')) })}</Callout>
          )}
          <Tabs label={t('compare.title')} className="task-tabs report-tabs" panelClassName="report-panel" chosen={tab} onPick={chooseTab}
            items={CHANGE_ORDER.map((change) => ({
              id: change,
              className: `t-${CHANGES[change].tone}`,
              content: <><Icon name={CHANGES[change].icon} />{t(CHANGES[change].word)}<b>{rows.filter((r) => r.change === change).length}</b></>,
            }))}>
            <PagedTable rows={rows.filter((r) => r.change === tab)} paging={paging} onPaging={setPaging} empty={t('report.nothing')}
              rowKey={(r) => r.code} columns={[
                { key: 'code', header: t('rounds.col.check'), kind: 'code', cell: (r) => <CheckCode code={r.code} here={here} /> },
                { key: 'element', header: t('checks.col.element'), kind: 'long', cell: (r) => <bdi>{r.element}</bdi>, hover: (r) => r.element },
                { key: 'a', header: nameOf(data.round_a), kind: 'badge', cell: (r) => (r.result_a ? <Badge kind="results" code={r.result_a} /> : <span className="muted">—</span>) },
                { key: 'b', header: nameOf(data.round_b), kind: 'badge', cell: (r) => (r.result_b ? <Badge kind="results" code={r.result_b} /> : <span className="muted">—</span>) },
                {
                  key: 'ticket', header: t('report.col.ticket'), kind: 'auto',
                  cell: (r) => r.ticket && <span className="report-ticket"><TicketLink code={r.ticket.code} kind={r.ticket.kind} here={here} /></span>,
                },
              ]} />
          </Tabs>
        </>
      )}
    </div>
  )
}
