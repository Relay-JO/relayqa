/**
 * The forms that assign checks of a running round to a tester, take them from the pool, or give them back with a reason
 * (docs/design-system.md § 9.2).
 *
 * They are drawn in place, under the row that opened them: the node page opens the first and the last under its head and
 * under its picked bar, and the round's sections all three under a section's row. None is a dialog.
 */
import { useState, type FormEvent } from 'react'

import { useLanguage } from '../i18n/language'
import { useProject } from '../lib/ProjectContext'
import { useSession } from '../lib/SessionContext'
import type { CheckAt, PartIn } from '../lib/types'
import { useCommand } from '../lib/useCommand'
import { CheckLines } from './CheckLines'
import { Icon } from './Icon'
import { RefusalNote } from './RefusalNote'

/** With more testers than this the form offers a search, and its list scrolls (`place.css` shows this many rows). */
const SEARCH_FROM = 6

/** Return the people whose name holds the text typed (none typed: all of them), case aside. */
const named = <P extends { name: string }>(people: P[], typed: string): P[] => {
  const text = typed.trim().toLowerCase()
  return people.filter((p) => p.name.toLowerCase().includes(text))
}

/** What an assignment moves, counted from the page that opens the form. */
export interface AssignSummary {
  /** Every check the place holds. */
  checks: number
  /** Those with no result yet. */
  open: number
  /** Those, with no result, that sit in another person's queue and move to the tester picked. */
  held: number
}

/**
 * Ask whom, then assign.
 *
 * @param place - what is assigned: a section's or a branch's title, or the number of checks picked.
 * @param round - the round it is in.
 * @param target - the section or branch (`node_id`) or the picked checks (`check_codes`) the request names.
 * @param summary - the counts the hint line shows; none for one check: the count line is left out.
 * @param onClose - called when the form is cancelled or the assignment is made.
 */
export function AssignForm({ place, round, target, summary, onClose }: {
  place: string
  round: { id: number; number: number }
  target: Pick<PartIn, 'node_id' | 'check_codes'>
  summary?: AssignSummary
  onClose: () => void
}) {
  const { t } = useLanguage()
  const { api, boot } = useProject()
  const { me } = useSession()
  const { execute, sending, refusal } = useCommand()
  // the people the server says can be assigned a part: an agent's work is its owner's, so none is a choice
  const testers = boot.people.filter((p) => p.assignable_to.includes('test'))
  const ordered = [...testers.filter((p) => p.id !== me?.id), ...testers.filter((p) => p.id === me?.id)]
  const [personId, setPersonId] = useState<number | null>(ordered[0]?.id ?? null)
  const [query, setQuery] = useState('')
  const shown = named(ordered, query)

  /** Filter the testers by name; the one picked is always one of those shown, so the button never assigns a hidden name. */
  function search(value: string) {
    setQuery(value)
    const left = named(ordered, value)
    if (!left.some((p) => p.id === personId)) setPersonId(left[0]?.id ?? null)
  }

  /** Assign to the tester picked. */
  function submit(e: FormEvent) {
    e.preventDefault()
    if (personId !== null) void execute(() => api.assignPart(round.id, { ...target, person_id: personId }), onClose)
  }

  const heading = t('parts.assignTitle', { place, round: round.number })
  return (
    <form className="place-act" role="group" aria-label={heading} onSubmit={submit}>
      <h3><Icon name="ti-user-share" />{heading}</h3>
      <p className="small muted">{t(summary ? 'parts.assignText' : 'parts.assignOneText')}</p>
      {/* the warning is about what is taken from colleagues: the pool's checks and the person's own take nobody's work */}
      {summary && <div className="hint-line">{t(summary.held > 0 ? 'parts.assignSummaryHeld' : 'parts.assignSummary', { checks: summary.checks, open: summary.open, held: summary.held })}</div>}
      {ordered.length > SEARCH_FROM && (
        <input type="search" className="field" value={query} onChange={(e) => search(e.target.value)} placeholder={t('parts.searchTester')}
          aria-label={t('parts.searchTester')} autoComplete="off" />
      )}
      <div className="opts" role="radiogroup" aria-label={place}>
        {query.trim() && shown.length === 0 && <p className="small muted">{t('parts.noTesterMatch', { q: query.trim() })}</p>}
        {shown.map((p) => (
          <label key={p.id} className="opt">
            <input type="radio" name="assign-to" checked={personId === p.id} onChange={() => setPersonId(p.id)} />
            <span>
              <b>{p.id === me?.id ? t('parts.you') : p.name}</b>
              <span className="d">{[p.id === me?.id ? p.name : null, t(p.away ? 'parts.testerAway' : 'parts.testerAvailable')].filter(Boolean).join(' · ')}</span>
            </span>
          </label>
        ))}
      </div>
      <RefusalNote message={refusal?.message} />
      <div className="place-act-foot">
        <button type="submit" className="btn sm primary" disabled={sending || personId === null}>{t('parts.assign')}</button>
        <button type="button" className="btn sm" onClick={onClose}>{t('common.cancel')}</button>
      </div>
    </form>
  )
}

/**
 * Ask why, then give the listed checks back.
 *
 * @param place - where they are: a section's or a branch's title, or the number of checks picked.
 * @param round - the round they are in.
 * @param starter - the name of the round's starter, who reads the reason.
 * @param checks - the checks to give back, each with its branch.
 * @param onClose - called when the form is cancelled or the checks are given back.
 */
export function GiveBackForm({ place, round, starter, checks, onClose }: {
  place: string
  round: { id: number; number: number }
  starter: string
  checks: CheckAt[]
  onClose: () => void
}) {
  const { t } = useLanguage()
  const { api } = useProject()
  const { execute, sending, refusal } = useCommand()
  const [reason, setReason] = useState('')

  /** Give back exactly the checks listed, with the reason. */
  function submit(e: FormEvent) {
    e.preventDefault()
    void execute(() => api.giveBackPart(round.id, { check_codes: checks.map((c) => c.code), reason: reason.trim() }), onClose)
  }

  const heading = t('parts.giveBackTitle', { place, round: round.number })
  return (
    <form className="place-act" role="group" aria-label={heading} onSubmit={submit}>
      <h3><Icon name="ti-arrow-back-up" />{heading}</h3>
      <p className="small muted">{t('parts.giveBackText', { starter })}</p>
      <div className="note-box small"><CheckLines checks={checks} /></div>
      <label className="field-label req" htmlFor="give-back-reason">{t('parts.reason')}</label>
      <textarea id="give-back-reason" value={reason} placeholder={t('parts.reasonPlaceholder')} onChange={(e) => setReason(e.target.value)} />
      <RefusalNote message={refusal?.message} />
      <div className="place-act-foot">
        <button type="submit" className="btn sm primary" disabled={sending || !reason.trim()}>{t('parts.giveBack')}</button>
        <button type="button" className="btn sm" onClick={onClose}>{t('common.cancel')}</button>
      </div>
    </form>
  )
}

/**
 * Ask before taking the listed checks, then take them.
 *
 * It takes the checks it lists and no others: a section's row would otherwise take a colleague's checks with it, or be refused
 * (a person passes over what another holds).
 *
 * @param place - where they are: the title of a section or a branch.
 * @param round - the round they are in.
 * @param checks - the checks to take, each with its branch.
 * @param onClose - called when the form is cancelled or the checks are taken.
 */
export function TakeForm({ place, round, checks, onClose }: {
  place: string
  round: { id: number; number: number }
  checks: CheckAt[]
  onClose: () => void
}) {
  const { t, tn } = useLanguage()
  const { api } = useProject()
  const { execute, sending, refusal } = useCommand()

  /** Take exactly the checks listed. */
  function submit(e: FormEvent) {
    e.preventDefault()
    void execute(() => api.takePart(round.id, { check_codes: checks.map((c) => c.code) }), onClose)
  }

  const heading = t('parts.takeTitle', { place, round: round.number })
  return (
    <form className="place-act" role="group" aria-label={heading} onSubmit={submit}>
      <h3><Icon name="ti-hand-grab" />{heading}</h3>
      <p className="small muted">{t('parts.takeText')}</p>
      <div className="note-box small">
        <div>{tn('count.inPool', checks.length)}</div>
        <CheckLines checks={checks} />
      </div>
      <RefusalNote message={refusal?.message} />
      <div className="place-act-foot">
        <button type="submit" className="btn sm primary" disabled={sending}>{t('parts.takeThem')}</button>
        <button type="button" className="btn sm" onClick={onClose}>{t('common.cancel')}</button>
      </div>
    </form>
  )
}
