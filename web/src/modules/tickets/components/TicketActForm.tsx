/**
 * The form of a ticket's action, drawn in place under the details' line (docs/design-system.md § 9.3): the commit of
 * "Ready for retest", the reason of "Give back", "Defer" and "Reopen", the question of "Request info", the developers of
 * "Assign", the reasons of "Close", and when a deferred ticket comes back.
 *
 * It replaces the dialogs of the work card. The primary act sends the action through the page's one way to run it and
 * closes the form on success; a refusal shows inside the form. Esc and "Cancel" close it.
 */
import { useEffect, useRef, useState, type FormEvent } from 'react'

import type { MessageKey } from '../../../i18n/en'
import { useLanguage } from '../../../i18n/language'
import { tomorrowDay } from '../../../lib/format'
import { useProject } from '../../../lib/ProjectContext'
import { useSession } from '../../../lib/SessionContext'
import type { Lookups, TicketAction, TicketDetail } from '../../../lib/types'
import { useMentions } from '../lib/useMentions'
import { ASKED_OF, type FormAction } from './TicketActions'
import { Icon } from '../../../components/Icon'
import { RefusalNote } from '../../../components/RefusalNote'
import { OptionCard } from '../../../components/RolePicker'
import { SegmentedSwitch } from '../../../components/SegmentedSwitch'
import { Select } from '../../../components/Select'

/** A line under each close reason's name explaining it. Display, not a rule. */
const REASON_HINT: Record<Lookups['close_reasons'][number]['code'], MessageKey> = {
  fixed: 'close.hint.fixed',
  done: 'close.hint.done',
  by_design: 'close.hint.byDesign',
  cannot_reproduce: 'close.hint.cannotReproduce',
  duplicate: 'close.hint.duplicate',
  wont_do: 'close.hint.wontDo',
  wrong_kind: 'close.hint.wrongKind',
}

/** What the form of an action that asks one text says: its title, its text if it has one, the field's name, its button. */
const REASON_WORDS: Record<'give_back' | 'pause' | 'request_info' | 'defer' | 'reopen', { title: MessageKey; text?: MessageKey; field: MessageKey; button: MessageKey; icon: string }> = {
  give_back: { title: 'ticket.giveBackTitle', text: 'ticket.giveBackText', field: 'ticket.reason', button: 'ticket.giveBack', icon: 'ti-arrow-back-up' },
  pause: { title: 'ticket.pauseTitle', text: 'ticket.pauseText', field: 'ticket.reason', button: 'ticket.pause', icon: 'ti-clock-pause' },
  request_info: { title: 'ticket.requestInfoTitle', text: 'ticket.requestInfoText', field: 'ticket.question', button: 'ticket.requestInfo', icon: 'ti-help' },
  defer: { title: 'ticket.deferTitle', field: 'ticket.reason', button: 'ticket.defer', icon: 'ti-player-pause' },
  reopen: { title: 'ticket.reopenTitle', field: 'ticket.reason', button: 'ticket.reopen', icon: 'ti-refresh' },
}

/** What stands in the way of Esc closing the form: a menu or a list open on the page. */
const OPEN_POPUP = '[role="dialog"], [role="menu"], [role="listbox"]'

/** When a deferred ticket comes back: a release, a date, or no return point. */
type ReturnPoint = 'none' | 'release' | 'date'

/** The values the fields hold. */
interface Fields {
  commit: string
  text: string
  reached: string
  personId: number | null
  reason: string
  original: string
  back: ReturnPoint
  releaseId: string
  day: string
}

/** Return a deferral's return point as the request carries it, or null while the one chosen is empty. */
function returnPointOf(f: Fields): { return_release_id?: number; return_date?: string } | null {
  if (f.back === 'release') return f.releaseId ? { return_release_id: Number(f.releaseId) } : null
  if (f.back === 'date') return f.day ? { return_date: f.day } : null
  return {}
}

/**
 * Return the request an action sends from the fields, or null while a required field is empty.
 *
 * @param mentionIds - the members a question mentions; no other action carries them.
 */
function payloadOf(action: FormAction, f: Fields, mentionIds: number[]): TicketAction | null {
  const text = f.text.trim()
  if (action === 'ready_for_retest') return f.commit.trim() ? { action, commit_ref: f.commit.trim(), body: text || null } : null
  if (action === 'assign') return f.personId === null ? null : { action, assignee_id: f.personId, body: text || null }
  if (action === 'close') {
    if (f.reason === 'duplicate' && !f.original.trim()) return null
    return { action, close_reason: f.reason, resolution: text || null, ...(f.reason === 'duplicate' ? { duplicate_of: f.original.trim() } : {}) }
  }
  if (action === 'defer') {
    const point = returnPointOf(f)
    return text && point ? { action, body: text, ...point } : null
  }
  if (action === 'pause') return text && f.reached.trim() ? { action, body: text, reached: f.reached.trim() } : null
  if (action === 'request_info') return text ? { action, body: text, ...(mentionIds.length ? { mention_ids: mentionIds } : {}) } : null
  return text ? { action, body: text } : null
}

/**
 * Close the form on Esc, before the shell goes back.
 *
 * It listens on the window in the capture phase, which runs before the shell's listener on the document, and takes the key
 * (`preventDefault`), so the shell sees it as taken and stays on the page.
 */
function useEscapeClose(onClose: () => void) {
  const latest = useRef(onClose)
  latest.current = onClose
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape' || e.defaultPrevented || document.querySelector(OPEN_POPUP)) return
      e.preventDefault()
      latest.current()
    }
    window.addEventListener('keydown', onKey, true)
    return () => window.removeEventListener('keydown', onKey, true)
  }, [])
}

/**
 * Draw the form of an action.
 *
 * @param action - the action whose form this is.
 * @param act - runs the action; it answers null when it was done, or the rejection text.
 * @param onClose - called on Cancel, on Esc and when the action was done.
 */
export function TicketActForm({ ticket, action, act, onClose }: {
  ticket: TicketDetail
  action: FormAction
  act: (payload: TicketAction) => Promise<string | null>
  onClose: () => void
}) {
  const { t } = useLanguage()
  const { boot, nameOf } = useProject()
  const { me } = useSession()
  const reasons = boot.lookups.close_reasons.filter((r) => r.kinds?.includes(ticket.kind) && !ticket.close_reasons_refused.includes(r.code))
  const [fields, setFields] = useState<Fields>({
    commit: '', text: '', reached: '', personId: null, reason: reasons[0]?.code ?? 'fixed', original: '',
    back: 'none', releaseId: String(ticket.return_releases[0]?.id ?? ''), day: '',
  })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  useEscapeClose(onClose)
  const set = (change: Partial<Fields>) => setFields((f) => ({ ...f, ...change }))
  const mentions = useMentions(fields.text, (text) => set({ text }))
  const asking = action === 'request_info'
  const payload = payloadOf(action, fields, mentions.ids)

  /** Send the action; on a refusal keep the form open and show its text. */
  async function submit(e: FormEvent) {
    e.preventDefault()
    if (!payload) return
    setBusy(true)
    const failed = await act(payload)
    setBusy(false)
    if (failed === null) onClose()
    else setError(failed)
  }

  const part = ticket.status === 'needs_info' ? 'question' : ticket.status === 'awaiting_retest' ? 'retest' : 'fix'
  const asks = action in REASON_WORDS ? REASON_WORDS[action as keyof typeof REASON_WORDS] : null
  const heading = asks ? t(asks.title)
    : action === 'ready_for_retest' ? t('ticket.readyForRetest')
      : action === 'assign' ? t(`ticket.assignTitle.${part}`, { code: ticket.code })
        : t('close.title', { code: ticket.code })
  const icon = asks?.icon ?? (action === 'ready_for_retest' ? 'ti-check' : action === 'assign' ? 'ti-user-share' : 'ti-circle-check')

  return (
    <form className="place-act ticket-form" role="group" aria-label={heading} onSubmit={submit}>
      <h3><Icon name={icon} />{heading}</h3>
      {asks?.text && <p className="small muted">{t(asks.text)}</p>}
      {action === 'close' && <p className="small muted">{t('close.sub')}</p>}
      {action === 'ready_for_retest' && (
        <>
          <label className="field-label req" htmlFor="ticket-commit">{t('ticket.commit')}</label>
          <input id="ticket-commit" className="field ltr" value={fields.commit} maxLength={40} autoFocus onChange={(e) => set({ commit: e.target.value })} />
          <label className="field-label" htmlFor="ticket-text">{t('ticket.whatChanged')}</label>
        </>
      )}
      {action === 'defer' && (
        <>
          <span className="field-label">{t('ticket.returnPoint')}</span>
          <SegmentedSwitch<ReturnPoint> label={t('ticket.returnPoint')} value={fields.back} onChange={(back) => set({ back })}
            options={[
              { value: 'none', label: t('ticket.returnNone') },
              // a project with no open release offers no release to come back with (A, 2026-10-23)
              ...(ticket.return_releases.length ? [{ value: 'release' as const, label: t('ticket.returnRelease') }] : []),
              { value: 'date', label: t('ticket.returnDate') },
            ]} />
          {fields.back === 'release' && (
            <Select label={t('ticket.returnRelease')} value={fields.releaseId} onChange={(releaseId) => set({ releaseId })}
              options={ticket.return_releases.map((r) => ({ value: String(r.id), label: r.name }))} />
          )}
          {fields.back === 'date' && (
            <input className="field ltr" type="date" aria-label={t('ticket.returnDate')} min={tomorrowDay()} value={fields.day} onChange={(e) => set({ day: e.target.value })} />
          )}
        </>
      )}
      {asks && <label className="field-label req" htmlFor="ticket-text">{t(asks.field)}</label>}
      {action === 'assign' && (
        <>
          <AssignChoices ticket={ticket} meId={me?.id} personId={fields.personId} onPick={(personId) => set({ personId })} />
          <label className="field-label" htmlFor="ticket-text">{t('ticket.assignNote')}</label>
        </>
      )}
      {action === 'close' && (
        <>
          <span className="field-label req">{t('close.reason')}</span>
          <div className="reason-opt" role="group" aria-label={t('close.reasonGroup')}>
            {reasons.map((r) => (
              <button type="button" key={r.code} className={`btn ${fields.reason === r.code ? 'on t-accent' : ''}`} aria-pressed={fields.reason === r.code}
                onClick={() => set({ reason: r.code })}>
                {nameOf(r)}<small>{t(REASON_HINT[r.code])}</small>
              </button>
            ))}
          </div>
          {fields.reason === 'duplicate' && (
            <>
              <label className="field-label req" htmlFor="ticket-original">{t('close.original')}</label>
              <input id="ticket-original" className="field ltr narrow" value={fields.original} maxLength={20} placeholder={t('close.originalPlaceholder')}
                onChange={(e) => set({ original: e.target.value.toUpperCase() })} />
              <div className="hint-line">{t('close.originalHint')}</div>
            </>
          )}
          {fields.reason === 'wrong_kind' && <div className="auto"><Icon name="ti-git-branch" />{t('close.wrongKindNext')}</div>}
          <label className="field-label" htmlFor="ticket-text">{t('common.note')}</label>
        </>
      )}
      <textarea id="ticket-text" value={fields.text} autoFocus={asks !== null}
        placeholder={action === 'close' ? t('close.notePlaceholder') : undefined} onChange={(e) => set({ text: e.target.value })}
        onKeyDown={asking ? mentions.onKeyDown : undefined} onSelect={asking ? mentions.onSelect : undefined} />
      {asking && mentions.list}
      {action === 'pause' && (
        <>
          <label className="field-label req" htmlFor="ticket-reached">{t('ticket.reached')}</label>
          <textarea id="ticket-reached" value={fields.reached} onChange={(e) => set({ reached: e.target.value })} />
        </>
      )}
      <RefusalNote message={error} />
      <div className="place-act-foot">
        <button type="submit" className="btn sm primary" disabled={busy || !payload}>
          {asks ? t(asks.button) : action === 'ready_for_retest' ? t('ticket.readyForRetest') : action === 'assign' ? t('ticket.assign') : t('close.confirm')}
        </button>
        <button type="button" className="btn sm" onClick={onClose}>{t('common.cancel')}</button>
      </div>
    </form>
  )
}

/**
 * The people an assignment may name: those of the frame the server says can be assigned the work the status asks (the fix, or
 * a test for the question and the retest), but the one the ticket bars from judging, each named available or away, the
 * person themself last.
 */
function AssignChoices({ ticket, meId, personId, onPick }: { ticket: TicketDetail; meId: number | undefined; personId: number | null; onPick: (id: number | null) => void }) {
  const { t } = useLanguage()
  const { boot } = useProject()
  const work = ASKED_OF[ticket.status] ? 'test' : 'fix'
  const people = boot.people.filter((p) => p.assignable_to.includes(work) && p.id !== ticket.barred_from_judging)
  const ordered = [...people.filter((p) => p.id !== meId), ...people.filter((p) => p.id === meId)]
  if (ordered.length === 0 && ticket.barred_from_judging !== null) return <div className="hint-line">{t('ticket.noOtherTester')}</div>
  return (
    <div className="opts" role="group" aria-label={t('ticket.assign')}>
      {ordered.map((p) => (
        <OptionCard key={p.id} label={p.id === meId ? t('ticket.you') : p.name} checked={personId === p.id}
          note={[p.id === meId ? p.name : null, t(p.away ? 'ticket.personAway' : 'parts.testerAvailable')].filter(Boolean).join(' · ')}
          onChange={(on) => onPick(on ? p.id : null)} />
      ))}
    </div>
  )
}
