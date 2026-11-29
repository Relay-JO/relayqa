/**
 * The review of one batch of drafts (docs/design-system.md § 9.5): the owner reads each draft as the check it would be,
 * compares it with the place's checks, and accepts, edits then accepts, or rejects, one or many.
 *
 * What the page did is its own state and is never sent. A draft answered leaves the page by that state, not by the
 * read: answering the last one deletes the batch, so the read then refuses, and the page must still say "Batch done".
 */
import { Fragment, useEffect, useRef, useState, type ReactNode, type RefObject } from 'react'
import { Link, useParams } from 'react-router-dom'

import { Callout } from '../../../components/AuthShell'
import { CheckCard, type DraftCardProps, type DraftPlace } from '../components/CheckCard'
import { Icon } from '../../../components/Icon'
import { ScrollCue } from '../../../components/ScrollCue'
import { TypeIcon } from '../components/TypeMark'
import { TypeStrip } from '../components/TypeStrip'
import { useLanguage } from '../../../i18n/language'
import { fmtShort } from '../../../lib/format'
import { matches } from '../../../lib/home'
import { notify } from '../../../lib/notify'
import { pathOf } from '../../../lib/pages'
import { useProject } from '../../../lib/ProjectContext'
import type { CheckCreate, CheckDetail, CheckTypeCode, DraftOut, DraftPlaceCheck, DraftReview, DraftRound, LibraryNode } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'
import { useLoad } from '../../../lib/useLoad'

/** A field that keeps the arrows for itself; a box in the list does not. */
const FIELD = 'input:not([type=checkbox]), textarea, select, [contenteditable=true]'

/** One act of this page, for its report. */
interface Act {
  id: number
  kind: 'accepted' | 'edited' | 'rejected'
  code?: string
  element: string
  checkType: string
}

/** Return a message with its slots filled by what may be drawn, as bold words are. */
function sentence(message: string, values: Record<string, ReactNode>): ReactNode {
  return message.split(/(\{\w+\})/).map((part, i) => {
    const slot = /^\{(\w+)\}$/.exec(part)
    return <Fragment key={i}>{slot ? values[slot[1]] : part}</Fragment>
  })
}

/** Return the rounds' numbers a batch would join, as words; null for none. */
function joiningRounds(rounds: DraftRound[], separator: string): string | null {
  const numbers = rounds.filter((r) => r.joins).map((r) => r.number)
  return numbers.length ? numbers.join(separator) : null
}

/** Return the places a draft can move to: the draft's own first, then each one live, by its titles. */
function placesOf(nodes: LibraryNode[], own: DraftPlace): DraftPlace[] {
  const byId = new Map(nodes.map((n) => [n.id, n]))
  const chain = (node: LibraryNode): LibraryNode[] => {
    const parent = node.parent_id === null ? undefined : byId.get(node.parent_id)
    return parent ? [...chain(parent), node] : [node]
  }
  const live = nodes.filter((n) => n.id !== own.id && chain(n).every((c) => c.is_active))
  return [own, ...live.map((n) => ({ id: n.id, label: chain(n).map((c) => c.title).join(' › ') }))]
}

/** The page: a batch is its own page, so another batch starts with an empty report. */
export function DraftReviewPage() {
  const { batch } = useParams()
  return <Review key={batch} batchId={Number(batch)} />
}

/** Load the batch and hold what the page did. */
function Review({ batchId }: { batchId: number }) {
  const { api, slug } = useProject()
  const { t, tn } = useLanguage()
  const { data, error } = useLoad('GET /api/p/{slug}/drafts/{batch_id}', { path: { slug, batch_id: batchId } })
  const { execute, sending } = useCommand()
  const [chosenId, setChosenId] = useState<number | null>(null)
  const [openCheck, setOpenCheck] = useState<CheckDetail | null>(null)
  const [editing, setEditing] = useState(false)
  const [picked, setPicked] = useState<number[]>([])
  const [acts, setActs] = useState<Act[]>([])
  const [joined, setJoined] = useState<Record<number, number>>({})
  const [nodes, setNodes] = useState<LibraryNode[] | null>(null)
  const nodesAsked = useRef(false)
  const draftsList = useRef<HTMLDivElement>(null)
  const reveal = useRef(false)

  const answeredIds = new Set(acts.map((a) => a.id))
  const left = (data?.drafts ?? []).filter((d) => !answeredIds.has(d.id))
  const current = left.find((d) => d.id === chosenId) ?? left[0] ?? null

  /** Choose a draft and bring its line into view. */
  const choose = (id: number | null, show: boolean) => {
    setChosenId(id)
    setOpenCheck(null)
    setEditing(false)
    reveal.current = show
  }

  useEffect(() => {
    if (reveal.current) draftsList.current?.querySelector('.lc-line.on')?.scrollIntoView({ block: 'nearest' })
    reveal.current = false
  })

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.key !== 'ArrowDown' && e.key !== 'ArrowUp') || e.defaultPrevented || editing || !current) return
      if (document.activeElement?.matches(FIELD)) return
      const to = left[left.indexOf(current) + (e.key === 'ArrowDown' ? 1 : -1)]
      if (!to) return
      e.preventDefault()
      choose(to.id, true)
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  })

  if (error && !data) return <Callout tone="danger">{error}</Callout>
  if (!data) return null

  /** Return the draft to choose once the chosen one is answered with these: the one after it, else the one before. */
  const nextAfter = (ids: number[]): number | null => {
    if (!current) return null
    const at = left.indexOf(current)
    const keeps = (d: DraftOut) => !ids.includes(d.id)
    return (left.slice(at + 1).find(keeps) ?? left.slice(0, at).reverse().find(keeps))?.id ?? null
  }

  /** Put an answered act in the report and move to the next draft. */
  const answered = (lines: Act[], next: number | null) => {
    setActs((now) => [...[...lines].reverse(), ...now])
    setPicked((now) => now.filter((id) => !lines.some((l) => l.id === id)))
    // an act on other drafts leaves the chosen one, and an edit open on it, as they are
    if (!current || !lines.some((l) => l.id === current.id)) return
    if (openCheck) setChosenId(next)
    else choose(next, true)
  }

  const draftsOf = (ids: number[]) => left.filter((d) => ids.includes(d.id))
  const says = (refused: Error | null) => { if (refused) notify.error(refused.message) }

  // a list in a sentence: the comma with one space after it, in both languages
  const separator = `${t('common.listSep').trim()} `

  /** Accept the drafts as they are, or one with an edited text. */
  const accept = (ids: number[], edited?: CheckCreate) => {
    const drafts = draftsOf(ids)
    const next = nextAfter(ids)
    void execute(() => (edited ? api.acceptEditedDraft(ids[0], edited) : api.acceptDrafts({ ids: drafts.map((d) => d.id) })), (done) => {
      setJoined((now) => done.joined.reduce((sum, j) => ({ ...sum, [j.round]: (sum[j.round] ?? 0) + j.checks }), now))
      const into = done.joined.map((j) => t('drafts.toast.joined', { k: j.checks, r: j.round })).join(separator)
      notify.success(into ? t('drafts.toast.accepted', { n: done.checks.length, joined: into }) : t('drafts.toast.none', { n: done.checks.length }))
      answered(drafts.map((d, i) => ({ id: d.id, kind: edited ? 'edited' : 'accepted', code: done.checks[i]?.code ?? undefined, element: edited?.element ?? d.element, checkType: edited?.check_type ?? d.check_type })), next)
    }).then(says)
  }

  /** Reject the drafts: they are deleted. */
  const reject = (ids: number[]) => {
    const drafts = draftsOf(ids)
    const next = nextAfter(ids)
    void execute(() => api.rejectDrafts({ ids: drafts.map((d) => d.id) }), () => {
      notify.success(tn('drafts.toast.rejected', drafts.length))
      answered(drafts.map((d) => ({ id: d.id, kind: 'rejected', element: d.element, checkType: d.check_type })), next)
    }).then(says)
  }

  /** Read an existing check by the act that opens it. */
  const open = (code: string) => {
    api.checkDetail(code).then((check) => { setOpenCheck(check); setEditing(false) }, says)
  }

  /** Read the tree's places once, by the first opening of an edit. */
  const loadPlaces = () => {
    if (nodesAsked.current) return
    nodesAsked.current = true
    api.library({}).then((library) => setNodes(library.nodes), (e: Error) => { nodesAsked.current = false; says(e) })
  }

  const { batch } = data
  const own = { id: batch.node_id, label: batch.path.join(' › ') }
  const accepted = acts.filter((a) => a.kind !== 'rejected')
  const total = left.length + acts.length
  const head = <Head data={data} count={left.length === total ? tn('drafts.count', total) : t('drafts.left', { n: left.length, total })} />
  const nextLine = data.next_batch && <NextBatch data={data} />

  if (left.length === 0 && acts.length > 0) {
    return (
      <div className="dr-page">
        {head}
        <div className="card dr-done">
          <Icon name="ti-circle-check" />
          <h2>{t('drafts.done')}</h2>
          <p className="muted">{t('drafts.doneCounts', { a: accepted.length, r: acts.length - accepted.length })}</p>
          {nextLine ?? <Link className="btn" to={pathOf('tasks')}>{t('drafts.toMyTasks')}</Link>}
        </div>
      </div>
    )
  }

  const cardFor: DraftCardProps | null = current && {
    facts: current, agentName: batch.agent_name, writtenAt: batch.written_at,
    joins: joiningRounds(data.rounds, separator), places: nodes ? placesOf(nodes, own) : [own], busy: sending,
    onAccept: () => accept([current.id]), onReject: () => reject([current.id]),
    onSaveAndAccept: (form) => accept([current.id], form),
  }

  return (
    <div className="dr-page">
      {head}
      <div className="dr-split">
        <div className="dr-col">
          <DraftsCard agent={batch.agent_name} left={left} accepted={accepted.length} currentId={openCheck ? null : current?.id ?? null} picked={picked} setPicked={setPicked}
            busy={sending} list={draftsList} onChoose={(id) => choose(id, false)} onAccept={accept} onReject={reject} />
          <ChecksCard place={batch.place} checks={data.checks} chosenType={current?.check_type ?? null} openCode={openCheck?.code ?? null} fresh={accepted.flatMap((a) => a.code ?? [])} onOpen={open} />
        </div>
        <div className="dr-side">
          <section className="library-card library-detail open">
            {openCheck
              ? <CheckCard key={openCheck.code} check={openCheck} crumbs={openCheck.crumbs} placeId={openCheck.node_id} nextCode={null} editing={false} newType={null} menu={[]}
                  onEdit={() => undefined} onDone={() => undefined} onBack={() => setOpenCheck(null)} />
              : cardFor && <CheckCard key={cardFor.facts.id} check={null} draft={cardFor} placeId={batch.node_id} nextCode={data.next_code} editing={editing} newType={null} menu={[]}
                  crumbs={batch.path.map((title, i) => ({ id: i === batch.path.length - 1 ? batch.node_id : -1 - i, title }))}
                  onEdit={() => { setEditing(true); loadPlaces() }} onDone={() => setEditing(false)} />}
          </section>
          <Report acts={acts} joined={joined} onOpen={open} />
        </div>
      </div>
      {nextLine}
    </div>
  )
}

/** The page's head: the way back, the title, what the batch is, and the round's line. */
function Head({ data, count }: { data: DraftReview; count: string }) {
  const { t, lang } = useLanguage()
  const { batch } = data
  return (
    <>
      <Link className="lnk dr-back" to={pathOf('tasks')}><Icon name="ti-arrow-right" />{t('nav.myTasks')}</Link>
      <div className="page-head">
        <div className="grow">
          <h1>{t('drafts.title', { place: batch.place })}</h1>
          <p className="sub">{t('drafts.byline', { project: batch.project_name, agent: batch.agent_name, time: fmtShort(batch.written_at, lang), count })}</p>
        </div>
      </div>
      <RoundLine rounds={data.rounds} place={batch.place} />
    </>
  )
}

/** The line that says which rounds the batch joins and who is told; none with no running round. */
function RoundLine({ rounds, place }: { rounds: DraftRound[]; place: string }) {
  const { t } = useLanguage()
  const joining = rounds.filter((r) => r.joins)
  if (rounds.length === 0) return null
  if (joining.length === 0) {
    return <div className="callout dr-impact"><Icon name="ti-player-pause" /><span>{t('drafts.round.handPicked', { n: rounds[0].number })}</span></div>
  }
  const holding = (r: DraftRound): ReactNode => {
    if (r.held_by_me) return t('drafts.round.heldByMe', { place })
    if (r.holder_name === null) return t('drafts.round.noHolder', { place })
    return sentence(t('drafts.round.held'), { holder: <b>{r.holder_name}</b>, place })
  }
  return (
    <div className="callout dr-impact">
      <Icon name="ti-player-play" />
      <span>
        {joining.map((r) => (
          <span key={r.id} className="dr-round">
            {sentence(t(r.scope === 'tree' ? 'drafts.round.tree' : 'drafts.round.nodes'), { round: <b>{t('drafts.round.name', { n: r.number })}</b>, k: r.chosen })}
            {' '}{holding(r)}
          </span>
        ))}
      </span>
    </div>
  )
}

/** The link to the person's next batch, in its project. */
function NextBatch({ data }: { data: DraftReview }) {
  const { t, tn } = useLanguage()
  const next = data.next_batch
  if (!next) return null
  return (
    <div className="dr-next">
      <span>{t('drafts.nextBatch')}</span>
      <Link className="lnk" to={pathOf('draftReview', { slug: next.slug, batch: String(next.batch_id) })}>{next.place} · {next.project_name} · {tn('drafts.count', next.drafts)}</Link>
    </div>
  )
}

/** The chevron that folds a card. */
function Fold({ folded, onToggle }: { folded: boolean; onToggle: () => void }) {
  const { t } = useLanguage()
  return <button type="button" className={`lt-fold ${folded ? '' : 'open'}`} aria-expanded={!folded} aria-label={t(folded ? 'drafts.unfold' : 'drafts.fold')} onClick={onToggle}><Icon name="ti-chevron-left" /></button>
}

/** The drafts' card: first and open, with the pick and the acts on what is picked. */
function DraftsCard({ agent, left, accepted, currentId, picked, setPicked, busy, list, onChoose, onAccept, onReject }: {
  agent: string
  left: DraftOut[]
  accepted: number
  currentId: number | null
  picked: number[]
  setPicked: (ids: number[]) => void
  busy: boolean
  list: RefObject<HTMLDivElement | null>
  onChoose: (id: number) => void
  onAccept: (ids: number[]) => void
  onReject: (ids: number[]) => void
}) {
  const { t } = useLanguage()
  const [folded, setFolded] = useState(false)
  const allOn = left.length > 0 && left.every((d) => picked.includes(d.id))
  const flip = (id: number) => setPicked(picked.includes(id) ? picked.filter((x) => x !== id) : [...picked, id])
  return (
    <section className="library-card dr-card">
      <div className="library-ph">
        <Fold folded={folded} onToggle={() => setFolded(!folded)} />
        <input type="checkbox" className="chk" checked={allOn} aria-label={t('drafts.pickAll')} onChange={() => setPicked(allOn ? [] : left.map((d) => d.id))} />
        <span className="grow"><b>{t('drafts.ofAgent', { agent })}</b><small>{accepted > 0 ? t('drafts.headAccepted', { n: left.length, k: accepted }) : left.length}</small></span>
        {picked.length > 0 && (
          <>
            <button type="button" className="btn sm danger" disabled={busy} onClick={() => onReject(picked)}>{t('drafts.rejectN', { n: picked.length })}</button>
            <button type="button" className="btn sm primary" disabled={busy} onClick={() => onAccept(picked)}><Icon name="ti-check" />{t('drafts.acceptN', { n: picked.length })}</button>
          </>
        )}
      </div>
      {!folded && (
        <>
          <div ref={list} data-list="drafts" className="library-list library-checks dr-scroll10">
            {left.map((d) => (
              <div key={d.id} className={`lc-line chk dr ${d.id === currentId ? 'on' : ''}`} onClick={() => onChoose(d.id)}>
                <input type="checkbox" className="chk" checked={picked.includes(d.id)} aria-label={t('drafts.pickOne', { title: d.element })}
                  onClick={(e) => e.stopPropagation()} onChange={() => flip(d.id)} />
                <TypeIcon type={d.check_type as CheckTypeCode} />
                <button type="button" className="grow dr-choose" aria-current={d.id === currentId ? 'true' : undefined}>{d.element}</button>
              </div>
            ))}
          </div>
          <ScrollCue list={list} />
          <div className="dr-keys">{t('drafts.keys')}</div>
        </>
      )}
    </section>
  )
}

/** The place's checks' card: folded first; its search and type strip filter what the page already holds. */
function ChecksCard({ place, checks, chosenType, openCode, fresh, onOpen }: {
  place: string
  checks: DraftPlaceCheck[]
  chosenType: string | null
  openCode: string | null
  fresh: string[]
  onOpen: (code: string) => void
}) {
  const { t } = useLanguage()
  const { label, nameOf } = useProject()
  const [folded, setFolded] = useState(true)
  const [q, setQ] = useState('')
  const [type, setType] = useState<string | null>(null)
  const list = useRef<HTMLDivElement>(null)
  const typeName = (code: string) => nameOf(label('check_types', code)) ?? code
  const shown = checks.filter((c) => (matches(c.element, q) || matches(c.code, q)) && (!type || c.check_type === type))
  const counts: Record<string, number> = {}
  for (const c of checks) counts[c.check_type] = (counts[c.check_type] ?? 0) + 1
  const lit = chosenType && !type ? chosenType : null
  const same = lit ? shown.filter((c) => c.check_type === lit) : []
  const rest = lit ? shown.filter((c) => c.check_type !== lit) : shown

  const line = (c: DraftPlaceCheck) => (
    <button key={c.code} type="button" className={`lc-line chk ${c.code === openCode ? 'on' : ''} ${fresh.includes(c.code) ? 'fresh' : ''}`} onClick={() => onOpen(c.code)}>
      <span className="code">{c.code}</span>
      <TypeIcon type={c.check_type as CheckTypeCode} />
      <span className="grow">{c.element}</span>
      {fresh.includes(c.code) ? <span className="dr-new">{t('drafts.acceptedNow')}</span> : <span className="lc-dots" />}
    </button>
  )

  return (
    <section className="library-card dr-card">
      <div className="library-ph">
        <Fold folded={folded} onToggle={() => setFolded(!folded)} />
        <span className="grow">
          <b>{t('drafts.checksOf', { place })}</b>
          <small>{checks.length}{folded && chosenType && ` · ${t('drafts.ofType', { n: counts[chosenType] ?? 0, type: typeName(chosenType) })}`}</small>
        </span>
      </div>
      {!folded && (
        <>
          <div className="dr-tools">
            <label className="library-search">
              <Icon name="ti-search" />
              <input value={q} aria-label={t('drafts.searchChecks', { place })} placeholder={t('drafts.searchChecks', { place })} autoComplete="off" onChange={(e) => setQ(e.target.value)} />
            </label>
          </div>
          <TypeStrip counts={counts} chosen={type} onChoose={setType} label={t('library.typesIn', { place })} />
          <div ref={list} className="library-list library-checks dr-scroll10">
            {same.length > 0 && <div className="dr-sub"><TypeIcon type={lit as CheckTypeCode} /><span>{t('drafts.sameType', { type: typeName(lit as string) })}</span><span className="grow" /><span>{same.length}</span></div>}
            {same.map(line)}
            {lit && rest.length > 0 && <div className="dr-sub"><span>{t('drafts.theRest')}</span><span className="grow" /><span>{rest.length}</span></div>}
            {rest.map(line)}
            {shown.length === 0 && <p className="dr-empty">{t('drafts.noMatch')}</p>}
          </div>
          <ScrollCue list={list} />
        </>
      )}
    </section>
  )
}

/** "What you did on this page": the counts, then one line an act, newest first. */
function Report({ acts, joined, onOpen }: { acts: Act[]; joined: Record<number, number>; onOpen: (code: string) => void }) {
  const { t } = useLanguage()
  const count = (kind: Act['kind']) => acts.filter((a) => a.kind === kind).length
  return (
    <section className="library-card dr-report">
      <div className="library-ph"><span className="grow"><b>{t('drafts.report.title')}</b><small>{t('drafts.report.since')}</small></span></div>
      {acts.length === 0 ? <p className="dr-empty">{t('drafts.report.empty')}</p> : (
        <>
          <div className="dr-tally">
            <span className="a"><Icon name="ti-check" />{t('drafts.report.accepted', { n: count('accepted') })}</span>
            <span className="e"><Icon name="ti-edit" />{t('drafts.report.edited', { n: count('edited') })}</span>
            <span className="r"><Icon name="ti-x" />{t('drafts.report.rejected', { n: count('rejected') })}</span>
            {Object.entries(joined).map(([round, n]) => <span key={round} className="j"><Icon name="ti-player-play" />{t('drafts.report.joined', { r: round, n })}</span>)}
          </div>
          <div className="library-list library-checks dr-log">
            {acts.map((act) => <ReportLine key={act.id} act={act} onOpen={onOpen} />)}
          </div>
        </>
      )}
    </section>
  )
}

/** One act of the report: an accepted draft opens its check; a rejected one is struck through. */
function ReportLine({ act, onOpen }: { act: Act; onOpen: (code: string) => void }) {
  const { t } = useLanguage()
  const icon = <TypeIcon type={act.checkType as CheckTypeCode} />
  if (act.kind === 'rejected') {
    return <div className="lc-line chk"><span className="code">—</span>{icon}<span className="grow gone">{act.element}</span><span className="what r">{t('drafts.line.rejected')}</span></div>
  }
  return (
    <button type="button" className="lc-line chk go" onClick={() => act.code && onOpen(act.code)}>
      <span className="code">{act.code}</span>{icon}<span className="grow">{act.element}</span>
      <span className={`what ${act.kind === 'edited' ? 'e' : 'a'}`}>{t(act.kind === 'edited' ? 'drafts.line.edited' : 'drafts.line.accepted')}</span>
    </button>
  )
}
