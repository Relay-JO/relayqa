/**
 * "My account": what a person changes about themself, and no one else changes for them.
 *
 * A card about you, then four tabs (docs/design-system.md § 9.5). Profile is one card in four sections, the profile, the
 * preferences, the email and the password, each read until "Edit" opens its form, one at a time; My sign-ins is the
 * security log's list of the person's own sign-ins; My agents (MyAgents.tsx) and My invitations (MyInvitations.tsx, its
 * count on the tab) are their lists.
 */
import { useMemo, useState, type FormEvent, type ReactNode } from 'react'
import { Link, Navigate } from 'react-router-dom'

import { Icon } from '../../../components/Icon'
import { SectionHead, SectionRead } from '../../../components/SectionHead'
import { MyAgents } from '../components/MyAgents'
import { MyInvitations } from '../components/MyInvitations'
import { FieldError, NewPasswordFields, PasswordField, passwordsMatch } from '../../../components/PasswordField'
import { SecurityLogTable } from '../components/SecurityLogTable'
import { Select } from '../../../components/Select'
import type { MessageKey } from '../../../i18n/en'
import { LANGS, translate, useLanguage, type Lang } from '../../../i18n/language'
import { cancelEmailChange, changeEmail, changePassword, mySignIns, setNotifyEvery, updateProfile } from '../../../lib/apiClient'
import { useBell } from '../../../lib/bell'
import { allZones, browserZone, zoneLabel } from '../../../lib/format'
import { notify } from '../../../lib/notify'
import { useSession, zoneToSave } from '../../../lib/SessionContext'
import type { Me } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'
import { pathOf, useSlug } from '../../../lib/pages'

/** The range the server checks (catalog.STALL_DAYS_MIN/MAX); test_the_stall_range_is_written_once holds them equal. */
const STALL_DAYS = { min: 1, max: 30 }

/** The list's value of an automatic zone. */
const AUTOMATIC = ''

/** A tab of the account page. */
type AccountTab = 'profile' | 'security' | 'agents' | 'invitations'

/**
 * The account page, on the tab the address names.
 *
 * Opened from a project (`/p/:slug/account`) it is a page of that project, so the bar keeps the project; opened with no
 * project (`/account`) it stands outside any project, in the same frame, as the projects page does.
 */
export function AccountPage({ tab }: { tab: AccountTab }) {
  const { t } = useLanguage()
  const { me, ready, setMe } = useSession()
  const slug = useSlug()
  // the tab's count comes in the bell's answer: the page sends its tab's read alone (.claude/rules/architecture.md § Performance)
  const waiting = useBell()?.invitations_waiting ?? 0
  if (!ready) return <div className="account-page"><div className="loading">{t('common.loading')}</div></div>
  if (!me) return <Navigate to={pathOf('signIn')} replace />
  return (
    <div className="account-page">
      <YouCard me={me} waiting={waiting} />
      <nav className="kind-tabs" aria-label={t('account.title')}>
        <Link to={pathOf('account', { slug })} className={`kind-tab ${tab === 'profile' ? 'on' : ''}`} aria-current={tab === 'profile' ? 'page' : undefined}>
          <Icon name="ti-user" />{t('account.profile')}
        </Link>
        <Link to={pathOf('accountSecurity', { slug })} className={`kind-tab ${tab === 'security' ? 'on' : ''}`} aria-current={tab === 'security' ? 'page' : undefined}>
          <Icon name="ti-shield-lock" />{t('account.signIns')}
        </Link>
        <Link to={pathOf('accountAgents', { slug })} className={`kind-tab ${tab === 'agents' ? 'on' : ''}`} aria-current={tab === 'agents' ? 'page' : undefined}>
          <Icon name="ti-robot" />{t('account.agents')}
        </Link>
        <Link to={pathOf('accountInvitations', { slug })} className={`kind-tab ${tab === 'invitations' ? 'on' : ''}`} aria-current={tab === 'invitations' ? 'page' : undefined}>
          <Icon name="ti-mail-opened" />{t('invitations.title')}{waiting > 0 && <b>{waiting}</b>}
        </Link>
      </nav>
      {tab === 'profile' && <AccountCard me={me} onSaved={setMe} />}
      {tab === 'security' && <SignInsPart />}
      {tab === 'agents' && <MyAgents />}
      {tab === 'invitations' && <MyInvitations />}
    </div>
  )
}

/** The card about the person at the page's head: their letter, name, email, the admin's badge, and what they hold. */
function YouCard({ me, waiting }: { me: Me; waiting: number }) {
  const { t, tn } = useLanguage()
  // a count of 0 draws nothing (design-system.md § 9.5)
  const facts = ([['ti-folders', 'account.projects', me.projects], ['ti-robot', 'account.agents', me.agents],
    ['ti-mail-opened', 'account.waiting', waiting]] as const).filter(([, , n]) => n > 0)
  return (
    <div className="card acc-you">
      <span className={`avatar ${me.is_admin ? 'is-admin' : ''}`} aria-hidden="true">{[...me.name][0]}</span>
      <div className="acc-you-text">
        <h1>{me.name}{me.is_admin && <span className="badge t-warning">{t('account.admin')}</span>}</h1>
        <span className="ltr">{me.email}</span>
        {facts.length > 0 && (
          <div className="acc-you-facts">
            {facts.map(([icon, key, n]) => <span key={key}><Icon name={icon} />{tn(key, n)}</span>)}
          </div>
        )}
      </div>
    </div>
  )
}

/** The person's own sign-in attempts, with what to do about one that is not theirs. */
function SignInsPart() {
  const { t, tn } = useLanguage()
  return (
    <section className="sign-ins">
      <SecurityLogTable load={mySignIns} own heading={t('account.signIns')} holds={(n) => `${tn('securityLog.times', n)} · ${t('account.signInsSub')}`} />
      <div className="hint-line">{t('account.signInsHint')}</div>
    </section>
  )
}

/** A section of Profile's one card (design-system.md § 9.5). */
type AccountSection = 'profile' | 'preferences' | 'email' | 'password'

/** What a section takes: the account, where a save goes, and whether it is open, with the ways to open and close it. */
interface SectionProps {
  me: Me
  onSaved: (me: Me) => void
  open: boolean
  onEdit: () => void
  onClose: () => void
}

/**
 * Profile's one card (design-system.md § 9.5): four sections, each read until "Edit" opens its form; one is open at a time. A section's
 * key holds whether it is open, so closing it, by "Cancel", a save or another's "Edit", drops what was typed in it.
 */
function AccountCard({ me, onSaved }: { me: Me; onSaved: (me: Me) => void }) {
  const [open, setOpen] = useState<AccountSection | null>(null)
  const take = (key: AccountSection) => ({ me, onSaved, open: open === key, onEdit: () => setOpen(key), onClose: () => setOpen(null) })
  return (
    <div className="list-frame acc-card">
      <ProfileSection key={`profile-${me.name}-${open === 'profile'}`} {...take('profile')} />
      <PreferencesSection key={`prefs-${me.lang}-${me.stall_days}-${me.time_zone}-${me.time_zone_picked}-${open === 'preferences'}`} {...take('preferences')} />
      <EmailSection key={`email-${me.email}-${me.email_waiting?.email ?? ''}-${open === 'email'}`} {...take('email')} />
      <PasswordSection key={`password-${open === 'password'}`} {...take('password')} />
    </div>
  )
}

/** The person's name, as every record shows it: read, or its field once "Edit" opens it. */
function ProfileSection({ me, onSaved, open, onEdit, onClose }: SectionProps) {
  const { t } = useLanguage()
  const [name, setName] = useState(me.name)
  const { execute, refusal } = useCommand()

  /** Save the name; the save sends the whole profile, so the preferences go as the session holds them. */
  async function save(e: FormEvent) {
    e.preventDefault()
    await execute(() => updateProfile({ name, lang: me.lang, stall_days: me.stall_days, time_zone: zoneToSave(me) }), (saved) => {
      onSaved(saved)
      onClose()
      notify.success(t('account.profileSaved'))
    })
  }

  return (
    <form className="acc-section" aria-label={t('account.profile')} onSubmit={save}>
      <SectionHead icon="ti-user" name={t('account.profile')} open={open} onEdit={onEdit} onClose={onClose}
        act={<button type="submit" className="btn sm primary" disabled={!name.trim()}><Icon name="ti-device-floppy" />{t('common.save')}</button>} />
      {open
        ? (
          <div className="acc-section-body">
            <label className="field-label" htmlFor="account-name">{t('common.name')}</label>
            <input id="account-name" className={`field ${refusal ? 'bad' : ''}`} value={name} onChange={(e) => setName(e.target.value)} />
            {refusal && <FieldError>{refusal.message}</FieldError>}
            <div className="hint-line">{t('account.nameHint')}</div>
          </div>
        )
        : <SectionRead lines={[[t('common.name'), me.name]]} />}
    </form>
  )
}

/**
 * The list of time zones: automatic, then every zone, in the tool's `Select`: its first letters reach a city on the
 * open list and on the closed button (`identity.test.tsx` holds it). The zones are read once a form, about 90ms.
 */
function ZoneField({ value, onChange }: { value: string; onChange: (zone: string) => void }) {
  const { t } = useLanguage()
  const zones = useMemo(() => allZones(), [])
  const options = [
    { value: AUTOMATIC, label: t('account.timeZoneAuto', { zone: zoneLabel(browserZone()) }) },
    // a zone picked in another browser, whose list names it another way (Kolkata, Calcutta)
    ...(value !== AUTOMATIC && !zones.some((zone) => zone.name === value) ? [{ value, label: zoneLabel(value) }] : []),
    ...zones.map((zone) => ({ value: zone.name, label: zone.label })),
  ]
  return <Select label={t('account.timeZone')} value={value} options={options} onChange={onChange} />
}

/** The UI language, the days of the person's own stall and their time zone: how the tool works for them. */
function PreferencesSection({ me, onSaved, open, onEdit, onClose }: SectionProps) {
  const { t } = useLanguage()
  const [lang, setLang] = useState<Lang>(me.lang)
  // kept as typed: a number state would turn a cleared field into "0"
  const [days, setDays] = useState(String(me.stall_days))
  const [zone, setZone] = useState<string>(zoneToSave(me) ?? AUTOMATIC)
  const { execute, refusal } = useCommand()

  /** Save the language, the stall days and the zone; the session then moves the UI to the language and the zone. */
  async function save(e: FormEvent) {
    e.preventDefault()
    await execute(() => updateProfile({ name: me.name, lang, stall_days: Number(days), time_zone: zone === AUTOMATIC ? null : zone }), (saved) => {
      onSaved(saved)
      onClose()
      notify.success(translate(lang, 'account.preferencesSaved'))
    })
  }

  return (
    // noValidate: a number out of range reaches the server, whose refusal stands under the field in the tool's words
    <form className="acc-section" aria-label={t('account.preferences')} onSubmit={save} noValidate>
      <SectionHead icon="ti-adjustments" name={t('account.preferences')} open={open} onEdit={onEdit} onClose={onClose}
        act={<button type="submit" className="btn sm primary"><Icon name="ti-device-floppy" />{t('common.save')}</button>} />
      {open
        ? (
          <div className="acc-section-body">
            <span className="field-label">{t('account.lang')}</span>
            <Select label={t('account.lang')} value={lang} onChange={(v) => setLang(v as Lang)}
              options={LANGS.map((code) => ({ value: code, label: translate(code, 'lang.name') }))} />
            <div className="hint-line">{t('account.langHint')}</div>
            <label className="field-label" htmlFor="account-stall">{t('account.stallDays')}</label>
            <div className="stall-days">
              <input id="account-stall" className={`field ltr ${refusal ? 'bad' : ''}`} type="number" min={STALL_DAYS.min}
                max={STALL_DAYS.max} value={days} onChange={(e) => setDays(e.target.value)} />
              <span>{t('account.stallDaysUnit')}</span>
            </div>
            {refusal && <FieldError>{refusal.message}</FieldError>}
            <div className="hint-line">{t('account.stallDaysHint')}</div>
            <span className="field-label">{t('account.timeZone')}</span>
            <ZoneField value={zone} onChange={setZone} />
            <div className="hint-line">{t('account.timeZoneHint')}</div>
          </div>
        )
        : <SectionRead lines={[[t('account.lang'), translate(me.lang, 'lang.name')], [t('account.stallDays'), `${me.stall_days} ${t('account.stallDaysUnit')}`],
          [t('account.timeZone'), me.time_zone_picked ? zoneLabel(me.time_zone) : t('account.timeZoneAuto', { zone: zoneLabel(me.time_zone) })]]} />}
    </form>
  )
}

/** The intervals of the notifications email, as the list offers them. */
const EVERY = ['off', '15', '30', '60', '360', '720'] as const

/** The email, changed only with the current password, and how often the notifications are emailed. */
function EmailSection({ me, onSaved, open, onEdit, onClose }: SectionProps) {
  const { t } = useLanguage()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const { execute, refusal } = useCommand()

  /** Send the new email with the current password. */
  async function save(e: FormEvent) {
    e.preventDefault()
    await execute(() => changeEmail({ email, current_password: password }), (changed) => {
      // the form empties here, not only when the card is drawn again: the same email in another spelling changes nothing
      setEmail('')
      setPassword('')
      onSaved(changed)
      onClose()
      if (me.email_on) notify.success(t('account.emailConfirmSent'))
      else notify.success(t('account.emailChanged'), changed.email)
    })
  }

  /** Cancel the new email that waits for its link. */
  async function cancel() {
    await execute(() => cancelEmailChange(), (kept) => {
      onSaved(kept)
      notify.success(t('account.emailCancelled'))
    })
  }

  /** Save how often the notifications are emailed, as soon as it is picked. */
  async function pick(every: typeof EVERY[number]) {
    await execute(() => setNotifyEvery(every === 'off' ? null : Number(every)), (saved) => {
      onSaved(saved)
      if (every === 'off') notify.success(t('account.notifyEveryOff'))
      else notify.success(t('account.notifyEverySaved', { every: t(`account.every.${every}`).toLowerCase() }))
    })
  }

  const lines: [string, ReactNode][] = [[t('account.currentEmail'), <span className="ltr">{me.email}</span>]]
  if (me.email_waiting) {
    lines.push([t('account.emailWaiting'), <><span className="ltr">{me.email_waiting.email}</span>{' '}
      <span className="note">{t('account.emailWaitingNote')}</span>{' '}
      <a href="#cancel" className="lnk" onClick={(e) => { e.preventDefault(); void cancel() }}>{t('account.emailCancel')}</a></>])
  }
  if (me.email_on) {
    lines.push([t('account.notifyEvery'), <>
      <Select compact label={t('account.notifyEvery')}
        value={me.notify_every === null ? 'off' : String(me.notify_every)}
        onChange={(v) => void pick(v as typeof EVERY[number])}
        options={EVERY.map((v) => ({ value: v, label: t(`account.every.${v}` as MessageKey) }))} />
      <div className="note">{t('account.notifyEveryNote')}</div></>])
  }

  const wrongPassword = refusal?.code === 'PASSWORD_WRONG'
  return (
    <form className="acc-section" aria-label={t('person.email')} onSubmit={save}>
      <SectionHead icon="ti-mail" name={t('person.email')} open={open} onEdit={onEdit} onClose={onClose}
        act={<button type="submit" className="btn sm primary" disabled={!email.trim() || !password}>{t('account.changeEmail')}</button>} />
      {open
        ? (
          <div className="acc-section-body">
            <label className="field-label" htmlFor="account-email">{t('account.newEmail')}</label>
            <input id="account-email" className={`field ${refusal && !wrongPassword ? 'bad' : ''}`} type="email" dir="ltr"
              autoComplete="off" value={email} onChange={(e) => setEmail(e.target.value)} />
            {refusal && !wrongPassword && <FieldError>{refusal.message}</FieldError>}
            <PasswordField label={t('account.currentPassword')} value={password} onChange={setPassword}
              error={wrongPassword ? refusal.message : null} hint={t(me.email_on ? 'account.emailHintByEmail' : 'account.emailHint')} />
          </div>
        )
        : <SectionRead lines={lines} />}
    </form>
  )
}

/** The password: the current one, then the new one typed twice. */
function PasswordSection({ open, onEdit, onClose }: SectionProps) {
  const { t } = useLanguage()
  const empty = { current: '', next: '', confirm: '' }
  const [form, setForm] = useState(empty)
  const [checked, setChecked] = useState(false)
  const { execute, refusal } = useCommand()

  /** Send the change once the two new passwords match. */
  async function save(e: FormEvent) {
    e.preventDefault()
    setChecked(true)
    if (!passwordsMatch(form.next, form.confirm)) return
    await execute(() => changePassword({ current_password: form.current, new_password: form.next }), () => {
      setForm(empty)
      setChecked(false)
      onClose()
      notify.success(t('account.passwordChanged'))
    })
  }

  const wrongCurrent = refusal?.code === 'PASSWORD_WRONG'
  return (
    <form className="acc-section" aria-label={t('password.label')} onSubmit={save}>
      <SectionHead icon="ti-key" name={t('password.label')} open={open} onEdit={onEdit} onClose={onClose}
        act={<button type="submit" className="btn sm primary" disabled={!form.current || !form.next || !form.confirm}>{t('account.changePassword')}</button>} />
      {open
        ? (
          <div className="acc-section-body">
            <PasswordField label={t('account.currentPassword')} value={form.current} onChange={(current) => setForm({ ...form, current })}
              error={wrongCurrent ? refusal.message : null} />
            <NewPasswordFields label={t('account.newPassword')} value={form.next} confirm={form.confirm} checked={checked}
              error={refusal && !wrongCurrent ? refusal.message : null} onChange={(next) => setForm({ ...form, next })}
              onConfirm={(confirm) => setForm({ ...form, confirm })} />
          </div>
        )
        : <SectionRead lines={[[t('password.label'), t('account.passwordHidden')]]} />}
    </form>
  )
}
