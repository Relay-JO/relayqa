/**
 * The page of a section or a branch (docs/design-system.md § 9.2): the round's map one step closer, with each check as a cell.
 *
 * One page for every level, because a section and a branch are rows in one table. One read gives the path, the head, the
 * prerequisites the place needs (its own and those it inherits), the ribbon, the places below it with their counts, the
 * chips' and the scopes' counts, the first window of the place open on arrival, and the tickets of the whole branch by
 * kind. Every place starts folded but that one; opening another, moving its page, a chip or a scope reads its checks.
 * Assigning and giving back open in place.
 */
import { useRef, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'

import { AwayLine } from '../../../components/AwayLine'
import { BranchTable, PlaceCells } from '../components/BranchTable'
import { CheckCell } from '../components/CheckCell'
import { KindTabs, type KindTab } from '../components/KindTabs'
import { Icon } from '../../../components/Icon'
import { Empty, useTreeScope } from '../../../components/Layout'
import { OpenLink } from '../../../components/OpenLink'
import { AssignForm, GiveBackForm } from '../../../components/PartForms'
import { PlaceMenu } from '../components/PlaceMenu'
import { PlacePath } from '../components/PlacePath'
import { PlaceTickets } from '../components/PlaceTickets'
import { PrerequisitesBand } from '../components/PrerequisitesBand'
import { RefusalNote } from '../../../components/RefusalNote'
import { ResultChips } from '../components/ResultChips'
import { Ribbon } from '../../../components/Ribbon'
import { RoundChoice } from '../../../components/RoundChoice'
import { ScopeButtons } from '../../../components/ScopeButtons'
import { useLanguage } from '../../../i18n/language'
import { libraryPath } from '../../../lib/library'
import { pathOf } from '../../../lib/pages'
import { useProject } from '../../../lib/ProjectContext'
import { useSession } from '../../../lib/SessionContext'
import type { CheckRow, NodeDetail, TicketKind } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'
import { useLoad } from '../../../lib/useLoad'
import { useHere, useRestoredScroll, useReturned } from '../../../lib/wayBack'

/** The tabs a page address may name (`?tab=`), so the browser's Back returns to the tab. */
const TABS: readonly KindTab[] = ['checks', 'bug', 'enhancement', 'feature']

/** The form the page has open in place: assigning the whole place, assigning the picked checks, or giving them back. */
type PartForm = 'assign-place' | 'assign-picked' | 'give-back'

/** The page of a section or a branch. The id comes from the URL. */
export function NodePage() {
  const { id } = useParams()
  const nodeId = Number(id)
  const { slug } = useProject()
  const { t } = useLanguage()
  // taken once, as the page opens: the check the person came back from opens its place on it, in the scope as it stands
  // then, read in the page's one request
  const opened = useRef({ at: useReturned()?.was, scope: useTreeScope().scope })
  const { data: node, error } = useLoad('GET /api/p/{slug}/nodes/{node_id}', { path: { slug, node_id: nodeId }, query: opened.current })
  if (error) return <div className="error-box">{error}</div>
  if (!node) return <div className="loading">{t('common.loading')}</div>
  return <NodeView node={node} />
}

/** Wrap a name the tool's users wrote so that its direction stays its own inside a sentence of the other direction. */
const isolate = (name: string) => `${String.fromCharCode(0x2068)}${name}${String.fromCharCode(0x2069)}`

/** The head's line under the title: what the place is, how big, and how many checks are in the viewer's queue. */
function headLine(t: ReturnType<typeof useLanguage>['t'], tn: ReturnType<typeof useLanguage>['tn'], node: NodeDetail, yours: number | null): string {
  const checks = tn('count.checks', node.counts.total)
  const above = node.crumbs[node.crumbs.length - 2]?.title ?? ''
  const what = node.parent_id === null
    ? t('node.line.section', { branches: tn('count.branches', node.children.filter((c) => c.depth === 1).length), checks })
    : t(node.crumbs.length > 2 ? 'node.line.subBranch' : 'node.line.branch', { parent: isolate(above), checks, prefix: node.code_prefix })
  return yours === null ? what : `${what} · ${t('round.page.yours', { n: yours })}`
}

/** The page's content after loading. */
function NodeView({ node }: { node: NodeDetail }) {
  const { api, slug, boot, label } = useProject()
  const { t, tn } = useLanguage()
  const { me } = useSession()
  const { execute, refusal } = useCommand()
  const [params, setParams] = useSearchParams()
  const { scope, setScope } = useTreeScope()
  const isSection = node.parent_id === null
  const origin = useHere(node.title, isSection ? 'ti-folder' : 'ti-git-branch')
  const was = useReturned()?.was
  useRestoredScroll(true)
  // the tab lives in the address so the browser's Back returns to it; a section with branches and no checks starts on bugs
  const asked = params.get('tab') as KindTab | null
  const tab: KindTab = asked && TABS.includes(asked) ? asked : node.checks_total || !node.children.length ? 'checks' : 'bug'
  const [filter, setFilter] = useState('all')
  // the places open: the arrival's first; a row opens and folds its own alone
  const [open, setOpen] = useState<ReadonlySet<number>>(() => new Set(node.open ? [node.open.node_id] : []))
  // a pick keeps its row, so a card picked on one page stays picked when the page moves
  const [picks, setPicks] = useState<Map<string, CheckRow>>(() => new Map())
  const [pickOn, setPickOn] = useState(false)
  const [form, setForm] = useState<PartForm | null>(null)
  const round = boot.round_in_view
  const running = round?.status === 'running' ? round : null
  const mineOf = (r: CheckRow) => r.holder_id !== null && r.holder_id === me?.id
  // the round's starter or an owner assigns; a tester gives back what they hold, the boxes shown under "Mine" alone so that
  // they read what they give back (design-system.md § 9.2, "A round's sections")
  const assigning = !!running?.allowed_actions.includes('assign_part')
  const givingBack = !!running && !assigning && scope === 'mine'
  const picking = (assigning && pickOn) || givingBack
  const picked = [...picks.values()]
  const given = picked.filter(mineOf)
  // each check says the place it sits in, which may be one below this page's
  const titleOf = new Map([[node.id, node.title], ...node.children.map((c) => [c.id, c.title] as const)])
  const place = t(isSection ? 'parts.inSection' : 'parts.inBranch', { title: node.title })
  const opened = node.tickets.filter((r) => label('ticket_statuses', r.status)?.is_open).length

  /** Pick or unpick one check. */
  const pick = (row: CheckRow) => setPicks((was) => {
    const next = new Map(was)
    if (!next.delete(row.code)) next.set(row.code, row)
    return next
  })
  /** Close the form and drop the picks: what they named moved. */
  const done = () => { setForm(null); setPicks(new Map()); setPickOn(false) }
  /** Draw the checks of a place as cells. */
  const cells = (rows: CheckRow[]) => rows.map((r) => (
    <CheckCell key={r.id} row={r} origin={origin} picking={picking && (assigning || mineOf(r))} picked={picks.has(r.code)} onPick={() => pick(r)}
      onTake={(code) => void execute(() => api.takePart(running!.id, { check_code: code }))}
      next={r.code === node.next_untested_code} was={r.code === was} />
  ))

  const inPlace = node.in_round
  const partOf = round && node.checks_total > 0 && inPlace < node.checks_total
    ? <span className={`badge ${inPlace ? 't-info' : 't-neutral'}`}>{inPlace ? t('round.map.partOf', { n: inPlace, total: node.checks_total }) : t('round.map.out')}</span>
    : null

  return (
    <div className="place-page">
      <PlacePath crumbs={node.crumbs} />
      <div className="round-head">
        <div className="grow">
          <h1>
            {isSection && <Icon name={node.icon ?? 'ti-folder'} className="accent" />} {node.title}
            {!node.is_active && <span className="badge t-warning">{t('common.disabled')}</span>}
            {partOf}
          </h1>
          <p>{headLine(t, tn, node, running ? node.mine : null)}</p>
          {node.description && <div className="place-desc pre-line">{node.description}</div>}
          <AwayLine />
        </div>
        <PlaceMenu node={node}
          assign={assigning ? { onAssign: () => setForm('assign-place'), onPick: () => setPickOn(true) } : null} />
        <Link className="btn" to={libraryPath(slug, { place: node.id, isNew: true })}><Icon name="ti-plus" />{t('node.check')}</Link>
        {node.next_untested_code && round && (
          <OpenLink className="btn primary" to={pathOf('check', { slug, code: node.next_untested_code })} here={origin}>
            <Icon name="ti-player-play" />{t('round.page.continue', { code: node.next_untested_code })}
          </OpenLink>
        )}
      </div>
      <RefusalNote box message={refusal?.message} />
      {!round && boot.round_menu.running.length > 1 && <div className="mb"><RoundChoice /></div>}

      <PrerequisitesBand node={node} />
      {running && form === 'assign-place' && (
        <AssignForm place={place} round={running} target={{ node_id: node.id }} onClose={done}
          summary={{ checks: node.counts.total, open: Math.max(0, node.counts.total - node.counts.tested),
            held: node.held_left }} />
      )}
      <Ribbon counts={node.counts} />
      <p className="place-meta">{t('node.openTickets', { n: opened })}</p>

      <KindTabs tab={tab} onPick={(next) => setParams({ tab: next }, { replace: true })} label={node.title} checks={node.checks_total}
        counts={node.ticket_counts}>
        {tab === 'checks' ? (
          <>
            <div className="place-show">
              {running && <ScopeButtons scope={scope} hints="checks" onPick={setScope} counts={{ all: node.in_round, mine: node.mine, pool: node.pool }} />}
              <ResultChips counts={node.chips} chosen={filter} onChoose={setFilter} />
            </div>
            {picking && (pickOn || picked.length > 0) && (
              <div className="picked-bar">
                <b>{t('parts.picked', { n: picked.length })}</b>
                {assigning && (
                  <button type="button" className="btn sm primary" disabled={!picked.length} onClick={() => setForm('assign-picked')}>
                    <Icon name="ti-user-share" />{t('parts.assignPicked')}
                  </button>
                )}
                {givingBack && (
                  <button type="button" className="btn sm" disabled={!given.length} onClick={() => setForm('give-back')}>
                    <Icon name="ti-arrow-back-up" />{t('parts.giveBackPicked')}
                  </button>
                )}
                <button type="button" className="btn sm ghost" onClick={() => { setPicks(new Map()); setPickOn(false); setForm(null) }}>{t('parts.unpick')}</button>
              </div>
            )}
            {running && form === 'assign-picked' && (
              <AssignForm place={tn('count.checks', picked.length)} round={running} target={{ check_codes: picked.map((r) => r.code) }} onClose={done}
                summary={{ checks: picked.length, open: picked.filter((r) => !r.result).length,
                  held: picked.filter((r) => !r.result && r.holder_id !== null && !mineOf(r)).length }} />
            )}
            {running && form === 'give-back' && (
              <GiveBackForm place={tn('count.checks', given.length)} round={running} starter={running.started_by} onClose={done}
                checks={given.map((r) => ({ code: r.code, branch: titleOf.get(r.node_id) ?? node.title }))} />
            )}
            {node.checks_total === 0 && node.children.length === 0 ? <Empty>{t('node.noChecksHere')}</Empty> : (
              <>
                <BranchTable node={node} open={open} onOpen={(id) => setOpen((was) => {
                  const next = new Set(was)
                  if (!next.delete(id)) next.add(id)
                  return next
                })} scope={scope}
                  body={(place) => <PlaceCells key={place.id} node={node} place={place} chip={filter} scope={scope}
                    seed={node.open?.node_id === place.id ? node.open : null} opening={[was, node.next_untested_code]} cells={cells} />} />
                {scope !== 'all' && (scope === 'mine' ? node.mine : node.pool) === 0 && <p className="muted map-none">{t(scope === 'mine' ? 'round.map.noneMine' : 'round.map.nonePool')}</p>}
              </>
            )}
          </>
        ) : (
          <PlaceTickets key={tab} rows={node.tickets.filter((r) => r.kind === tab)} closed={node.closed_counts} kind={tab as TicketKind} nodeId={node.id} origin={origin} />
        )}
      </KindTabs>
    </div>
  )
}
