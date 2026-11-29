/**
 * The round's page (docs/design-system.md § 9.2): the round in view as a map, its counts, and what needs attention.
 *
 * One read gives all of it: the round, the ribbon's counts and pass rate, the open tickets by severity, every section with
 * its rows and a tile for each check (with the facts its hover card shows), "Needs attention" and the recent activity.
 * With no round in view the page asks for one, or says none runs, and the map shows the sections with no result.
 */
import { useEffect, useRef, useState, type CSSProperties } from 'react'
import { Link } from 'react-router-dom'

import { AwayLine } from '../../../components/AwayLine'
import { Badge } from '../../../components/Badge'
import { Icon } from '../../../components/Icon'
import { useTreeScope } from '../../../components/Layout'
import { OpenLink } from '../../../components/OpenLink'
import { Ribbon } from '../../../components/Ribbon'
import { RoundChoice } from '../../../components/RoundChoice'
import { MapLegend, RoundMap, type Show } from '../../../components/RoundMap'
import { ScopeButtons } from '../../../components/ScopeButtons'
import { SegmentedSwitch } from '../../../components/SegmentedSwitch'
import { Tabs } from '../../../components/Tabs'
import { Who } from '../../../components/Who'
import { useLanguage } from '../../../i18n/language'
import { fmtDay, fmtShort } from '../../../lib/format'
import { pathOf } from '../../../lib/pages'
import { releasesPath } from '../../../lib/releases'
import { useAllowed, useProject } from '../../../lib/ProjectContext'
import { readSaved, save } from '../../../lib/storage'
import { TICKET_EVENTS } from '../../../lib/ticketEvents'
import type { ActivityRow, AttentionRow, RoundPage as RoundPageData } from '../../../lib/types'
import { useLoad } from '../../../lib/useLoad'
import { useHere, useRestoredScroll, useReturned } from '../../../lib/wayBack'

/** The getter of where the page stands, which a link into a check or a ticket carries as the way back. */
type Origin = ReturnType<typeof useHere>

/** The tone of an attention line's edge: danger for an urgent bug, purple for a blocked check, info for an unclear one. */
const ATTENTION_TONE = { urgent: 'danger', blocked: 'purple', unclear: 'info' } as const

/** The key under which the show switch of a project is kept in the browser. */
const showKey = (slug: string) => `show.${slug}`

/** Hold the show switch of the open project, kept in the browser per project as the scope is. */
function useShow(slug: string): [Show, (show: Show) => void] {
  const [show, setShow] = useState<Show>(() => {
    const kept = readSaved(showKey(slug))
    return kept === 'unchecked' || kept === 'problems' ? kept : 'all'
  })
  return [show, (next) => {
    save(showKey(slug), next)
    setShow(next)
  }]
}

/** The head: the round's name, its line, the away line, and "Continue" to the viewer's next check. */
function RoundHead({ page, origin }: { page: RoundPageData; origin: Origin }) {
  const { slug } = useProject()
  const { t, lang } = useLanguage()
  const round = page.round
  if (!round) return null
  const line = [
    t('round.page.line', {
      build: round.build ?? '—', release: round.release?.name ?? t('bar.noRelease'), name: round.started_by, day: fmtDay(round.started_at, lang),
    }),
    t('round.page.yours', { n: page.mine }),
  ].join(' · ')
  return (
    <div className="round-head">
      <div className="grow">
        <h1>{round.title}</h1>
        <p>{line}</p>
        <AwayLine />
      </div>
      {page.next_code && (
        <OpenLink className="btn primary" to={pathOf('check', { slug, code: page.next_code })} here={origin}>
          <Icon name="ti-player-play" />{t('round.page.continue', { code: page.next_code })}
        </OpenLink>
      )}
    </div>
  )
}

/** The head and the gate of a page with no round in view: choose one of the running rounds, or start one. */
function RoundGate() {
  const { slug, boot } = useProject()
  const { t } = useLanguage()
  const mayStart = useAllowed()('start_rounds')
  const running = boot.round_menu.running.length
  return (
    <>
      <div className="round-head">
        <div className="grow">
          <h1>{t(running > 0 ? 'round.page.choose' : 'round.page.none')}</h1>
          <p>{running > 0 ? t('round.page.chooseLine', { project: boot.project.name, n: running }) : boot.project.name}</p>
          <AwayLine />
        </div>
      </div>
      {running > 0 ? <RoundChoice /> : (
        <div className="note-box small round-none" role="note">
          <p>{t('round.page.noneLine')}</p>
          {mayStart
            ? <Link className="btn sm primary" to={releasesPath(slug, { form: 'start' })}><Icon name="ti-player-play" />{t('rounds.new')}</Link>
            : <span className="muted">{t('round.page.ownerStarts')}</span>}
        </div>
      )}
    </>
  )
}

/** "Open tickets 7" and each severity's badge with its count, each opening the tickets. */
function SeverityLine({ bySeverity }: { bySeverity: Record<string, number> }) {
  const { slug, boot } = useProject()
  const { t } = useLanguage()
  const order = [...boot.lookups.severities.map((s) => s.code), 'none']
  const open = Object.values(bySeverity).reduce((n, count) => n + count, 0)
  return (
    <p className="round-sev">
      {t('round.page.openTickets')} <b>{open}</b>
      {order.filter((code) => bySeverity[code]).map((code) => (
        <Link key={code} to={pathOf('tickets', { slug })}>
          {code === 'none' ? <span className="badge t-neutral">{t('round.page.noSeverity')}</span> : <Badge kind="severities" code={code} />}
          <b>{bySeverity[code]}</b>
        </Link>
      ))}
    </p>
  )
}

/** A line of "Needs attention": an edge in its tone, its code and badge, its title, and why, opening the check or the ticket. */
function AttentionLine({ row, origin }: { row: AttentionRow; origin: Origin }) {
  const { slug } = useProject()
  const { t } = useLanguage()
  const to = row.kind === 'urgent' ? pathOf('ticket', { slug, code: row.code }) : pathOf('check', { slug, code: row.code })
  const reason = row.kind === 'urgent' ? t(row.pooled ? 'round.attention.pooled' : 'round.attention.heldBy', { name: row.reason }) : row.reason
  return (
    <OpenLink to={to} here={origin} className="round-att" style={{ '--tone': `var(--${ATTENTION_TONE[row.kind]})` } as CSSProperties}>
      <span className="top">
        <span className="code">{row.code}</span><span className="grow" />
        {row.kind === 'urgent'
          ? <><Badge kind="severities" code={row.severity} /><Badge kind="priorities" code={row.priority} /></>
          : <Badge kind="results" code={row.result} />}
      </span>
      <span className="t">{row.title}</span>
      {reason && <small>{reason}</small>}
    </OpenLink>
  )
}

/** A line of the recent activity: who, what and when, as the ticket's timeline words an event. */
function ActivityLine({ activity }: { activity: ActivityRow }) {
  const { slug } = useProject()
  const { t, lang } = useLanguage()
  const event = activity.event_type ? TICKET_EVENTS[activity.event_type] : null
  return (
    <div className="round-act">
      <Who name={activity.done_by_name} kind={activity.done_by_kind} avatar />
      <span>
        {activity.kind === 'result'
          ? <><Link className="code" to={pathOf('check', { slug, code: activity.check_code! })}>{activity.check_code}</Link> <Badge kind="results" code={activity.result} /></>
          : <>{event ? t(event.verb) : ''} <Link className="code" to={pathOf('ticket', { slug, code: activity.ticket_code! })}>{activity.ticket_code}</Link></>}
      </span>
      <small>{fmtShort(activity.at, lang)}</small>
    </div>
  )
}

/** A tab of the page's side (design-system.md § 9.2). */
type SideTab = 'attention' | 'activity'

/**
 * The page's side: what needs attention and the recent activity as two tabs (design-system.md § 9.2), Needs attention open on arrival;
 * the tab's list is a fixed height, and scrolls past it.
 */
function Side({ page, origin }: { page: RoundPageData; origin: Origin }) {
  const { t } = useLanguage()
  const [tab, setTab] = useState<SideTab>('attention')
  /** One tab: its icon, its name and, for Needs attention, its count. */
  const tabOf = (key: SideTab, icon: string, label: string, count?: number) => ({
    id: key, content: <><Icon name={icon} />{label}{count != null && <b>{count}</b>}</>,
  })
  return (
    <aside className="round-side">
      <Tabs label={t('round.page.side')} className="kind-tabs" tabClassName="kind-tab" panelClassName="round-side-list" chosen={tab} onPick={setTab}
        items={[
          tabOf('attention', 'ti-alert-triangle', t('round.page.attention'), page.attention.length),
          tabOf('activity', 'ti-activity', t('round.page.activity')),
        ]}>
        {tab === 'attention' && page.attention.length === 0 && <p className="muted small">{t('round.page.noAttention')}</p>}
        {tab === 'attention' && page.attention.map((row) => <AttentionLine key={`${row.kind}-${row.code}`} row={row} origin={origin} />)}
        {tab === 'activity' && page.activity.length === 0 && <p className="muted small">{t('round.page.noActivity')}</p>}
        {tab === 'activity' && page.activity.map((a, i) => <ActivityLine key={i} activity={a} />)}
      </Tabs>
    </aside>
  )
}

/** The round's page. */
export function RoundPage() {
  const { slug } = useProject()
  const { t } = useLanguage()
  const { scope, setScope } = useTreeScope()
  const returned = useReturned()
  // taken once, as the page opens: the way back's place and check, and the switch as it stands then; a move of the
  // switch reads no round. A load asks for the open card's tiles until one has answered: after it the pane reads its own
  // page (a load stopped before its answer, as StrictMode's first, asks again)
  const opened = useRef({ open_node: returned?.place?.node, at: returned?.was, scope })
  const answered = useRef(false)
  const { data, error } = useLoad('GET /api/p/{slug}/round', { path: { slug } },
    (parts) => ({ ...parts, query: { ...opened.current, with_window: !answered.current } }))
  useEffect(() => { if (data) answered.current = true }, [data])
  const [show, setShow] = useShow(slug)
  const origin = useHere({ key: 'nav.round' }, 'ti-layout-grid')
  const was = returned?.was
  useRestoredScroll(data !== null)
  if (error) return <div className="error-box">{error}</div>
  if (!data) return null
  const hasRound = data.round !== null
  const map = (
    <RoundMap sections={data.sections} hasRound={hasRound} mine={data.mine} pool={data.pool} scope={scope} show={show} next={data.next_code}
      was={was} open={data.open} origin={origin} round={data.round} startedById={data.started_by_id ?? null} />
  )
  // the show row and the legend read results, which a page with no round in view has none of
  const withRow = (
    <>
      <div className="round-show">
        <ScopeButtons scope={scope} hints="checks" onPick={setScope} counts={{ all: data.counts.total, mine: data.mine, pool: data.pool }} />
        <SegmentedSwitch<Show> label={t('round.page.showAll')} value={show} onChange={setShow} options={[
          { value: 'all', label: t('round.page.showAll') },
          { value: 'unchecked', label: t('round.page.showUnchecked') },
          { value: 'problems', label: t('round.page.showProblems') },
        ]} />
      </div>
      {map}
      <MapLegend scope={scope} />
    </>
  )
  return (
    <div className="round-page">
      {hasRound ? <RoundHead page={data} origin={origin} /> : <RoundGate />}
      {hasRound && <Ribbon counts={data.counts} passRate={data.pass_rate} />}
      <SeverityLine bySeverity={data.open_by_severity} />
      {hasRound ? <div className="round-grid"><div>{withRow}</div><Side page={data} origin={origin} /></div> : <div>{map}</div>}
    </div>
  )
}
