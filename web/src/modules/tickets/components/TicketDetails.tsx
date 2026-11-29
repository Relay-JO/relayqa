/**
 * The card "Details" on top of an open ticket (docs/design-system.md § 9.3): who holds it and the rows no other place of
 * the page shows, each only when it has a value, with the ticket's actions at the line's end.
 *
 * Folded, which is the default and is kept per person in the browser, the card is one line: who holds it, the values of the
 * rows, the chevron, then the actions; when the line has no room for the actions they wrap below it whole. Open, the rows
 * stand one by one. The actions that need a field open their form in place under the line; the retest's verdict stays
 * under it too, being a form. The card never works out a role: it draws what `allowed_actions` offers.
 */
import { useState, type ReactNode } from 'react'

import { useLanguage, type Lang } from '../../../i18n/language'
import type { MessageKey } from '../../../i18n/en'
import { fmtDate } from '../../../lib/format'
import { pathOf } from '../../../lib/pages'
import { useProject } from '../../../lib/ProjectContext'
import { useSession } from '../../../lib/SessionContext'
import { readSaved, save } from '../../../lib/storage'
import type { TicketAction, TicketBrief, TicketDetail } from '../../../lib/types'
import { stepsLabel } from '../../../lib/steps'
import type { Origin } from '../../../lib/wayBack'
import { AwayMark } from '../../../components/AwayMark'
import { StatusBadge } from '../../../components/Badge'
import { Hint } from '../../../components/Hint'
import { Icon } from '../../../components/Icon'
import { KindIcon } from '../../../components/KindMark'
import { OpenLink } from '../../../components/OpenLink'
import { RefusalNote } from '../../../components/RefusalNote'
import { TakenBy } from '../../../components/TakenBy'
import { RetestForm, VERDICTS } from './RetestForm'
import { Select } from '../../../components/Select'
import { TicketActForm } from './TicketActForm'
import { ASKED_OF, TicketActions, workOf, type FormAction } from './TicketActions'

/** Where the person's choice of the card's fold is kept in the browser. */
const FOLD_KEY = 'ticketDetails'

/** Return no one's words for a ticket no one holds: deferred, until its return point when it names one. */
function heldNone(ticket: TicketDetail, t: (key: MessageKey, params?: Record<string, string | number>) => string, lang: Lang): string {
  if (ticket.status !== 'deferred') return t('ticket.heldNone')
  const point = ticket.return_release ?? (ticket.return_date ? fmtDate(ticket.return_date, lang) : null)
  return point ? t('ticket.heldNoneDeferredUntil', { point }) : t('ticket.heldNoneDeferred')
}

/** Return who holds the ticket as words: "You · the question", a person, the pool's owner, or no one with the reason. */
function heldWho(ticket: TicketDetail, t: (key: MessageKey, params?: Record<string, string | number>) => string, lang: Lang): string {
  const held = ticket.held_by
  if (!held) return heldNone(ticket, t, lang)
  if (held.pool_of) return t('ticket.inPoolOf', { name: held.pool_of })
  if (held.you) {
    const what = ASKED_OF[ticket.status]?.held
    return [t('ticket.you'), what ? t(what) : ''].join(' ').trim()
  }
  return held.name ?? ''
}

/** Return why the person may not act, from what the card has; none when nothing needs saying. */
function whyNotMessage(ticket: TicketDetail, meId: number | undefined): MessageKey | null {
  const held = ticket.held_by
  const mineToFix = meId !== undefined && ticket.assignee_id === meId
  if (ticket.agent_at_work) return 'ticket.agentAtWork'
  if (mineToFix && ticket.status === 'needs_info') return 'ticket.waitsAnswer'
  if (mineToFix && ticket.status === 'awaiting_retest') return 'ticket.waitsVerdict'
  if (ticket.status === 'reopened' && held?.you) return 'ticket.backWithYou'
  // asking the opener for info is no act on the holder's work: it does not lift the line
  if (workOf(ticket).every((b) => b.action === 'request_info') && held?.name && !held.you) return 'ticket.inQueueOf'
  return null
}

/** Draw who holds the ticket: a person ("You" in blue, "Away" beside an away holder), the pool it waits in, or no one. */
function HeldByValue({ ticket }: { ticket: TicketDetail }) {
  const { t, lang } = useLanguage()
  const held = ticket.held_by
  if (!held) return <span className="muted">{heldNone(ticket, t, lang)}</span>
  if (held.pool_of) return <span>{t('ticket.inPoolOf', { name: held.pool_of })}</span>
  if (held.you) {
    const what = ASKED_OF[ticket.status]?.held
    return <><b className="tone-text t-info">{t('ticket.you')}</b>{what && <> <small className="muted">{t(what)}</small></>}</>
  }
  return <>{held.name}{held.away && <> <AwayMark /></>}</>
}

/** The commit as text, or as a link to it in the project's code repo when the project has one. */
function CommitValue({ commit }: { commit: string }) {
  const { boot } = useProject()
  const repo = boot.project.repo_url?.replace(/\/+$/, '')
  return repo
    ? <a className="code ltr" href={`${repo}/commit/${commit}`} target="_blank" rel="noreferrer"><bdi>{commit}</bdi></a>
    : <bdi className="code ltr">{commit}</bdi>
}

/**
 * A ticket as a row of the details: its kind's icon, its code and its title, and its status, a link that keeps the way back.
 *
 * @param titled - draw the title; the tickets of the same check show their step and round instead.
 */
function TicketRow({ ticket, origin, titled = true, extra }: { ticket: TicketBrief; origin: () => Origin; titled?: boolean; extra?: ReactNode }) {
  const { slug } = useProject()
  return (
    <OpenLink to={pathOf('ticket', { slug, code: ticket.code })} here={origin}>
      <KindIcon kind={ticket.kind} /><span className="code">{ticket.code}</span>
      {titled && <span className="t">{ticket.title}</span>}{extra}<StatusBadge status={ticket.status} reason={ticket.close_reason} />
    </OpenLink>
  )
}

/**
 * Draw the card.
 *
 * @param act - runs an action of the card (a button, a form, the severity or the priority); it answers null when it was
 *   done, or the rejection text, which the card shows.
 * @param origin - the getter `useHere` returns for the open ticket, for the links to other tickets.
 */
export function TicketDetails({ ticket, act, origin }: {
  ticket: TicketDetail
  act: (payload: TicketAction) => Promise<string | null>
  origin: () => Origin
}) {
  const { t, lang } = useLanguage()
  const { boot, nameOf, label } = useProject()
  const { me } = useSession()
  const [open, setOpen] = useState(() => readSaved(FOLD_KEY) === 'open')
  const [form, setForm] = useState<FormAction | null>(null)
  const [error, setError] = useState<string | null>(null)
  const mine = ticket.allowed_actions
  const verdict = VERDICTS.some((v) => mine.includes(v))
  const parent = ticket.ancestors[ticket.ancestors.length - 1]
  const why = whyNotMessage(ticket, me?.id)

  /** Fold the card or open it, and keep the choice. */
  const toggle = () => {
    save(FOLD_KEY, open ? 'folded' : 'open')
    setOpen(!open)
  }
  /** Send an action that needs no field, and keep a refusal under the line. */
  const press = async (payload: TicketAction) => setError(await act(payload))
  /** Open a form under the line, or close the one open when its button is pressed again. */
  const openForm = (action: FormAction) => {
    setError(null)
    setForm(form === action ? null : action)
  }

  const actions = <TicketActions ticket={ticket} onForm={openForm} press={press} />
  const severityName = ticket.severity ? nameOf(label('severities', ticket.severity)) : undefined
  const summary = [
    <>{t('ticket.heldBy', { who: heldWho(ticket, t, lang) })}{ticket.held_by?.away && <> <AwayMark /></>}{ticket.taken_by && <> · <TakenBy name={ticket.taken_by} thing="ticket" done={ticket.status === 'reopened'} paused={ticket.pause !== null} actedAt={ticket.pause?.at ?? ticket.taken_by_acted_at} /></>}</>,
    severityName && t('ticket.short.severity', { severity: severityName }),
    ticket.commit_ref && t('ticket.short.commit', { commit: ticket.commit_ref }),
    ticket.resolution,
    ticket.duplicate_of && t('ticket.short.duplicateOf', { code: ticket.duplicate_of.code }),
    ticket.duplicates.length > 0 && t('ticket.short.duplicatedBy', { code: ticket.duplicates.map((d) => d.code).join(t('common.listSep')) }),
    parent && t('ticket.short.arose', { code: parent.code }),
    ticket.children.length > 0 && t('ticket.short.gaveRise', { n: ticket.children.length }),
    ticket.check_tickets.length > 0 && t('ticket.short.sameCheck', { n: ticket.check_tickets.length }),
  ].filter(Boolean)

  return (
    <div className="card ticket-details">
      <div className="ticket-line">
        <h2 className="ticket-fold">
          <button type="button" className="ticket-fold-btn" aria-expanded={open} onClick={toggle}>
            <Icon name="ti-info-square" /><span>{t('ticket.details')}</span>
            {!open && <span className="ticket-sum">{summary.map((part, i) => <span key={i}>{i > 0 && ' · '}{part}</span>)}</span>}
            <Icon name={open ? 'ti-chevron-up' : 'ti-chevron-down'} />
          </button>
        </h2>
        {!verdict && <span className="ticket-acts">{actions}</span>}
      </div>
      {open && (
        <div className="kv">
          <span className="k">{t('ticket.heldRow')}</span>
          <span><HeldByValue ticket={ticket} />{ticket.taken_by && <span className="muted"> · <TakenBy name={ticket.taken_by} thing="ticket" done={ticket.status === 'reopened'} paused={ticket.pause !== null} actedAt={ticket.pause?.at ?? ticket.taken_by_acted_at} /></span>}{ticket.held_by?.away && <div className="hint-line">{t('ticket.personAway')}</div>}</span>
          {mine.includes('set_priority') && (
            <>
              <span className="k">{t('filters.priority')}</span>
              <span>
                <Select compact label={t('filters.priority')} value={ticket.priority ?? ''}
                  onChange={(v) => v && void press({ action: 'set_priority', priority: v })} options={[
                    ...(ticket.priority ? [] : [{ value: '', label: t('ticket.unsetPick') }]),
                    ...boot.lookups.priorities.map((p) => ({ value: p.code, label: nameOf(p) ?? p.code })),
                  ]} />
              </span>
            </>
          )}
          {(ticket.severity || mine.includes('set_severity')) && (
            <>
              <span className="k">{t('filters.severity')}</span>
              <span>
                {mine.includes('set_severity') ? (
                  <Select compact label={t('filters.severity')} value={ticket.severity ?? ''}
                    onChange={(v) => v && void press({ action: 'set_severity', severity: v })} options={[
                      ...(ticket.severity ? [] : [{ value: '', label: t('ticket.unsetPick') }]),
                      ...boot.lookups.severities.map((s) => ({ value: s.code, label: nameOf(s) ?? s.code })),
                    ]} />
                ) : <span>{severityName}</span>}
              </span>
            </>
          )}
          {ticket.commit_ref && <><span className="k">{t('ticket.commit')}</span><span><CommitValue commit={ticket.commit_ref} /></span></>}
          {ticket.resolution && <><span className="k">{t('close.noteLabel')}</span><span>{ticket.resolution}</span></>}
          {ticket.duplicate_of && (
            <><span className="k">{t('ticket.duplicateOf')}</span><span><div className="ticket-rows"><TicketRow ticket={ticket.duplicate_of} origin={origin} /></div></span></>
          )}
          {ticket.duplicates.length > 0 && (
            <><span className="k">{t('ticket.duplicates')}</span><span><div className="ticket-rows">{ticket.duplicates.map((d) => <TicketRow key={d.code} ticket={d} origin={origin} />)}</div></span></>
          )}
          {parent && <><span className="k">{t('ticket.roseFrom')}</span><span><div className="ticket-rows"><TicketRow ticket={parent} origin={origin} /></div></span></>}
          {ticket.children.length > 0 && (
            <>
              <span className="k">{t('ticket.children')}</span>
              <span>
                <span className="muted small">{t('ticket.childrenOpen', { open: ticket.children.filter((c) => label('ticket_statuses', c.status)?.is_open).length, total: ticket.children.length })}</span>
                <div className="ticket-rows">{ticket.children.map((c) => <TicketRow key={c.code} ticket={c} origin={origin} />)}</div>
              </span>
            </>
          )}
          {ticket.check_tickets.length > 0 && (
            <>
              <span className="k"><Hint text={t('ticket.sameCheckHint')}>{t('ticket.sameCheck')}</Hint></span>
              <span>
                <div className="ticket-rows">
                  {ticket.check_tickets.map((c) => (
                    <TicketRow key={c.code} ticket={c} origin={origin} titled={false} extra={
                      <><span className="small muted">{c.step_no ? stepsLabel(c.step_no, c.joined_steps, t) : '—'}</span><span className="small muted">{t('rounds.roundN', { number: c.round_number })}</span></>
                    } />
                  ))}
                </div>
              </span>
            </>
          )}
        </div>
      )}
      {why && <div className="hint-line">{t(why, { name: ticket.agent_at_work ?? ticket.held_by?.name ?? '' })}</div>}
      {verdict && <RetestForm ticket={ticket} act={(payload) => void press(payload)} others={actions} />}
      {form && <TicketActForm key={form} ticket={ticket} action={form} act={act} onClose={() => setForm(null)} />}
      <RefusalNote message={error} box />
    </div>
  )
}
