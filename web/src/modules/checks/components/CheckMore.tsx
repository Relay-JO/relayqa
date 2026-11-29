/**
 * What only editing a check needs (docs/design-system.md § 9.1): the languages it is checked in, its related ticket,
 * the reason for a change of its text, and the notes on versions and on "no delete".
 *
 * It slides in under the steps when the person edits, and a new check carries the line on what is recorded.
 */
import { useState, type ReactNode } from 'react'

import { useLanguage } from '../../../i18n/language'
import { joinNames } from '../../../lib/format'
import { useProject, useWriterName } from '../../../lib/ProjectContext'
import type { Bootstrap, CheckDetail, TicketRow } from '../../../lib/types'
import type { useCheckForm } from '../lib/useCheckForm'
import { Icon } from '../../../components/Icon'
import { FieldError } from '../../../components/PasswordField'
import { SegmentedSwitch } from '../../../components/SegmentedSwitch'
import { Select } from '../../../components/Select'

/** The value of the line that says the open tickets are loading: it is never picked. */
const LOADING = '__loading__'

/** The form of the card, as the fields read and change it. */
type Form = ReturnType<typeof useCheckForm>

/**
 * Draw the fields under the steps.
 *
 * @param check - the check being changed; null for a new one.
 * @param form - the card's fields.
 * @param place - a draft's "Place" select, on its own row.
 * @param draftNote - what "Save and accept" does; a draft's note in place of a new check's.
 */
export function CheckMore({ check, form, place, draftNote }: { check: CheckDetail | null; form: Form; place?: ReactNode; draftNote?: string }) {
  const { t } = useLanguage()
  const { api, boot, nameOf } = useProject()
  const writer = useWriterName()
  // the open tickets load when the related ticket's list opens (an act's read, .claude/rules/architecture.md § Performance)
  const [openTickets, setOpenTickets] = useState<TicketRow[] | null>(null)
  const { related } = form

  /** Load the open tickets the first time the list opens; a failed load leaves the list with none. */
  const loadOpenTickets = () => {
    if (openTickets !== null) return
    api.tickets({ kind: 'all', status: 'open' }).then((l) => setOpenTickets(l.rows), () => setOpenTickets([]))
  }

  return (
    <div className="fx-more">
      {place && <div className="lb-row"><div className="lb-f grow"><span className="field-label">{t('drafts.place')}</span>{place}</div></div>}
      <Languages languages={boot.product_languages} form={form} />
      <div className="lb-row">
        <div className="lb-f grow">
          <span className="field-label">{t('checkForm.related')}</span>
          <Select label={t('checkForm.related')} value={related} onChange={form.setRelated} onOpen={loadOpenTickets} options={[
            { value: '', label: t('common.none') },
            ...(openTickets ?? []).map((i) => ({ value: i.code, label: `${i.code} · ${i.title}` })),
            // the check's own related ticket keeps its title while the open tickets have not loaded
            ...(related && !openTickets?.some((i) => i.code === related) ? [{
              value: related,
              label: check?.related_ticket?.code === related ? `${related} · ${check.related_ticket.title}` : related,
            }] : []),
            ...(openTickets === null ? [{ value: LOADING, label: t('common.loading'), disabled: true }] : []),
          ]} />
        </div>
      </div>
      {check === null && !draftNote && (
        <>
          <div className="auto"><Icon name="ti-clock" />{t('library.recorded', { name: writer })}</div>
          <span className="muted small">{t('library.enterAddsAnother')}</span>
        </>
      )}
      {check !== null && (
        <div className="lb-row">
          <div className="lb-f">
            <span className={form.textChanged ? 'field-label req' : 'field-label'}>{t('checkForm.changeReason')}</span>
            <Select label={t('checkForm.changeReason')} value={form.changeReason} onChange={form.setChangeReason} invalid={form.marked?.reason} options={[
              { value: '', label: t('common.none') },
              ...boot.lookups.change_reasons.map((r) => ({ value: r.code, label: nameOf(r) ?? r.code })),
            ]} />
            {form.marked?.reason && <FieldError>{t('checkForm.missing.reason')}</FieldError>}
          </div>
          <label className="lb-f grow">
            <span className={form.changeReason === 'other' ? 'field-label req' : 'field-label'}>{t('checkForm.changeNote')}</span>
            <input className={`field ${form.marked?.note ? 'bad' : ''}`} value={form.changeNote} aria-label={t('checkForm.changeNote')} aria-invalid={form.marked?.note || undefined}
              onChange={(e) => form.setChangeNote(e.target.value)} placeholder={t('checkForm.changeNotePlaceholder')} />
            {form.marked?.note && <FieldError>{t('checkForm.missing.note')}</FieldError>}
          </label>
        </div>
      )}
      <p className="lb-notes"><Icon name="ti-info-circle" /><span>{draftNote ?? `${t('library.noteNoDelete')} ${t('library.noteDeveloper')}`}</span></p>
    </div>
  )
}

/**
 * The languages a check is checked in: none in particular (one result), all of the round's, or some, a fixed list.
 * It draws nothing for a project with no active product language.
 *
 * @param languages - the project's active product languages.
 */
function Languages({ languages, form }: { languages: Bootstrap['product_languages']; form: Form }) {
  const { t, lang } = useLanguage()
  if (languages.length === 0) return null
  const { languages: value, languageIds: chosen } = form
  const picked = languages.filter((l) => chosen.includes(l.id)).map((l) => l.name)
  const toggle = (id: number) => form.setLanguageIds(chosen.includes(id) ? chosen.filter((x) => x !== id) : [...chosen, id])
  return (
    <div className="lb-f lb-lang">
      <span className="field-label">{t('productLanguages.checkedIn')}</span>
      <SegmentedSwitch label={t('productLanguages.checkedIn')} value={value} onChange={form.setLanguages}
        options={[{ value: 'none', label: t('productLanguages.none') }, { value: 'all', label: t('productLanguages.all') },
          { value: 'some', label: t('productLanguages.some') }]} />
      {value === 'some' && (
        <div className="chips">
          {languages.map((l) => (
            <button key={l.id} type="button" className={`chip ${chosen.includes(l.id) ? 'on' : ''}`} aria-pressed={chosen.includes(l.id)}
              onClick={() => toggle(l.id)}><bdi>{l.name}</bdi></button>
          ))}
        </div>
      )}
      {value === 'none' && <div className="hint-line">{t('productLanguages.hintNone')}</div>}
      {value === 'all' && <div className="hint-line">{t('productLanguages.hintAll', { names: joinNames(languages.map((l) => l.name), lang) })}</div>}
      {value === 'some' && picked.length > 0 && <div className="hint-line">{t('productLanguages.hintSome', { names: joinNames(picked, lang) })}</div>}
    </div>
  )
}
