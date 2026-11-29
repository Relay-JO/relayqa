/**
 * "Round N's parts" (docs/design-system.md § 9.2): each section and branch of a round, its checks, what is left,
 * who holds them, and the acts of what the person has in each row, on a page of 1200px. The holders' chips filter the lines, and a
 * section folds its branches.
 *
 * The page is any round's, by its address (`rounds/:id/sections`); the older address `sections` opens the round in view's, or lists
 * the running rounds to enter. The acts follow what the person holds in a row, not their role: "Assign" for the round's starter
 * or an owner, "Take" when the row's pool holds checks, "Give back" when some are in the person's own queue (the starter gives
 * back to no one). Each opens its form under its row, one at a time. Taking and giving back move the checks their form lists.
 */
import { useEffect, useState, type CSSProperties, type ReactNode } from 'react'
import { Link, Navigate, useLocation, useParams } from 'react-router-dom'

import { AwayMark } from '../../../components/AwayMark'
import { BackLink } from '../../../components/BackLink'
import { DataTable } from '../../../components/DataTable'
import { Icon } from '../../../components/Icon'
import { Empty } from '../../../components/Layout'
import { LeftLine } from '../components/LeftLine'
import { PagedTable } from '../../../components/PagedTable'
import { AssignForm, GiveBackForm, TakeForm } from '../../../components/PartForms'
import { useLanguage } from '../../../i18n/language'
import { isolated } from '../../../lib/format'
import { notify } from '../../../lib/notify'
import { partActs } from '../../../lib/partActs'
import { pathOf } from '../../../lib/pages'
import { ROOT_SIZES, type Paging } from '../../../lib/paging'
import { useAllowed, useProject } from '../../../lib/ProjectContext'
import { useSession } from '../../../lib/SessionContext'
import type { CheckAt, SectionHolder, SectionRow, RoundSections } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'
import { useLoad } from '../../../lib/useLoad'
import { OPEN_POPUP, useWayBack } from '../../../lib/wayBack'

/** The form the page has open: which one, and for which section or branch (its node's id). */
interface RowForm {
  kind: 'assign' | 'take' | 'give-back'
  nodeId: number
  checks?: CheckAt[]
}

/** Whose lines the list shows: every line, the pool's, or one person's (by id). */
type HolderPick = 'everyone' | 'pool' | number

/** Say whether a row holds checks of this holder. */
const holds = (row: SectionRow, pick: HolderPick) =>
  pick === 'everyone' || row.holders.some((h) => (pick === 'pool' ? h.person_id === null : h.person_id === pick))

/**
 * Return the rows to show: a filter's rows flat, or the whole tree with the branches of the folded sections hidden.
 *
 * The rows come in the tree's order (a section, then its branches), as the server sends them.
 */
function shownRows(rows: SectionRow[], pick: HolderPick, shut: ReadonlySet<number>): SectionRow[] {
  if (pick !== 'everyone') return rows.filter((r) => holds(r, pick))
  let section = 0
  return rows.filter((r) => {
    if (r.depth === 0) { section = r.node.id; return true }
    return !shut.has(section)
  })
}

/** The page of one round's sections, by the round's id in the address. */
export function RoundSectionsPage() {
  const { slug } = useProject()
  const { t } = useLanguage()
  const roundId = Number(useParams().id)
  const way = useWayBack({ to: pathOf('releases', { slug }, { card: `rnd:${roundId}` }), label: t('nav.releases'), icon: 'ti-package', scroll: 0 }, `rnd:${roundId}`)
  const { data: sections, error } = useLoad('GET /api/p/{slug}/rounds/{round_id}/sections', { path: { slug, round_id: roundId } })
  return (
    <div className="report-page round-parts">
      <BackLink {...way} />
      {error && <div className="error-box">{error}</div>}
      {!sections && !error && <div className="loading">{t('common.loading')}</div>}
      {sections && <SectionsBody sections={sections} />}
    </div>
  )
}

/** The older address of the sections: the round in view's page when that round is running, else the running rounds to enter. */
export function RoundSectionsInViewPage() {
  const { boot, slug } = useProject()
  // the state of the link passes on, so the way back of the page it was opened from stays
  const state = useLocation().state as unknown
  const running = boot.round_in_view?.status === 'running' ? boot.round_in_view : null
  return running ? <Navigate to={pathOf('roundSections', { slug, id: running.id })} state={state} replace /> : <NoRound />
}

/** The page of no round entered: the head, and a table of the running rounds, each with the button that enters it. */
function NoRound() {
  const { api, boot } = useProject()
  const { t } = useLanguage()
  const { execute, refusal } = useCommand()
  // the running rounds come in the frame's rounds' menu: the page sends no read (.claude/rules/architecture.md § Performance)
  const running = boot.round_menu.running
  return (
    <>
      <div className="page-head">
        <div className="grow">
          <h1>{t('nav.roundSections')}</h1>
          <p className="sub">{t('sections.noRound')}</p>
        </div>
      </div>
      {refusal && <div className="error-box">{refusal.message}</div>}
      {running.length === 0 && <Empty>{t('rounds.empty')}</Empty>}
      {running.length > 0 && (
        <div className="card">
          <DataTable rows={running} rowKey={(r) => r.id} columns={[
            { key: 'round', header: t('nav.round'), kind: 'text', cell: (r) => <><b>{r.number}</b> <bdi>{r.title}</bdi></> },
            { key: 'build', header: t('sections.col.build'), kind: 'auto', cell: (r) => [r.build, r.environment].filter(Boolean).join(' · ') || '—' },
            { key: 'started', header: t('sections.col.startedBy'), kind: 'auto', cell: (r) => r.started_by },
            { key: 'checks', header: t('sections.col.checks'), kind: 'num', cell: (r) => r.counts.total },
            {
              key: 'enter', header: '', kind: 'fit',
              cell: (r) => <button type="button" className="btn sm" onClick={() => void execute(() => api.enterRound(r.id))}><Icon name="ti-login-2" />{t('round.view.enter')}</button>,
            },
          ]} />
        </div>
      )}
    </>
  )
}

/**
 * Draw who holds how many: each person's name (the person themself as "You" in blue, one who is away with the warning badge)
 * and the pool last, joined by a dot.
 *
 * @param holders - the holders, people first and the pool last (`SectionHolder`).
 */
function Holders({ holders }: { holders: SectionHolder[] }) {
  const { t } = useLanguage()
  const { me } = useSession()
  const { boot } = useProject()
  return (
    <>
      {holders.map((h, i) => (
        <span key={h.person_id ?? 'pool'}>
          {i > 0 && ' · '}
          {h.person_id === null ? <span className="muted">{t('sections.pool')} {h.count}</span>
            : h.person_id === me?.id ? <><b className="tone-text t-info">{t('sections.mine')}</b> {h.count}</>
              : <>{h.name} {h.count}{boot.people.find((p) => p.id === h.person_id)?.away && <> <AwayMark /></>}</>}
        </span>
      ))}
    </>
  )
}

/**
 * Draw the holders' chips as a filter: All, Mine, the pool, a rule, then each person, one chosen at a time.
 *
 * @param sections - the round's sections, whose `holders` give each chip's count.
 * @param pick - the chip chosen.
 * @param onPick - called with the chip a click chose.
 */
function PartsFilter({ sections, pick, onPick }: { sections: RoundSections; pick: HolderPick; onPick: (p: HolderPick) => void }) {
  const { t } = useLanguage()
  const { me } = useSession()
  const count = (id: number | null | undefined) => sections.holders.find((h) => h.person_id === id)?.count ?? 0
  // the round page's buttons (ScopeButtons): an icon in the chip's tone, the name, the count
  const chip = (key: HolderPick, icon: string, tone: string, name: ReactNode, n: number) => (
    <button key={String(key)} type="button" className={`scope-btn ${tone}${pick === key ? ' on' : ''}`} aria-pressed={pick === key} onClick={() => onPick(key)}>
      <Icon name={icon} />{name}<b>{n}</b>
    </button>
  )
  return (
    <div className="scope-buttons sections-chips" role="group" aria-label={t('sections.filter')}>
      {chip('everyone', 'ti-list', 't-neutral', t('sections.all'), sections.holders.reduce((sum, h) => sum + h.count, 0))}
      {me && chip(me.id, 'ti-user', 't-info', t('sections.mine'), count(me.id))}
      {chip('pool', 'ti-box', 't-warning', t('sections.pool'), count(null))}
      <span className="sections-rule" aria-hidden />
      {sections.holders.filter((h) => h.person_id !== null && h.person_id !== me?.id).map((h) => chip(h.person_id!, 'ti-user', 't-neutral', <bdi>{h.name}</bdi>, h.count))}
    </div>
  )
}

/** The head and the chips of who holds the round, then the table of its sections and branches. */
function SectionsBody({ sections }: { sections: RoundSections }) {
  const { t, tn } = useLanguage()
  const { boot, slug } = useProject()
  const { me } = useSession()
  const [form, setForm] = useState<RowForm | null>(null)
  const [pick, setPick] = useState<HolderPick>('everyone')
  const [shut, setShut] = useState<ReadonlySet<number>>(new Set())
  const [paging, setPaging] = useState<Paging>({ page: 0, per: ROOT_SIZES[0] })
  // Esc closes an open form before the way back takes it (the way back listens on the document, and this on the window,
  // which an event reaches first); a menu or dialog open on the page is closed by its own Esc, so this one leaves it be
  useEffect(() => {
    if (!form) return
    const close = (e: KeyboardEvent) => {
      if (e.key !== 'Escape' || document.querySelector(OPEN_POPUP)) return
      e.preventDefault()
      e.stopPropagation()
      setForm(null)
    }
    window.addEventListener('keydown', close, true)
    return () => window.removeEventListener('keydown', close, true)
  }, [form])
  const { round } = sections
  const line = t('sections.line', { build: isolated(round.build ?? '—'), environment: isolated(round.environment ?? '—'), name: isolated(sections.started_by) })
  // the branches of each section, to say how many a folded one hides
  const branches = new Map<number, number>()
  let section = 0
  for (const r of sections.rows) {
    if (r.depth === 0) section = r.node.id
    else branches.set(section, (branches.get(section) ?? 0) + 1)
  }
  const choose = (p: HolderPick) => { setPick(p); setPaging({ page: 0, per: paging.per }); setForm(null) }
  const fold = (id: number) => {
    setShut((was) => { const next = new Set(was); if (!next.delete(id)) next.add(id); return next })
    setPaging({ page: 0, per: paging.per })
    setForm(null)
  }

  return (
    <>
      <div className="page-head parts-head">
        <h1>{t('sections.title', { n: round.number })}</h1>
        <span className="parts-rule" aria-hidden />
        <p className="sub">{line}</p>
      </div>
      <PartsFilter sections={sections} pick={pick} onPick={choose} />
      <PagedTable rows={shownRows(sections.rows, pick, shut)} rowKey={(r) => r.node.id} className="sections-table"
        paging={paging} onPaging={setPaging} empty={t('report.nothing')} columns={[
          {
            key: 'place', header: t('sections.col.place'), kind: 'text',
            cell: (r) => (
              <span className="sections-place" style={{ '--depth': r.depth } as CSSProperties}>
                {r.depth === 0 && (pick === 'everyone' && branches.get(r.node.id)
                  ? (
                    <button type="button" className="sections-fold" aria-expanded={!shut.has(r.node.id)}
                      aria-label={t(shut.has(r.node.id) ? 'sections.unfold' : 'sections.fold', { title: r.node.title })} onClick={() => fold(r.node.id)}>
                      <Icon name={shut.has(r.node.id) ? 'ti-chevron-right' : 'ti-chevron-down'} />
                    </button>
                  )
                  : <span className="sections-fold-none" aria-hidden />)}
                <Icon name={r.depth === 0 ? 'ti-folder' : r.depth > 1 ? 'ti-corner-down-left' : 'ti-git-branch'} />
                {/* the page of a section or branch is the round in view's: of another round it would show the wrong one */}
                {round.id === boot.round_in_view?.id
                  ? <Link className="row-link" to={pathOf('node', { slug, id: r.node.id })}><b>{r.node.title}</b></Link>
                  : <b>{r.node.title}</b>}
                {r.depth === 0 && pick === 'everyone' && shut.has(r.node.id) && <span className="sections-folded">{tn('sections.folded', branches.get(r.node.id) ?? 0)}</span>}
              </span>
            ),
            hover: (r) => r.node.title,
          },
          { key: 'checks', header: t('sections.col.checks'), kind: 'num', cell: (r) => r.checks },
          {
            key: 'left', header: t('sections.col.left'), kind: 'auto',
            cell: (r) => (r.left > 0 ? <LeftLine left={r.left} total={r.checks} /> : <span className="muted small">{t('sections.done')}</span>),
          },
          { key: 'held', header: t('sections.col.held'), kind: 'long', cell: (r) => <Holders holders={r.holders} />, hover: () => null },
          { key: 'actions', header: '', kind: 'fit', cell: (r) => <Acts sections={sections} row={r} me={me?.id} form={form} setForm={setForm} /> },
        ]}
          rowClass={(r) => [r.depth === 0 ? 'sections-sec' : '', form?.nodeId === r.node.id ? 'sections-on' : ''].filter(Boolean).join(' ')}
          after={(r) => (form?.nodeId === r.node.id ? <RowFormView sections={sections} row={r} form={form} onClose={() => setForm(null)} /> : null)} />
    </>
  )
}

/** The buttons of a row, by what the person has in it and what the round allows them; a click opens (or closes) its form. */
function Acts({ sections, row, me, form, setForm }: {
  sections: RoundSections
  row: SectionRow
  me: number | undefined
  form: RowForm | null
  setForm: (form: RowForm | null) => void
}) {
  const { t } = useLanguage()
  const { api } = useProject()
  const mayTake = useAllowed()('take_part')
  const starter = sections.started_by_id === me
  const can = partActs({ assignable: sections.allowed_actions.includes('assign_part'), mayTake, starter, pool: row.pool, mine: row.mine })
  const toggle = (kind: RowForm['kind']) => setForm(form?.kind === kind && form.nodeId === row.node.id ? null : { kind, nodeId: row.node.id })
  // Take and give back read their checks on the click.
  const openWith = (kind: 'take' | 'give-back') => {
    if (form?.kind === kind && form.nodeId === row.node.id) return setForm(null)
    void api.sectionChecks(sections.round.id, row.node.id, kind === 'take' ? 'pool' : 'mine')
      .then((checks) => setForm({ kind, nodeId: row.node.id, checks }), (refused: Error) => notify.error(refused.message))
  }
  const on = (kind: RowForm['kind']) => (form?.kind === kind && form.nodeId === row.node.id ? ' on' : '')
  return (
    <span className="row sections-acts">
      {can.assign && <button type="button" className={`btn sm act act-assign${on('assign')}`} onClick={() => toggle('assign')}><Icon name="ti-user-share" />{t('parts.assign')}</button>}
      {can.take && <button type="button" className={`btn sm act act-take${on('take')}`} onClick={() => openWith('take')}><Icon name="ti-hand-grab" />{t('parts.take', { n: row.pool })}</button>}
      {can.giveBack && <button type="button" className={`btn sm act act-back${on('give-back')}`} onClick={() => openWith('give-back')}><Icon name="ti-arrow-back-up" />{t('parts.giveBackN', { n: row.mine })}</button>}
    </span>
  )
}

/** The form a row's act opened, drawn under the row. */
function RowFormView({ sections, row, form, onClose }: { sections: RoundSections; row: SectionRow; form: RowForm; onClose: () => void }) {
  const { t } = useLanguage()
  const place = t(row.depth === 0 ? 'parts.inSection' : 'parts.inBranch', { title: row.node.title })
  if (form.kind === 'assign') {
    return (
      <AssignForm place={place} round={sections.round} target={{ node_id: row.node.id }} onClose={onClose}
        summary={{ checks: row.checks, open: row.left, held: Math.max(0, row.left - row.pool - row.mine) }} />
    )
  }
  if (form.kind === 'take') return <TakeForm place={place} round={sections.round} checks={form.checks ?? []} onClose={onClose} />
  return <GiveBackForm place={place} round={sections.round} starter={sections.started_by} checks={form.checks ?? []} onClose={onClose} />
}
