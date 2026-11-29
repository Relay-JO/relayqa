/**
 * The open check (docs/design-system.md § 9.3): one column in the middle under the round's strip, the way back to where
 * it was opened from, the bar that pins the check, its language and the moves, the steps, your result in the round in
 * view, its tickets, its history across rounds and the versions of its text, and the save at the window's bottom.
 *
 * "Fail" or "note" opens a ticket automatically, and "pass" closes the ones awaiting retest, on the server. The keyboard
 * runs the loop: 1 to 5 record the open step, Enter saves and goes on, Esc goes back.
 */
import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'

import { Badge, StatusBadge } from '../../../components/Badge'
import { CheckActForm, CheckActs, type CheckAct } from '../components/CheckActs'
import { CheckMenu } from '../components/CheckMenu'
import { Icon } from '../../../components/Icon'
import { KIND_ICON, KindIcon } from '../../../components/KindMark'
import { Hint } from '../../../components/Hint'
import { DataTable } from '../../../components/DataTable'
import { FoldEvent } from '../components/FoldEvent'
import { ImagePaste, Thumbs } from '../../../components/ImagePaste'
import { LanguageButton } from '../components/LanguageButton'
import { type Flash, useTreeScope } from '../../../components/Layout'
import { OpenLink } from '../../../components/OpenLink'
import { OpenShell } from '../../../components/OpenShell'
import { PrerequisitesLine } from '../components/PrerequisitesBand'
import { RefusalNote } from '../../../components/RefusalNote'
import { RoundChoice } from '../../../components/RoundChoice'
import { RoundStrip, type StripView } from '../../../components/RoundStrip'
import { Select } from '../../../components/Select'
import type { MessageKey } from '../../../i18n/en'
import { useLanguage } from '../../../i18n/language'
import { PopupMenu } from '../../../components/PopupMenu'
import { fmtDateTime, fmtShort } from '../../../lib/format'
import { libraryPath } from '../../../lib/library'
import { useMoreRounds } from '../../../lib/moreRounds'
import { stepList, stepsLabel } from '../../../lib/steps'
import { groupLabel, useStripLine } from '../../../components/StripLine'
import { heldBy, placesAround, placesOf, type StripMove, type StripPlace } from '../../../lib/strip'
import { useProject } from '../../../lib/ProjectContext'
import { useSession } from '../../../lib/SessionContext'
import { toneClass } from '../../../lib/tone'
import type { CheckDetail, CheckVersion, Lookup, Lookups, TicketKind, TicketRow, Result, ResultIn, ResultSaved, Step } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'
import { useLoad } from '../../../lib/useLoad'
import { type Direction, useDirection } from '../../../lib/useDirection'
import { type AfterSave, type ResultForm, useResultForm } from '../lib/useResultForm'
import { openFrom, useHere, useWayBack, type OpenState, type Origin } from '../../../lib/wayBack'
import { pathOf } from '../../../lib/pages'

const RESULT_ICONS: Record<Lookups['results'][number]['code'], string> = { pass: 'ti-check', fail: 'ti-x', note: 'ti-alert-triangle', na: 'ti-minus', unclear: 'ti-help', blocked: 'ti-lock' }

/** The results the keys 1 to 5 record on the open step, in that order. */
const KEY_RESULTS = ['pass', 'fail', 'note', 'na', 'unclear']

/** The fields where a key types, not records. */
const FIELD = /^(INPUT|TEXTAREA|SELECT)$/

/** What stands in the way of Enter saving: a dialog, a menu or a list open on the page. */
const OPEN_POPUP = '[role="dialog"], [role="menu"], [role="listbox"]'

/** Return whether Enter saves from the element in focus: none, or a choice just pressed (a result, a severity, a kind). */
function savesFrom(focused: Element | null): boolean {
  return !focused || focused === document.body || (focused.tagName === 'BUTTON' && !!focused.closest('.check-body .seg'))
}

/** The element at the top of the view when the language changes, its distance from the top, and the column's height. */
interface HeldPlace { key: string; off: number; height: number }

/** Return the element under the strip and the pinned bar, with its distance from the top, before the language changes. */
function holdPlace(): HeldPlace | null {
  const top = (document.querySelector('.open-pin.show .open-pin-bar') ?? document.querySelector('.open-strip'))?.getBoundingClientRect().bottom ?? 0
  const el = [...document.querySelectorAll<HTMLElement>('.open-focus [data-anchor]')].find((x) => x.getBoundingClientRect().bottom > top + 4)
  const column = document.querySelector<HTMLElement>('.open-focus')
  return el && column ? { key: el.dataset.anchor ?? '', off: el.getBoundingClientRect().top, height: column.offsetHeight } : null
}

/** Put the held element back at its distance from the top; a shorter column keeps its height, so nothing jumps up. */
function placeBack(held: HeldPlace) {
  const column = document.querySelector<HTMLElement>('.open-focus')
  if (column && column.offsetHeight < held.height) column.style.minHeight = `${held.height}px`
  const el = document.querySelector(`.open-focus [data-anchor="${held.key}"]`)
  const content = document.querySelector('.shell-content')
  if (el && content) content.scrollTop += el.getBoundingClientRect().top - held.off
}

/** The check page. The code comes from the URL. */
export function CheckPage() {
  const { code = '' } = useParams()
  const { api, slug } = useProject()
  const { t } = useLanguage()
  const { scope, setScope } = useTreeScope()
  // the load sends the switch as it stands, and is not keyed by it: a move of the switch reads the line alone;
  // `sent` is the switch the answer drawn was read in
  const latestScope = useRef(scope)
  latestScope.current = scope
  const sent = useRef(scope)
  const { data, error } = useLoad('GET /api/p/{slug}/checks/{code}', { path: { slug, code } }, (parts) => {
    sent.current = latestScope.current
    return { ...parts, query: { scope: sent.current } }
  })
  // the page stays mounted while the person moves between checks, so the search lives as long as the open view
  const [typed, setTyped] = useState('')
  const line = useStripLine(data?.code, data?.strip_line, sent.current, scope)
  // the check a move's read found past the line's branch, so the body slides the way the move went
  const [jump, setJump] = useState<{ from: string; code: string; way: 'prev' | 'next' } | null>(null)
  /** A read of the check at an index of a branch, for a click: among the line's tiles, or (`held`) the round's. */
  const readAt = (way: 'prev' | 'next', node: number, offset: number, held = false) => async () => {
    // a check of another branch is one the round holds: under All the line's reads hold those it leaves out too
    // the moves read in the scope of the line drawn: while a switch's answer is on its way, the line's is the old one
    const shown = line.scope
    const page = await api.tilePage(node, { scope: held && shown === 'all' ? 'round' : shown, offset, limit: 1 })
    const found = page.tiles[0]?.code ?? null
    if (found && data) setJump({ from: data.code, code: found, way })
    return found
  }
  const moves = data ? movesOf(data, line, line.scope, t, readAt) : null
  const neighbour = (way: 'prev' | 'next') => {
    const move = moves?.[way].to
    return typeof move === 'string' ? move : jump && data && jump.from === data.code && jump.way === way ? jump.code : null
  }
  const direction = useDirection(data ? { code: data.code, prev_code: neighbour('prev'), next_code: neighbour('next') } : null)
  if (error) return <div className="error-box">{error}</div>
  // moving to another check keeps the page drawn until the next one is read: the shell stays, and the body slides
  if (!data || !moves) return <div className="loading">{t('common.loading')}</div>
  // the map's choice slides the body the way the place stands from the open check's, in the round's order
  const order = placesOf(data.strip).map(({ row }) => row.id)
  const toPlace = (node: number) => readAt(order.indexOf(node) < order.indexOf(data.node_id) ? 'prev' : 'next', node, 0, true)
  return <CheckView c={data} direction={direction} view={{
    sections: data.strip, line, scope, setScope, typed, setTyped, moves, position: positionOf(data, line),
    node: data.node_id, toPlace,
  }} />
}

/** Return a branch's name in the strip: a section's own checks by the section's; another section's after its name. */
function placeName(place: StripPlace, section: number | null): string {
  if (place.row.own) return place.section.title
  return place.section.id === section ? groupLabel(place) : `${place.section.title} › ${groupLabel(place)}`
}

/**
 * Return where the moves lead (design-system.md § 9.3) and what each says on hover. The check's: along the line's checks the round
 * holds, as they stand in its branch; past a window's end, the check there, read on the click; at the branch's first or
 * last check, the last or first check of the branch before or after it in the scope, read on the click. A check the line
 * does not hold (another branch shown, or one the scope leaves out) moves along its branch, as the server says. The
 * branch's: the first check of the branch before or after it in the scope, read on the click; none with no round in view.
 *
 * @param readAt - a read of the check at an index of a branch, for the click: among the line's tiles, or (`held`)
 *   among the checks the round holds there, the scope's.
 */
function movesOf(c: CheckDetail, line: StripView['line'], scope: StripView['scope'], t: ReturnType<typeof useLanguage>['t'],
  readAt: (way: 'prev' | 'next', node: number, offset: number, held?: boolean) => () => Promise<string | null>): StripView['moves'] {
  const titles = new Map(line.tiles.map(([, tile]) => [tile.code, tile.title]))
  /** A move to a code: its title when the line holds it; an end with none. */
  const toCode = (way: 'prev' | 'next', code: string | null): StripMove => {
    if (code === null) return { to: null, hint: t(way === 'prev' ? 'strip.move.firstCheck' : 'strip.move.lastCheck') }
    const title = titles.get(code)
    return { to: code, hint: title === undefined ? t(way === 'prev' ? 'open.previous' : 'open.next') : t(way === 'prev' ? 'strip.move.prev' : 'strip.move.next', { code, title }) }
  }
  if (c.strip.length === 0) return { prev: toCode('prev', c.prev_code), next: toCode('next', c.next_code), prevBranch: null, nextBranch: null }
  // the open check's section, as the strip's places hold it
  const section = placesOf(c.strip).find(({ row }) => row.id === c.node_id)?.section.id ?? null
  const beside = placesAround(c.strip, scope, c.node_id)
  /** A move to the branch before or after: its first check in the scope, read on the click. */
  const toBranch = (way: 'prev' | 'next', to: StripPlace | null): StripMove => {
    if (!to) return { to: null, hint: t(way === 'prev' ? 'strip.move.firstBranch' : 'strip.move.lastBranch') }
    const words = { place: placeName(to, section), n: heldBy(to.row, scope) }
    return { to: readAt(way, to.row.id, 0, true), hint: to.section.id === section
      ? t(way === 'prev' ? 'strip.move.prevBranch' : 'strip.move.nextBranch', words)
      : t(way === 'prev' ? 'strip.move.prevSection' : 'strip.move.nextSection', words) }
  }
  const branches = { prevBranch: toBranch('prev', beside.prev), nextBranch: toBranch('next', beside.next) }
  // past the branch's ends in the scope: the last check of the branch before, the first of the branch after
  const prevPast: StripMove = beside.prev
    ? { to: readAt('prev', beside.prev.row.id, heldBy(beside.prev.row, scope) - 1, true), hint: t('strip.move.prevIn', { place: placeName(beside.prev, section) }) }
    : toCode('prev', null)
  const nextPast: StripMove = beside.next
    ? { to: readAt('next', beside.next.row.id, 0, true), hint: t('strip.move.nextIn', { place: placeName(beside.next, section) }) }
    : toCode('next', null)
  const spot = spotOf(c, line)
  if (spot === null) return { prev: toCode('prev', c.prev_code), next: toCode('next', c.next_code), ...branches }
  if (spot.outside !== null) {
    // the scope leaves the open check out: the moves lead to the scope's checks around the place it would take
    const held = new Map(line.tiles)
    const at = (way: 'prev' | 'next', index: number): StripMove => {
      const tile = held.get(index)
      return tile ? toCode(way, tile.code) : { to: readAt(way, c.node_id, index), hint: t(way === 'prev' ? 'strip.move.prevRead' : 'strip.move.nextRead') }
    }
    return { prev: spot.outside > 0 ? at('prev', spot.outside - 1) : prevPast, next: spot.outside < spot.total ? at('next', spot.outside) : nextPast, ...branches }
  }
  const first = line.tiles[0][0]
  const last = line.tiles[line.tiles.length - 1][0]
  const before = line.tiles.slice(0, spot.at).filter(([, tile]) => tile.in_round).at(-1)?.[1].code
  const after = line.tiles.slice(spot.at + 1).find(([, tile]) => tile.in_round)?.[1].code
  const prev: StripMove = before ? toCode('prev', before)
    : first > 0 ? { to: readAt('prev', c.node_id, first - 1), hint: t('strip.move.prevRead') } : prevPast
  const next: StripMove = after ? toCode('next', after)
    : last + 1 < spot.total ? { to: readAt('next', c.node_id, last + 1), hint: t('strip.move.nextRead') } : nextPast
  return { prev, next, ...branches }
}

/**
 * Return where the open check stands in the line: `at`, its place among the tiles held; or `outside`, under Mine or Pool
 * when the scope leaves it out, how many of the scope's checks stand before it; null when the line
 * does not show its branch or is still read, and the moves and the position are the server's.
 */
function spotOf(c: CheckDetail, line: StripView['line']): { at: number; outside: null; total: number } | { at: null; outside: number; total: number } | null {
  if (line.node !== c.node_id || line.total === null) return null
  const at = line.tiles.findIndex(([, tile]) => tile.code === c.code)
  if (at >= 0) return { at, outside: null, total: line.total }
  return line.before !== null && line.scope !== 'all' ? { at: null, outside: line.before, total: line.total } : null
}

/** Return "n of N" in the scope the line holds; null when the scope leaves the open check out; the server's without the line. */
function positionOf(c: CheckDetail, line: StripView['line']): StripView['position'] {
  const spot = spotOf(c, line)
  if (spot === null) return { n: c.position, total: c.siblings_total }
  return spot.at === null ? null : { n: line.tiles[spot.at][0] + 1, total: spot.total }
}

/** The page content. */
function CheckView({ c, direction, view }: { c: CheckDetail; direction: Direction; view: StripView }) {
  const { slug, boot } = useProject()
  const { t } = useLanguage()
  const navigate = useNavigate()
  const current = useLocation().state as Partial<OpenState> | null
  const round = boot.round_in_view
  const way = useWayBack({ to: pathOf('round', { slug }), label: round ? t('rounds.roundN', { number: round.number }) : t('nav.round'), icon: 'ti-layout-grid', scroll: 0 }, c.code)
  const here = useHere(c.code, 'ti-checkbox')
  const place = { slug, section: c.crumbs[0].id, node: c.node_id }

  /** After a save: the next check with the way back kept, or back where the check was opened from; the toast either way. */
  const onSaved = (out: ResultSaved, after: AfterSave) => {
    const flash: Flash = { code: c.code, result: out.result.result, changes: out.ticket_changes }
    // the destination comes from the save's answer itself, computed after this check became tested
    if (after === 'next' && out.next_target) navigate(pathOf('check', { slug, code: out.next_target.code }), { state: { ...openFrom(here(), current, true), flash } })
    else way.goBack({ flash, place })
  }
  const form = useResultForm(c, onSaved)
  const held = useRef<HeldPlace | null>(null)
  const pickedId = form.picked?.product_language.id ?? null
  useLayoutEffect(() => {
    if (held.current) placeBack(held.current)
    held.current = null
  }, [pickedId])
  // the height a language switch held is the last check's: another check takes its own
  useLayoutEffect(() => {
    document.querySelector<HTMLElement>('.open-focus')?.style.removeProperty('min-height')
  }, [c.code])
  /** Switch the language, keeping the element at the top of the view in its place. */
  const switchLanguage = (id: number) => {
    held.current = holdPlace()
    form.pickLanguage(id)
  }
  const primary: AfterSave = c.next_target ? 'next' : 'exit'
  useCheckKeys(form, primary)

  /** Open the check in the library, editing; the library returns here, to this check, after Save, Cancel or Esc. */
  const edit = () => navigate(libraryPath(slug, { place: c.node_id, check: c.code, edit: true }), { state: openFrom(here(), current, false) })
  const several = form.languages.length > 1
  const acts = <OpenActs onClose={() => way.goBack({ place })} />

  return (
    <OpenShell back={way} moveKey={c.code} direction={direction}
      strip={<RoundStrip view={view} here={c.code} next={c.next_target?.code ?? null} running={round?.status === 'running'} origin={here} />}
      pin={<>
        <span className="code">{c.code}</span><b className="check-pin-title">{c.current.element}</b>
        {several ? <LanguageButton languages={form.languages} pickedId={pickedId} onPick={switchLanguage} where="pin" />
          : form.languages.length === 1 && <span className="check-pin-one"><Icon name="ti-language" /><bdi>{form.languages[0].product_language.name}</bdi></span>}
        {acts}
      </>}
      head={<CheckHead c={c} form={form} here={here}
        acts={<OpenActs onClose={() => way.goBack({ place })} menu={<CheckMenu check={c} onEdit={edit} />} />} />}
      foot={form.recording ? <SaveFoot c={c} form={form} place={way.back.label} /> : undefined}>
      <div className="check-body">
        <PrerequisitesLine groups={c.prerequisites} />
        {several && (
          <div className="check-lang-row" data-anchor="lang">
            <span className="field-label">{t('check.language.label')}</span>
            <LanguageButton languages={form.languages} pickedId={pickedId} onPick={switchLanguage} where="page" />
            <div className="hint-line">{t('check.language.hint')}</div>
          </div>
        )}
        <CheckSteps c={c} form={form} />
        <ResultCard c={c} form={form} />
        {form.earlier.length > 0 && <EarlierResults results={form.earlier} currentVersion={c.current.version} />}
        <div className="check-refs" data-anchor="refs">
          <TicketsCard c={c} here={here} />
          {/* another check's page starts its history again */}
          <HistoryCard key={c.code} c={c} />
          {c.versions.length > 1 && <Versions versions={c.versions} />}
        </div>
      </div>
    </OpenShell>
  )
}

/**
 * Record the open step with 1 to 5 and press the primary save with Enter.
 *
 * A key in a field types; Enter in a text area breaks the line; with a menu, a list or a dialog open the key is theirs.
 * Enter saves from nothing focused or from a choice the person just pressed (a result, a severity, a kind); on any other
 * link or button (the way back, a tile, the moves, a fold) it does what that one does (the review of 2026-10-19).
 */
function useCheckKeys(form: ResultForm, primary: AfterSave) {
  const latest = useRef({ form, primary })
  latest.current = { form, primary }
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey) return
      const { form: f, primary: go } = latest.current
      const focused = document.activeElement
      const typing = focused instanceof HTMLElement && (FIELD.test(focused.tagName) || focused.isContentEditable)
      if (typing || document.querySelector(OPEN_POPUP)) return
      const picked = KEY_RESULTS[Number(e.key) - 1]
      const step = Math.min(...f.openSteps)
      if (picked && f.scenario && f.recording && Number.isFinite(step)) {
        e.preventDefault()
        f.pickStep(step, picked)
      } else if (e.key === 'Enter' && f.canSave && savesFrom(focused)) {
        e.preventDefault()
        void f.save(go)
      }
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [])
}

/** The acts of the head and the pinned bar: the menu in the head, and close; the moves stand in the strip. */
function OpenActs({ menu, onClose }: { menu?: ReactNode; onClose: () => void }) {
  const { t } = useLanguage()
  return (
    <span className="open-acts">
      {menu}
      <button type="button" className="icon-btn" aria-label={t('open.close')} onClick={onClose}><Icon name="ti-x" /></button>
    </span>
  )
}

/** The head: the line of facts above the title, the title with its acts at the line's end, then the facts under it. */
function CheckHead({ c, form, here, acts }: { c: CheckDetail; form: ResultForm; here: () => Origin; acts: ReactNode }) {
  const { slug, boot, label, nameOf } = useProject()
  const { t, lang } = useLanguage()
  const { me } = useSession()
  const v = c.current
  // the form a check's act opened under the facts line, and the take's command, whose refusal stands there too
  const [act, setAct] = useState<CheckAct>(null)
  const command = useCommand()
  const { setRefusal } = command
  // another check: its form closed, and a refused take of the one before no longer said under its facts
  useEffect(() => {
    setAct(null)
    setRefusal(null)
  }, [c.code, setRefusal])
  const holder = !form.running || form.outOfScope ? null
    : c.holder_id === null ? t('check.inPool')
      : c.holder_id === me?.id ? t('check.inYourQueue')
        : t('check.inQueueOf', { name: boot.people.find((p) => p.id === c.holder_id)?.name ?? '' })
  return (
    <>
      <div className="check-head">
        <div className="grow">
          <div className="check-path">{t('check.pathLine', {
            path: c.crumbs.map((crumb) => crumb.title).join(' › '), kind: form.scenario ? t('check.scenario') : t('check.field'),
            type: nameOf(label('check_types', v.check_type)) ?? '', n: c.position, total: c.siblings_total, v: v.version,
          })}</div>
          <h2><span className="code">{c.code}</span> · {v.element}
            {!c.is_active && <span className="badge t-warning ms">{t('common.disabled')}</span>}</h2>
        </div>
        {acts}
      </div>
      <div className="check-facts">
        {c.tickets.map((i) => (
          <OpenLink key={i.code} to={pathOf('ticket', { slug, code: i.code })} here={here}>
            <KindIcon kind={i.kind} /><span className="code">{i.code}</span><StatusBadge status={i.status} reason={i.close_reason} />
            {i.step_no !== null && i.step_no !== undefined && <span className="muted">{t('check.fromStep', { steps: stepsLabel(i.step_no, i.joined_steps, t) })}</span>}
          </OpenLink>
        ))}
        {c.current_result && <span><Icon name="ti-calendar-check" />{t('check.lastTested', { at: fmtDateTime(c.current_result.tested.at, lang), by: c.current_result.tested.by, round: c.current_result.round_number })}</span>}
        {form.languages.length === 1 && <span><Icon name="ti-language" />{c.languages === 'all' ? t('check.language.every') : t('check.language.only', { name: form.languages[0].product_language.name })}</span>}
        {holder && <span><Icon name="ti-user" />{holder}</span>}
        {holder && form.running && <CheckActs c={c} round={form.running} command={command} onOpen={setAct} />}
      </div>
      {form.running && <CheckActForm c={c} round={form.running} act={act} command={command} onClose={() => setAct(null)} />}
    </>
  )
}

/** The steps: a scenario's foldable cards, or a field check's one card. */
function CheckSteps({ c, form }: { c: CheckDetail; form: ResultForm }) {
  const { t } = useLanguage()
  const v = c.current
  const live = form.running && c.is_active && c.place_is_live && form.mayRecord
  if (!form.scenario) {
    return (
      <div className="card" data-anchor="field">
        {v.steps.map((s) => (
          <div key={s.step_no}>
            <h2><Icon name="ti-list-numbers" />{t('check.whatToDo')}</h2>
            <div className="note-box pre-line">{s.action}</div>
            <h2 className="mt"><Icon name="ti-target" />{t('check.expected')}</h2>
            <div className="note-box pre-line">{s.expected}</div>
          </div>
        ))}
      </div>
    )
  }
  return (
    <StepCards steps={v.steps} results={form.steps} notes={form.stepNotes} open={form.openSteps} onToggle={form.toggleStep}
      onPick={live ? form.pickStep : null} keyed={form.recording ? Math.min(...form.openSteps) : null}
      opens={form.stepOpens} kinds={form.stepKinds} severities={form.stepSeverities} severitiesFor={form.severitiesFor}
      joinOf={form.joinOf} joinedTo={form.joinedTo} joinable={form.joinable} onJoin={live ? form.joinTo : null}
      onOpening={live ? (n, field, code) => (field === 'kind'
        ? form.setStepKinds((p) => ({ ...p, [n]: code as NonNullable<ResultIn['ticket_kind']> }))
        : form.setStepSeverities((p) => ({ ...p, [n]: code }))) : null}
      onNote={(stepNo, text) => form.setStepNotes((prev) => ({ ...prev, [stepNo]: text }))} />
  )
}

/** What a ticket of the result card's line opens in, by its kind: for one step, then for steps joined; "ticket" before a note's kind is picked. */
const OPENS_IN: Record<NonNullable<ResultIn['ticket_kind']> | 'ticket', [MessageKey, MessageKey]> = {
  bug: ['check.opensBug', 'check.opensJoinedBug'],
  enhancement: ['check.opensEnhancement', 'check.opensJoinedEnhancement'],
  ticket: ['check.opensTicket', 'check.opensJoinedTicket'],
}

/** Your result in the round in view: the notes by the check's state, the result's buttons, its hints, and its fields. */
function ResultCard({ c, form }: { c: CheckDetail; form: ResultForm }) {
  const { slug, boot, label, nameOf } = useProject()
  const { t, tn, lang } = useLanguage()
  const { running, round, picked, recorded, scenario, outOfScope, mayRecord } = form
  // why a live check of the round shows no form: it waits for a take, it is a colleague's, or one is no tester
  const notRecording = !running || !c.is_active || !c.place_is_live || outOfScope || mayRecord ? null
    : c.allowed_actions.includes('take_part') ? t('check.takeToRecord')
      : c.holder_id !== null ? t('check.heldBy', { name: boot.people.find((p) => p.id === c.holder_id)?.name ?? '' })
        : t('check.testerOnly')
  return (
    <div className="card" data-anchor="result">
      <h2><Icon name="ti-pencil" />{running
        ? picked ? t('check.yourResultIn', { number: running.number, language: picked.product_language.name }) : t('check.yourResult', { number: running.number })
        : t('check.result')}</h2>
      {form.textChanged && (
        <div className="note-box small text-changed" role="note">
          <Icon name="ti-refresh" /> {t('check.textChanged', { from: recorded!.check_version, arrow: t('common.arrow'), to: c.current.version })}
          {' '}<ChangeReasonText version={c.versions.find((v) => v.version === c.current.version)} />
        </div>
      )}
      {running && mayRecord && c.block_lifted && (
        <div className="note-box small block-lifted" role="note">
          <Icon name="ti-lock-open" />{' '}
          {t('check.blockLifted', { code: c.block_lifted.ticket, at: fmtDateTime(c.block_lifted.at, lang) })}
        </div>
      )}
      {!round && boot.round_menu.running.length > 1 && <RoundChoice />}
      {!round && boot.round_menu.running.length <= 1 && <div className="note-box small">{t('check.noRound')} — <Link className="code" to={pathOf('releases', { slug })}>{t('check.startRound')}</Link> {t('check.toRecord')}</div>}
      {round && !running && <div className="note-box small">{t('round.view.closedNote', { number: round.number })}</div>}
      {running && !c.is_active && <div className="note-box small">{t('check.disabledNote')}</div>}
      {running && c.is_active && !c.place_is_live && <div className="note-box small">{t('check.placeDisabledNote')}</div>}
      {running && c.is_active && c.place_is_live && outOfScope && !c.not_in_round_languages && <div className="note-box small">{t('check.notInRound', { number: running.number })}</div>}
      {running && c.is_active && c.place_is_live && c.not_in_round_languages && <div className="note-box small">{t('check.notInRoundLanguages', { number: running.number })}</div>}
      {notRecording && <div className="note-box small">{notRecording}</div>}
      {form.recording && running && (
        <>
          <div className="seg">
            {boot.lookups.results.map((r) => (
              <Hint key={r.code} text={form.disallowed(r.code)}>
                <button className={`btn ${form.result === r.code ? `on ${toneClass(r.tone)}` : ''}`} aria-pressed={form.result === r.code} disabled={!!form.disallowed(r.code)}
                  onClick={() => form.pickResult(r.code)}>
                  <Icon name={RESULT_ICONS[r.code]} />{nameOf(r)}</button>
              </Hint>
            ))}
          </div>
          {form.worstStep !== null && (
            <div className="hint-line" role="note" aria-label={t('check.worstStep')}>
              {t('check.worstLine', { step: t('check.stepN', { n: form.worstStep }), result: nameOf(label('results', form.steps[form.worstStep])) ?? '' })}
              {scenario && !form.allSteps ? ` · ${t('check.passNeedsAll')}` : ''}
              {scenario && !form.anyFailed ? ` · ${t('check.failNeedsOne')}` : ''}
            </div>
          )}
          {form.openingsLine.length > 0 && (
            <div className="hint-line" role="note">
              <Icon name="ti-ticket" />{' '}
              {tn('check.saveOpens', form.openingsLine.length, { list: form.openingsLine.map((o) => t(OPENS_IN[o.kind ?? 'ticket'][o.steps.length > 1 ? 1 : 0], {
                steps: o.steps.length > 1 ? t('ticket.atSteps', { steps: stepList(o.steps, t) }) : t('ticket.atStep', { n: o.steps[0] }),
              })).join(t('check.saveOpensJoin')) })}
            </div>
          )}
          {form.languagesLeft > 0 && form.languages.length > 1 && (
            <div className="hint-line" role="note">
              {t('check.language.partial', { number: running.number, done: form.languages.length - form.languagesLeft, left: form.languagesLeft })}
            </div>
          )}
          {scenario && form.worstStep === null && (
            <div className="hint-line" role="note" aria-label={t('check.stepRule')}>
              {t('check.stepRuleText')}
            </div>
          )}
          {form.needsKind && (
            <>
              <span className="field-label req">{t('check.noteOpensTicket')}</span>
              {/* a note opens a bug or an enhancement; a feature comes from no check */}
              <div className="seg" role="group" aria-label={t('check.ticketKind')}>
                {boot.lookups.ticket_kinds.filter((k) => k.code !== 'feature').map((k) => (
                  <button key={k.code} className={`btn ${form.ticketKind === k.code ? `on ${toneClass(k.tone)}` : ''}`} aria-pressed={form.ticketKind === k.code}
                    onClick={() => form.setTicketKind(k.code as NonNullable<ResultIn['ticket_kind']>)}><Icon name={KIND_ICON[k.code as TicketKind]} />{nameOf(k)}</button>
                ))}
              </div>
            </>
          )}
          {form.showsSeverity && (!scenario || form.badStep === null) && (
            <>
              <span className="field-label">{t('filters.severity')} {form.needsSeverity && <span className="tone-text t-danger">{t('check.severityRequired')}</span>}</span>
              <div className="seg">
                {form.severitiesFor(form.result).map((s) => (
                  <button key={s.code} aria-pressed={form.severity === s.code}
                    className={`btn ${form.severity === s.code ? `on ${toneClass(s.tone === 'grey' ? 'amber' : s.tone)}` : ''} ${form.needsSeverity && !form.severity ? 'need' : ''}`}
                    onClick={() => form.setSeverity(form.severity === s.code ? null : s.code)}>{nameOf(s)}</button>
                ))}
              </div>
            </>
          )}
          {form.blockedResult && <BlockedPicker value={form.blockedBy} onChange={form.setBlockedBy} />}
          {form.unclear
            ? <span className="field-label req">{t('check.unclearQuestion')}</span>
            : form.blockedResult
              ? <span className="field-label req">{t('check.blocked.reason')}</span>
              : form.worseThanSteps
                ? <span className="field-label req">{t('check.worseQuestion')}</span>
                : <span className="field-label">{t('check.noteLabel')}</span>}
          <textarea aria-label={t('check.yourNote')} value={form.note} onChange={(e) => form.setNote(e.target.value)} />
          <span className="field-label">{t('check.attachments')}</span>
          {recorded && <Thumbs attachments={recorded.attachments} />}
          <ImagePaste value={form.images} onChange={form.setImages} />
          <RefusalNote box message={form.refusal?.message} />
        </>
      )}
    </div>
  )
}

/**
 * The save at the window's bottom: "Save and next" (or "Next branch") with Enter and "Save and back to <the place>";
 * with no check left for the person, one button, "Save and exit" or "Save" with the colleagues' queues named.
 *
 * @param place - the name of the place the check was opened from, where "back" returns.
 */
function SaveFoot({ c, form, place }: { c: CheckDetail; form: ResultForm; place: string }) {
  const { boot } = useProject()
  const { t } = useLanguage()
  const target = c.next_target
  // with no check left for the person, the line says whose queue holds the rest: each holder's codes and name
  const held = c.held_elsewhere
    .map((h) => t('check.heldList', { codes: h.codes.join(t('common.listSep')), name: h.name }))
    .join(t('common.listSep'))
  // saving here leaves this node: the button's label is short, and this full sentence is its hint and its name
  const otherBranch = target && !target.same_node ? t('check.saveNextBranchHint', { title: target.node_title }) : null
  const enter = <kbd className="check-key" aria-hidden>Enter</kbd>
  const disabled = !form.canSave
  return (
    <div className="check-foot">
      {target ? (
        <>
          <Hint text={otherBranch}>
            <button type="button" className={`btn ${otherBranch ? 'branch-next' : 'primary'}`} aria-label={otherBranch ?? undefined}
              disabled={disabled} onClick={() => void form.save('next')}>
              {target.same_node
                ? <><Icon name="ti-arrow-left" />{t('check.saveNext')} · <span className="code inherit">{target.code}</span></>
                : <><Icon name="ti-arrow-bar-to-left" />{t('check.saveNextBranch')}</>}
              {enter}
            </button>
          </Hint>
          <button type="button" className="btn" disabled={disabled} onClick={() => void form.save('back')}>
            <Icon name="ti-device-floppy" />{t('check.saveBack', { place })}
          </button>
        </>
      ) : (
        <button type="button" className="btn primary" disabled={disabled} onClick={() => void form.save('exit')}>
          {held ? <><Icon name="ti-device-floppy" />{t('check.save')}</> : <><Icon name="ti-section-exit" />{t('check.saveExit')}</>}
          {enter}
        </button>
      )}
      <span className="check-foot-hint">
        {!target ? (held ? t('check.hintExitHeld', { held }) : t('check.hintExit'))
          : !target.same_node ? t('check.hintOtherBranch')
            : t('check.hintNext')}
        {boot.away && <> <span className="check-foot-away">{t('check.saveMakesAvailable')}</span></>}
      </span>
    </div>
  )
}

/** The tickets of the check: each one, the one it sits under, and the ticket the check was added to verify. */
function TicketsCard({ c, here }: { c: CheckDetail; here: () => Origin }) {
  const { slug } = useProject()
  const { t } = useLanguage()
  return (
    <div className="card">
      <h2><Icon name="ti-list-check" />{t('check.relatedTickets')}</h2>
      {c.tickets.length === 0 && !c.related_ticket && <div className="empty">{t('check.noTickets')}</div>}
      {c.tickets.map((i) => (
        <OpenLink key={i.code} to={pathOf('ticket', { slug, code: i.code })} here={here} className="note-box link-box">
          {i.parent_code && <span className="muted small">↳ {t('check.under', { code: i.parent_code })} · </span>}
          <span className="code">{i.code}</span> · {i.title}<br />
          <span className="below"><StatusBadge status={i.status} reason={i.close_reason} /></span>
        </OpenLink>
      ))}
      {c.related_ticket && (
        <p className="small muted">{t('check.addedToVerify')} <OpenLink className="code" to={pathOf('ticket', { slug, code: c.related_ticket.code })} here={here}>{c.related_ticket.code}</OpenLink></p>
      )}
    </div>
  )
}

/** The check across rounds: each round's result, the text's version it was on, and its date. */
function HistoryCard({ c }: { c: CheckDetail }) {
  const { t, lang } = useLanguage()
  const { api } = useProject()
  // the rounds "More rounds" read under the page's newest ones; they stay open after a write
  const later = useMoreRounds('GET /api/p/{slug}/checks/{code}', (code: string, offset: number) => api.checkHistory(code, offset),
    () => c.history.length)
  const rows = [...c.history, ...later.rows]

  return (
    <div className="card">
      <h2><Icon name="ti-history" />{t('check.history')}</h2>
      <DataTable rows={rows} rowKey={(h) => h.round_id} columns={[
        { key: 'round', header: t('nav.round'), kind: 'num', cell: (h) => h.round_number },
        { key: 'result', header: t('check.result'), kind: 'badge', cell: (h) => <Badge kind="results" code={h.result?.result} empty={t('check.untested')} /> },
        { key: 'version', header: t('check.versionCol'), kind: 'num', cell: (h) => <span className="small muted">{h.result ? h.result.check_version : '—'}</span> },
        { key: 'date', header: t('check.date'), kind: 'date', cell: (h) => <span className="small muted">{fmtShort(h.result?.tested.at, lang)}</span> },
      ]} />
      {c.history.length === 0 && <div className="empty">{t('check.noRounds')}</div>}
      {rows.length < c.history_total && (
        <div className="actions"><button type="button" className="btn sm" disabled={later.reading !== null} onClick={() => void later.more(c.code)}>{t('check.moreRounds')}</button></div>
      )}
      <p className="small muted mt-sm">{t('check.historyNote')}</p>
    </div>
  )
}

/**
 * A scenario's steps, each a foldable card.
 *
 * A folded one shows its number, its text's first line, a mark when it has a note, and its result. A step with a result
 * gets its own note field. A step that opens a ticket asks its severity, and a step with a note its kind.
 *
 * @param onPick - record a step's result; empty means no recording now.
 * @param keyed - the step the keys 1 to 5 record, whose buttons show their key; none when the keys record nothing.
 * @param onOpening - record the kind or the severity of the ticket a step opens; empty means no recording now.
 * @param severitiesFor - the severities a step's result offers.
 * @param joinOf - the host of a step: the earlier step whose ticket it joins, null when it opens its own.
 * @param joinedTo - the steps that joined a step's ticket.
 * @param joinable - the earlier steps whose ticket a step may join.
 * @param onJoin - join a step to a host's ticket, or split it out with null; empty means no recording now.
 */
function StepCards({ steps, results, notes, open, onToggle, onPick, keyed, onNote, opens, kinds, severities, severitiesFor, onOpening, joinOf, joinedTo, joinable, onJoin }: {
  steps: Step[]
  results: Record<number, string>
  notes: Record<number, string>
  open: Set<number>
  onToggle: (stepNo: number) => void
  onPick: ((stepNo: number, code: string) => void) | null
  keyed: number | null
  onNote: (stepNo: number, text: string) => void
  opens: (stepNo: number) => boolean
  kinds: Record<number, string>
  severities: Record<number, string>
  severitiesFor: (code: string | null) => Lookup[]
  onOpening: ((stepNo: number, field: 'kind' | 'severity', code: string) => void) | null
  joinOf: (stepNo: number) => number | null
  joinedTo: (stepNo: number) => number[]
  joinable: (stepNo: number) => number[]
  onJoin: ((stepNo: number, host: number | null) => void) | null
}) {
  const { boot, nameOf } = useProject()
  const { t } = useLanguage()
  return (
    <div className="step-cards">
      {steps.map((s) => {
        const isOpen = open.has(s.step_no)
        const title = t('check.stepN', { n: s.step_no })
        return (
          <section key={s.step_no} className={`card step-card ${isOpen ? 'open' : ''}`} aria-label={title} data-anchor={`step-${s.step_no}`}>
            {/* the head folds the card; the join's pill sits beside it, so pressing the pill folds nothing (design-system.md § 9.3) */}
            <div className="step-head-row">
              <button type="button" className="step-head" aria-expanded={isOpen} onClick={() => onToggle(s.step_no)}>
                <Icon name={isOpen ? 'ti-chevron-up' : 'ti-chevron-down'} />
                <b>{title}</b>
                <span className="step-name">{s.action.split('\n')[0]}</span>
                {!isOpen && notes[s.step_no]?.trim() && <Icon name="ti-note" className="muted" label={t('check.stepHasNote')} />}
              </button>
              {onJoin && <JoinPill stepNo={s.step_no} host={joinOf(s.step_no) ?? undefined} joined={joinedTo(s.step_no)}
                hosts={joinable(s.step_no)} notes={notes} onJoin={onJoin} />}
              <Badge kind="results" code={results[s.step_no]} empty={t('check.notRecorded')} />
            </div>
            {isOpen && (
              <div className="step-body">
                <h2><Icon name="ti-list-numbers" />{t('check.whatToDo')}</h2>
                <div className="note-box pre-line">{s.action}</div>
                <h2 className="mt"><Icon name="ti-target" />{t('check.expected')}</h2>
                <div className="note-box pre-line">{s.expected}</div>
                {onPick && (
                  <div className="seg mt-sm">
                    {boot.lookups.results.filter((r) => r.code !== 'blocked').map((r) => (
                      <button key={r.code} className={`btn sm ${results[s.step_no] === r.code ? `on ${toneClass(r.tone)}` : ''}`} aria-pressed={results[s.step_no] === r.code}
                        onClick={() => onPick(s.step_no, r.code)}>
                        {s.step_no === keyed && KEY_RESULTS.includes(r.code) && <kbd className="check-key" aria-hidden>{KEY_RESULTS.indexOf(r.code) + 1}</kbd>}{nameOf(r)}</button>
                    ))}
                  </div>
                )}
                {onPick && results[s.step_no] && (
                  <>
                    <span className="field-label">{t('check.stepNote')}</span>
                    <textarea aria-label={t('check.stepNote')} value={notes[s.step_no] ?? ''}
                      autoFocus={results[s.step_no] !== 'pass' && !notes[s.step_no]}
                      onChange={(e) => onNote(s.step_no, e.target.value)} />
                  </>
                )}
                {onJoin && joinOf(s.step_no) !== null && (
                  <div className="join-box" role="note">
                    <div><Icon name="ti-link" />{t('check.inStepsTicket', { n: joinOf(s.step_no)! })}</div>
                    <div className="join-quote"><b>{t('check.stepN', { n: joinOf(s.step_no)! })}:</b> {notes[joinOf(s.step_no)!]?.trim() || '—'}</div>
                    <button type="button" className="join-split" onClick={() => onJoin(s.step_no, null)}>{t('check.splitIt')}</button>
                  </div>
                )}
                {onOpening && opens(s.step_no) && joinOf(s.step_no) === null && (
                  <>
                    {results[s.step_no] === 'note' && (
                      <>
                        <span className="field-label req">{t('check.noteOpensTicket')}</span>
                        <div className="seg" role="group" aria-label={t('check.stepTicketKind', { n: s.step_no })}>
                          {boot.lookups.ticket_kinds.filter((k) => k.code !== 'feature').map((k) => (
                            <button key={k.code} className={`btn sm ${kinds[s.step_no] === k.code ? `on ${toneClass(k.tone)}` : ''}`}
                              aria-pressed={kinds[s.step_no] === k.code} onClick={() => onOpening(s.step_no, 'kind', k.code)}>{nameOf(k)}</button>
                          ))}
                        </div>
                      </>
                    )}
                    <span className="field-label req">{t('filters.severity')}</span>
                    <div className="seg" role="group" aria-label={t('check.stepSeverity', { n: s.step_no })}>
                      {severitiesFor(results[s.step_no] ?? null).map((sv) => (
                        <button key={sv.code} className={`btn sm ${severities[s.step_no] === sv.code ? 'on t-warning' : ''}`}
                          aria-pressed={severities[s.step_no] === sv.code} onClick={() => onOpening(s.step_no, 'severity', sv.code)}>{nameOf(sv)}</button>
                      ))}
                    </div>
                  </>
                )}
                {!onPick && notes[s.step_no]?.trim() && (
                  <>
                    <h2 className="mt"><Icon name="ti-note" />{t('check.stepNote')}</h2>
                    <div className="note-box pre-line">{notes[s.step_no]}</div>
                  </>
                )}
              </div>
            )}
          </section>
        )
      })}
    </div>
  )
}

/**
 * The pill in a bad step's head (design-system § 9.3): "Same cause as step 3" on a joined step, "With step 5" on its
 * host, and otherwise "New ticket", whose menu joins the step to an earlier bad step's ticket; nothing with none.
 *
 * @param host - the step whose ticket this one joined; none when it opens its own.
 * @param joined - the steps that joined this one's ticket.
 * @param hosts - the earlier steps it may join (`joinable`).
 */
function JoinPill({ stepNo, host, joined, hosts, notes, onJoin }: {
  stepNo: number
  host: number | undefined
  joined: number[]
  hosts: number[]
  notes: Record<number, string>
  onJoin: (stepNo: number, host: number | null) => void
}) {
  const { t } = useLanguage()
  const button = useRef<HTMLButtonElement>(null)
  const [at, setAt] = useState<{ x: number; y: number } | null>(null)
  if (host !== undefined) return <span className="join-link on"><Icon name="ti-link" />{t('check.sameCauseAs', { n: host })}</span>
  if (joined.length) {
    return <span className="join-link on"><Icon name="ti-link" />
      {t(joined.length > 1 ? 'check.withSteps' : 'check.withStep', { steps: stepList(joined, t) })}</span>
  }
  if (!hosts.length) return null
  /** Open the menu under the pill, its start edge on the pill's. */
  const open = () => {
    const box = button.current!.getBoundingClientRect()
    const rtl = getComputedStyle(button.current!).direction === 'rtl'
    setAt({ x: rtl ? box.right : box.left, y: box.bottom + 4 })
  }
  return (
    <>
      <button ref={button} type="button" className="join-link" aria-haspopup="menu" aria-expanded={at !== null} onClick={open}>
        <Icon name="ti-link" />{t('check.newTicket')}<Icon name="ti-chevron-down" />
      </button>
      {at && <PopupMenu {...at} heading={t('check.sameCauseAsLabel')} opener={button.current} onClose={() => setAt(null)}
        acts={hosts.map((m) => ({ icon: 'ti-link', label: `${t('check.stepN', { n: m })}: ${notes[m]?.trim() || '—'}`, onSelect: () => onJoin(stepNo, m) }))} />}
    </>
  )
}

/**
 * The open ticket a blocked check waits for: a pick among the project's open tickets, or none when the reason is the note.
 *
 * The tickets load when the "blocked" button is pressed, so a check page that never blocks asks for none. The server
 * accepts any open ticket, so the picker reads every kind.
 *
 * @param value - the code of the ticket picked; empty for none.
 */
function BlockedPicker({ value, onChange }: { value: string; onChange: (code: string) => void }) {
  const { api } = useProject()
  const { t } = useLanguage()
  const [open, setOpen] = useState<TicketRow[]>([])
  // any open ticket can block a check, a change or a feature as well as a bug: one read of every kind
  useEffect(() => {
    api.tickets({ kind: 'all', status: 'open' }).then((list) => setOpen(list.rows), () => setOpen([]))
  }, [api])
  return (
    <>
      <span className="field-label">{t('check.blocked.ticket')}</span>
      <Select label={t('check.blocked.ticket')} value={value} onChange={onChange} options={[
        { value: '', label: t('check.blocked.noTicket') },
        ...open.map((i) => ({ value: i.code, label: `${i.code} · ${i.title}` })),
        ...(value && !open.some((i) => i.code === value) ? [{ value, label: value }] : []),
      ]} />
    </>
  )
}

/** How many earlier results of the round show before the rest wait behind "more". */
const EARLIER_SHOWN = 3

/**
 * The earlier results of the round in view, newest first, each folded to its head.
 *
 * The latest result is the form above; these are the saves it replaced as the one that counts. One saved on an
 * older text than the check has now says so.
 *
 * @param currentVersion - the version of the check text today.
 */
function EarlierResults({ results, currentVersion }: { results: Result[]; currentVersion: number }) {
  const { t, lang } = useLanguage()
  const { slug, label } = useProject()
  const [all, setAll] = useState(false)
  const shown = all ? results : results.slice(0, EARLIER_SHOWN)
  return (
    <div className="card" data-anchor="earlier">
      <h2><Icon name="ti-history" />{t('check.earlier.title', { number: results[0].round_number })}</h2>
      <div className="timeline">
        {shown.map((r) => (
          <FoldEvent key={r.tested.at} tone={toneClass(label('results', r.result)?.tone)}
            head={<>
              <Badge kind="results" code={r.result} />
              {r.severity && <Badge kind="severities" code={r.severity} />}
              <span className="when">{fmtDateTime(r.tested.at, lang)} · {r.tested.by}</span>
              {r.check_version !== currentVersion && (
                <span className="badge t-warning ms"><Icon name="ti-refresh" />{t('check.earlier.olderText')}</span>
              )}
            </>}>
            {r.blocked_by && <div><Link className="code" to={pathOf('ticket', { slug, code: r.blocked_by })}>{t('check.blocked.byTicket', { code: r.blocked_by })}</Link></div>}
            {r.note && <div className="pre-line">{r.note}</div>}
            {r.steps.map((s) => (
              <div key={s.step_no} className="version-step">
                <b>{t('check.stepN', { n: s.step_no })}</b> <Badge kind="results" code={s.result} />
                {s.note && <span className="pre-line"> {s.note}</span>}
              </div>
            ))}
            <Thumbs attachments={r.attachments} />
          </FoldEvent>
        ))}
      </div>
      {!all && results.length > EARLIER_SHOWN && (
        <button className="btn sm mt-sm" onClick={() => setAll(true)}>{t('check.earlier.more', { n: results.length - EARLIER_SHOWN })}</button>
      )}
    </div>
  )
}

/** The reason for the change of a version's text, with its note, as "Why: …"; nothing for a version without one. */
function ChangeReasonText({ version }: { version?: CheckVersion }) {
  const { t } = useLanguage()
  const { label, nameOf } = useProject()
  if (!version?.change_reason) return null
  const reason = nameOf(label('change_reasons', version.change_reason)) ?? version.change_reason
  return <>{t('check.changeReason', { reason: version.change_note ? `${reason} · ${version.change_note}` : reason })}</>
}

/** The versions of the check text, and the difference between each one and the one before. */
function Versions({ versions }: { versions: CheckVersion[] }) {
  const { t, lang } = useLanguage()
  return (
    <div className="card wide">
      <h2><Icon name="ti-versions" />{t('check.versions')}</h2>
      <div className="timeline bounded">
        {[...versions].reverse().map((v, i, all) => {
          const prev = all[i + 1]
          return (
            // the newest version in the accent, the older ones neutral
            <FoldEvent key={v.version} tone={i === 0 ? 't-accent' : 't-neutral'}
              head={<><span className="who">{t('check.version', { version: v.version })}</span><span className="when">{fmtDateTime(v.created.at, lang)} · {v.created.by}</span>
                {v.change_reason && <span className="when"><ChangeReasonText version={v} /></span>}</>}>
              {prev && v.element !== prev.element && <div className="check-elem"><span className="diff-old">{prev.element}</span> {t('common.arrow')} <span className="diff-new">{v.element}</span></div>}
              {v.steps.map((s) => {
                const old = prev?.steps.find((p) => p.step_no === s.step_no)
                return (
                  <div key={s.step_no} className="version-step">
                    {old && old.action !== s.action ? <><span className="diff-old">{old.action}</span> <span className="diff-new">{s.action}</span></> : <span className="muted">{s.action}</span>}
                  </div>
                )
              })}
            </FoldEvent>
          )
        })}
      </div>
    </div>
  )
}
