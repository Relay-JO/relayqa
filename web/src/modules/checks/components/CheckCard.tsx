/**
 * A check in the library (docs/design-system.md § 9.1): read, or edited where its words stand.
 *
 * One layout in two modes, so the words keep their place: "Edit" turns the title, the type and kind, and each step's two
 * lines into fields on the same line box, and what only editing needs slides in under the steps. A new check is the same
 * card, empty, with the code it will take.
 */
import { Fragment, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'

import { useLanguage } from '../../../i18n/language'
import { fmtShort, joinNames } from '../../../lib/format'
import { joinedWords, libraryPath } from '../../../lib/library'
import { notify } from '../../../lib/notify'
import { useProject } from '../../../lib/ProjectContext'
import type { CheckCreate, CheckDetail, CheckTypeCode, Crumb, DraftOut, LibraryCheck } from '../../../lib/types'
import { useCheckForm } from '../lib/useCheckForm'
import { ActionMenu } from '../../../components/ActionMenu'
import { Icon } from '../../../components/Icon'
import type { MenuAct } from '../../../components/PopupMenu'
import { CheckMore } from './CheckMore'
import { Hint } from '../../../components/Hint'
import { FieldError } from '../../../components/PasswordField'
import { SegmentedSwitch } from '../../../components/SegmentedSwitch'
import { Select } from '../../../components/Select'
import { TypeChip, TypeIcon } from './TypeMark'

/** A place a draft can be accepted into, by its title under the section. */
export interface DraftPlace { id: number; label: string }

/** What the card needs to draw a draft check as the check it would be (docs/design-system.md § 9.5). */
export interface DraftCardProps {
  facts: DraftOut
  agentName: string
  writtenAt: string
  /** The numbers of the rounds it would join, as words; null for none. */
  joins: string | null
  /** The places its edit offers, its own first. */
  places: DraftPlace[]
  /** An answer to a draft is on its way. */
  busy: boolean
  onAccept: () => void
  onReject: () => void
  onSaveAndAccept: (form: CheckCreate) => void
}

/** What the card draws, and what it tells the page. */
export interface CheckCardProps {
  /** The check, or null for a new one. */
  check: CheckDetail | null
  /** The check's line in the column, which holds its marks. */
  line?: LibraryCheck
  /** The path of the place: the check's own, or the place a new check is written in. */
  crumbs: Crumb[]
  /** The place a new check is written in. */
  placeId: number
  /** The code a new check takes on save. */
  nextCode: string | null
  /** The fields are open: a check being edited, or a new one. */
  editing: boolean
  /** The type a new check starts with, from the address. */
  newType: string | null
  /** What the "⋯" offers. */
  menu: MenuAct[]
  onEdit: () => void
  /** The person is done: the check saved, or null when they cancelled. */
  onDone: (saved: CheckDetail | null) => void
  /** A draft check, drawn as the check it would be; without it the card is a check's. */
  draft?: DraftCardProps
  /** The check is shown to compare with a draft: its one button goes back. */
  onBack?: () => void
}

/** The card. */
export function CheckCard({ check, line, crumbs, placeId, nextCode, editing, newType, menu, onEdit, onDone, draft, onBack }: CheckCardProps) {
  const { slug } = useProject()
  const { t, lang } = useLanguage()
  const form = useCheckForm({ check, nodeId: placeId, type: newType, draft: draft?.facts })
  const title = useRef<HTMLInputElement>(null)
  // the fields ease in when editing starts and out when it ends, not on every draw: a card that opens in edit eases in too
  const [was, setWas] = useState(editing)
  const [phase, setPhase] = useState<'enter' | 'leave' | ''>(editing ? 'enter' : '')
  if (was !== editing) {
    setWas(editing)
    setPhase(editing ? 'enter' : 'leave')
    if (editing) form.reset()
  }

  const card = useRef<HTMLDivElement>(null)
  const cancel = () => { form.reset(); onDone(null) }
  const send = (another: boolean) => draft ? draft.onSaveAndAccept(form.text()) : void form.save(another, (saved) => {
    const joined = joinedWords(saved.joined, t)
    notify.success(`${t('flash.saved')} ${saved.code}${joined && ` · ${joined}`}`)
    if (another) title.current?.focus()
    else onDone(saved)
  })
  // a save asked for with a field empty sends nothing: it marks the empty fields, and the focus moves to the first
  const save = (another: boolean) => form.complete ? send(another) : form.markMissing()
  useEffect(() => {
    if (form.tries) card.current?.querySelector<HTMLElement>('[aria-invalid="true"], .select[data-invalid] .select-trigger')?.focus()
  }, [form.tries])

  useEffect(() => {
    if (editing) title.current?.focus({ preventScroll: true })
  }, [editing])
  useEffect(() => {
    if (!editing) return undefined
    // Esc cancels, unless something that took it first (a list, a menu, a dialog) already did
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape' && !e.defaultPrevented && !document.querySelector('[role=dialog]')) cancel() }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  })

  /** Enter in the last field of a new check saves it and opens another. */
  const enterSaves = (e: React.KeyboardEvent) => {
    if (e.key !== 'Enter' || e.shiftKey || e.nativeEvent.isComposing || check !== null || draft) return
    e.preventDefault()
    if (!form.sending) save(true)
  }

  return (
    <div ref={card} className={`lc-read ${phase}`}>
      <div className="lc-top">
        <nav className="library-path" aria-label={t('nav.path')}>
          {crumbs.map((crumb, i) => (
            <Fragment key={crumb.id}>
              {i > 0 && ' › '}
              {i < crumbs.length - 1 && !draft && !onBack ? <Link to={libraryPath(slug, { place: crumb.id })}>{crumb.title}</Link> : i < crumbs.length - 1 ? crumb.title : <b>{crumb.title}</b>}
            </Fragment>
          ))}
        </nav>
        <Buttons check={check} editing={editing} menu={menu} form={form} onEdit={onEdit} onSave={save} onCancel={cancel} draft={draft} onBack={onBack} />
      </div>
      {draft ? <DraftHead draft={draft} nextCode={form.nodeId === placeId ? nextCode : null} /> : <Head check={check} editing={editing} nextCode={nextCode} />}
      {form.refusal && <div className="error-box" role="alert">{form.refusal.message}</div>}
      {editing
        ? <>
            <input ref={title} className={`fx fx-title ${form.marked?.element ? 'bad' : ''}`} value={form.element} placeholder={t('library.elementPlaceholder')}
              aria-label={t('checks.col.element')} aria-invalid={form.marked?.element || undefined} autoComplete="off" onChange={(e) => form.setElement(e.target.value)} />
            {form.marked?.element && <FieldError>{t('checkForm.missing.element')}</FieldError>}
          </>
        : <h2 className="fx-title">{draft ? draft.facts.element : check?.current.element}</h2>}
      {draft && !editing ? <DraftFacts draft={draft} /> : <Facts check={check} editing={editing} form={form} />}
      {check && line && line.marks.length > 0 && (
        <p className="lc-marks">
          {line.marks.map((mark) => (
            <span key={mark} className={`lb-mark ${mark}`}>
              {mark === 'edited' ? t('library.mark.editedBy', { when: fmtShort(check.current.created.at, lang), by: check.current.created.by, n: check.current.version }) : t(`library.mark.${mark}`)}
            </span>
          ))}
        </p>
      )}
      <Steps check={check} editing={editing} form={form} onEnter={enterSaves} />
      {editing && <CheckMore check={check} form={form} draftNote={draft && t('drafts.saveNote', { agent: draft.agentName })}
        place={draft && <Select label={t('drafts.place')} value={String(form.nodeId)} onChange={(id) => form.setNodeId(Number(id))}
          options={draft.places.map((p) => ({ value: String(p.id), label: p.label }))} />} />}
    </div>
  )
}

/** The head: the code, or "New check" with the code it will take, then its note on the same line; a check's note is who created it, and while editing, what saving does. */
function Head({ check, editing, nextCode }: { check: CheckDetail | null; editing: boolean; nextCode: string | null }) {
  const { t, lang } = useLanguage()
  const [lead, tail = ''] = t('library.codeOnSave').split('{code}')
  // the note after the code takes the room to the line's end and is cut, never wrapped: the head stays one line
  // in both modes, so no word moves when "Edit" opens the fields; the edit's sentence stands where the creation line stood
  const note = check
    ? (editing ? t('library.newVersion', { n: check.current.version + 1 }) : t('library.created', { by: check.created.by, at: fmtShort(check.created.at, lang), n: check.current.version }))
    : `${lead}${nextCode ?? ''}${tail}`
  return (
    <div className="lc-rh">
      {check ? <><span className="code">{check.code}</span><span className="lc-sep" aria-hidden>|</span></> : <><Icon name="ti-plus" /><b>{t('library.newCheck')}</b></>}
      {note ? (
        <Hint text={note} ifCut>
          <span className="lc-note muted small">{check ? note : <>{lead}<span className="code">{nextCode}</span>{tail}</>}</span>
        </Hint>
      ) : <span className="grow" />}
    </div>
  )
}

/** The head of a draft: the dashed pill, who wrote it, and the code it takes, known only at its own place (null: moved). */
function DraftHead({ draft, nextCode }: { draft: DraftCardProps; nextCode: string | null }) {
  const { t, lang } = useLanguage()
  const written = t('drafts.writtenBy', { agent: draft.agentName, time: fmtShort(draft.writtenAt, lang) })
  const [lead, tail = ''] = t('drafts.takesCode').split('{code}')
  return (
    <div className="lc-rh">
      <span className="dr-tag">{t('drafts.tag')}</span><span className="lc-sep" aria-hidden>|</span>
      <span className="lc-note muted small">{written}{nextCode && <> · {lead}<span className="code">{nextCode}</span>{tail}</>}</span>
    </div>
  )
}

/** The facts of a draft: its type and kind, its languages, and the rounds it would join. */
function DraftFacts({ draft: { facts, joins } }: { draft: DraftCardProps }) {
  const { t } = useLanguage()
  const languages = useLanguagesWords(facts)
  return (
    <p className="lc-facts">
      <TypeChip type={facts.check_type as CheckTypeCode} />
      {facts.check_kind === 'scenario' && ` · ${t('library.kindScenario', { n: facts.steps.length })}`}
      {languages && <>{' · '}<Icon name="ti-language" /> {languages}</>}
      {` · ${joins ? t('drafts.joinsRound', { n: joins }) : t('drafts.joinsNone')}`}
    </p>
  )
}

/**
 * The buttons, on the path's line: "Save" stands where "Edit" stood, beside "⋯", "Cancel" before it (design-system.md § 5.1).
 *
 * @param onSave - saves; `true` saves and opens another new check.
 */
function Buttons({ check, editing, menu, form, onEdit, onSave, onCancel, draft, onBack }: {
  check: CheckDetail | null
  editing: boolean
  menu: MenuAct[]
  form: ReturnType<typeof useCheckForm>
  onEdit: () => void
  onSave: (another: boolean) => void
  onCancel: () => void
  draft?: DraftCardProps
  onBack?: () => void
}) {
  const { t } = useLanguage()
  const blocked = form.sending || !!draft?.busy
  if (onBack) {
    return <div className="lc-buttons"><button type="button" className="btn sm" onClick={onBack}><Icon name="ti-arrow-back-up" />{t('drafts.backToDraft')}</button></div>
  }
  if (draft) {
    return (
      <div className="lc-buttons">
        {editing ? (
          <>
            <button type="button" className="btn sm" onClick={onCancel}>{t('common.cancel')}</button>
            <button type="button" className="btn sm primary" disabled={blocked} onClick={() => onSave(false)}><Icon name="ti-check" />{t('drafts.saveAndAccept')}</button>
          </>
        ) : (
          <>
            <button type="button" className="btn sm" onClick={onEdit}><Icon name="ti-edit" />{t('drafts.edit')}</button>
            <button type="button" className="btn sm danger" disabled={draft.busy} onClick={draft.onReject}>{t('drafts.reject')}</button>
            <button type="button" className="btn sm primary" disabled={draft.busy} onClick={draft.onAccept}><Icon name="ti-check" />{t('drafts.accept')}</button>
          </>
        )}
      </div>
    )
  }
  return (
    <div className="lc-buttons">
      {!editing && <button type="button" className="btn sm" onClick={onEdit}><Icon name="ti-edit" />{t('common.edit')}</button>}
      {editing && (
        <>
          <button type="button" className="btn sm" onClick={onCancel}>{t('common.cancel')}</button>
          {!check && <button type="button" className="btn sm" disabled={blocked} onClick={() => onSave(true)}><Icon name="ti-copy" />{t('library.saveAnother')}</button>}
          <button type="button" className="btn sm primary" disabled={blocked} onClick={() => onSave(false)}>
            <Icon name="ti-device-floppy" />{t('common.save')}
          </button>
        </>
      )}
      {check && <ActionMenu icon="ti-dots" label={t('open.more')} acts={menu} />}
    </div>
  )
}

/** Return the words for the languages a text is checked in; null with no text, or for a project with no product language. */
function useLanguagesWords(text: Pick<DraftOut, 'languages' | 'product_language_ids'> | null): string | null {
  const { boot } = useProject()
  const { t, lang } = useLanguage()
  if (!text || boot.product_languages.length === 0) return null
  if (text.languages === 'some') return joinNames(boot.product_languages.filter((l) => text.product_language_ids.includes(l.id)).map((l) => l.name), lang)
  return t(text.languages === 'all' ? 'productLanguages.all' : 'productLanguages.none')
}

/** The facts' line: the type and kind with the last result; edited, the type as a select inside its pill and the kind as a switch. */
function Facts({ check, editing, form }: { check: CheckDetail | null; editing: boolean; form: ReturnType<typeof useCheckForm> }) {
  const { boot, label, nameOf } = useProject()
  const { t } = useLanguage()
  const round = boot.round_in_view
  const result = check?.current_result ? nameOf(label('results', check.current_result.result)) : undefined
  const last = round && check && (result ? t('library.lastResult', { n: round.number, result }) : t('library.lastResultNone', { n: round.number }))
  const languages = useLanguagesWords(check)
  if (!editing && check) {
    return (
      <p className="lc-facts">
        <TypeChip type={check.current.check_type} />
        {/* a field check says nothing of its kind: one step is the common case, and "Field" told the reader nothing */}
        {check.check_kind === 'scenario' && ` · ${t('library.kindScenario', { n: check.current.steps.length })}`}
        {languages && <>{' · '}<Icon name="ti-language" /> {languages}</>}
        {last && ` · ${last}`}
      </p>
    )
  }
  return (
    <div className="lc-facts fx-facts">
      <div className="fx-type">
        <TypeIcon type={form.checkType as CheckTypeCode} />
        <Select label={t('checkForm.checkType')} value={form.checkType} onChange={form.setCheckType}
          options={boot.lookups.check_types.map((ct) => ({ value: ct.code, label: nameOf(ct) ?? ct.code }))} />
      </div>
      <SegmentedSwitch label={t('checkForm.kind')} value={form.kind} onChange={form.setKind}
        options={[{ value: 'field', label: t('library.kindFieldSwitch') }, { value: 'scenario', label: t('library.kindScenarioSwitch') }]} />
      {last && <span className="muted">{last}</span>}
    </div>
  )
}

/** A step's field: its name with its icon, then the words in a flat box, or the box as a field that grows with its text. */
function StepField({ icon, label, editing, value, placeholder, aria, missing, onChange, onKeyDown }: {
  icon: string
  label: string
  editing: boolean
  value: string
  placeholder: string
  aria: string
  /** What the empty field needs, said under it once a save was asked for; null while nothing is marked. */
  missing: string | null
  onChange: (value: string) => void
  onKeyDown?: (e: React.KeyboardEvent) => void
}) {
  return (
    <>
      <div className="fx-label"><Icon name={icon} />{label}</div>
      {editing
        ? <textarea className={`fx fx-box ${missing ? 'bad' : ''}`} rows={1} value={value} placeholder={placeholder} aria-label={aria}
            aria-invalid={missing ? true : undefined} onChange={(e) => onChange(e.target.value)} onKeyDown={onKeyDown} />
        : <div className="fx-box">{value}</div>}
      {missing && <FieldError>{missing}</FieldError>}
    </>
  )
}

/**
 * The steps: each one a block under its name ("Step 1") with the two fields every step has, "What to do" and "Expected
 * outcome", as flat boxes; editing, the boxes turn into fields that grow with their text, with a delete button by the
 * step's name and, for a scenario, "+ Step" under them. A step folds under its name, where a line of "What to do" says
 * what it is.
 *
 * @param onEnter - the key press in the last field of a new check.
 */
function Steps({ check, editing, form, onEnter }: {
  check: CheckDetail | null
  editing: boolean
  form: ReturnType<typeof useCheckForm>
  onEnter: (e: React.KeyboardEvent) => void
}) {
  const { t } = useLanguage()
  // the folded steps by position, kept while the card goes from words to fields and back
  const [folded, setFolded] = useState<number[]>([])
  const steps = !editing && check ? check.current.steps : form.steps
  const last = steps.length - 1
  const toggle = (i: number) => setFolded((now) => (now.includes(i) ? now.filter((x) => x !== i) : [...now, i]))
  const remove = (i: number) => {
    setFolded((now) => now.filter((x) => x !== i).map((x) => (x > i ? x - 1 : x)))
    form.removeStep(i)
  }
  return (
    <>
      <ol className="lc-steps">
        {steps.map((s, i) => {
          const marked = editing ? form.marked?.steps[i] : undefined
          // a step with a field a save waits on stays open, so its mark and its line are seen
          const open = !folded.includes(i) || !!(marked?.action || marked?.expected)
          return (
            <li key={i} className="lc-step">
              <div className="lc-step-head">
                <button type="button" className="lc-step-toggle" aria-expanded={open} onClick={() => toggle(i)}>
                  <span className={`lt-fold ${open ? 'open' : ''}`}><Icon name="ti-chevron-left" /></span>
                  <b>{t('check.stepN', { n: i + 1 })}</b>
                  {!open && <span className="lc-step-sum muted">{s.action}</span>}
                </button>
                {editing && (
                  <button type="button" className="icon-btn fx-del" disabled={steps.length === 1} aria-label={`${t('checkForm.deleteStep')} ${i + 1}`}
                    onClick={() => remove(i)}><Icon name="ti-trash" /></button>
                )}
              </div>
              {open && (
                <>
                  <StepField icon="ti-list-numbers" label={t('check.whatToDo')} editing={editing} value={s.action} placeholder={t('checkForm.actionPlaceholder')}
                    aria={`${i + 1}: ${t('check.whatToDo')}`} missing={marked?.action ? t('checkForm.missing.action') : null}
                    onChange={(action) => form.setStep(i, { action })} />
                  <StepField icon="ti-target" label={t('check.expected')} editing={editing} value={s.expected} placeholder={t('checkForm.expectedPlaceholder')}
                    aria={`${i + 1}: ${t('checkForm.whatShouldHappen')}`} missing={marked?.expected ? t('checkForm.missing.expected') : null}
                    onChange={(expected) => form.setStep(i, { expected })}
                    onKeyDown={i === last ? onEnter : undefined} />
                </>
              )}
            </li>
          )
        })}
      </ol>
      {editing && form.kind === 'scenario' && (
        <button type="button" className="btn sm lb-addstep" onClick={form.addStep}><Icon name="ti-plus" />{t('checkForm.addStep')}</button>
      )}
    </>
  )
}
