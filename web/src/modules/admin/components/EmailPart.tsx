/**
 * The Email part of "Tool settings" (design-system § 9.5): its state, the mail server read as lines until "Edit",
 * the switch, the test message, and what happened (the failed messages, the last turn-off).
 */
import { useState, type FormEvent, type ReactNode } from 'react'

import { Icon } from '../../../components/Icon'
import { SectionHead, SectionRead } from '../../../components/SectionHead'
import { Callout } from '../../../components/AuthShell'
import { Hint } from '../../../components/Hint'
import { FieldError, PasswordField } from '../../../components/PasswordField'
import { RefusalNote } from '../../../components/RefusalNote'
import { Select } from '../../../components/Select'
import { useLanguage } from '../../../i18n/language'
import { saveMailServer, sendTestMessage, setEmailOn, type RefusalCode } from '../../../lib/apiClient'
import { fmtShort } from '../../../lib/format'
import { notify } from '../../../lib/notify'
import type { MailServerIn, ToolSettings } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'
import { useSession } from '../../../lib/SessionContext'

/** The fields as typed: the port a string, so a cleared field stays cleared. */
type MailForm = Required<Omit<MailServerIn, 'port' | 'password'>> & { port: string; password: string }

/** The field a refusal stands under; any other refusal stands alone. */
const FIELD_OF: Partial<Record<RefusalCode, keyof MailForm>> = { TOOL_ADDRESS_INVALID: 'tool_address', EMAIL_INVALID: 'sender' }

/** The ports the server takes; admin.test.tsx holds them equal to `MailServerIn` in web/openapi.json. */
const PORT = { min: 1, max: 65535 }

/** Return whether the port as typed is one the server takes. */
function isPort(typed: string): boolean {
  const port = Number(typed)
  return Number.isInteger(port) && port >= PORT.min && port <= PORT.max
}

/** Return the fields as they open: the saved values, or the browser's address while nothing is saved. */
function formOf(email: ToolSettings['email']): MailForm {
  return {
    tool_address: email.tool_address ?? window.location.origin, host: email.host ?? '', port: String(email.port),
    security: email.security, user_name: email.user_name, password: '', sender: email.sender ?? '',
  }
}

/** A field of the form: its label, its input, a refusal that belongs to it, then its hint. */
function MailField({ id, label, value, onChange, type = 'text', placeholder, error, hint }: {
  id: string; label: string; value: string; onChange: (value: string) => void; type?: 'text' | 'number'
  placeholder?: string; error?: string; hint?: ReactNode
}) {
  return (
    <>
      <label className="field-label" htmlFor={id}>{label}</label>
      <input id={id} className={`field ${error ? 'bad' : ''}`} dir="ltr" type={type} autoComplete="off" value={value}
        placeholder={placeholder} onChange={(e) => onChange(e.target.value)} />
      {error && <FieldError>{error}</FieldError>}
      {hint && <div className="hint-line">{hint}</div>}
    </>
  )
}

/** The Email part: `settings` as the page holds them, and `onSaved` takes each write's whole answer. */
export function EmailPart({ settings, onSaved }: { settings: ToolSettings; onSaved: (next: ToolSettings) => void }) {
  const { t, tn, lang } = useLanguage()
  const { me, setMe } = useSession()
  const { email } = settings
  const notSet = email.state === 'not_set'
  const on = email.state === 'on'
  const [editing, setEditing] = useState(false)
  const [form, setForm] = useState(() => formOf(email))
  // two commands: the form's refusal stands under its field, whatever the switch or the test do meanwhile
  const { execute: executeSave, sending: saving, refusal, setRefusal } = useCommand()
  const { execute: executeAct, sending: acting, refusal: actRefused, setRefusal: setActRefused } = useCommand()
  // one write at a time: each answer is the whole settings, so a later answer of an older write would put old values back
  const busy = saving || acting
  const open = editing || notSet
  const securityName: Record<MailForm['security'], string> = { starttls: 'STARTTLS', ssl: 'SSL', none: t('adminSettings.securityNone') }
  const set = (field: keyof MailForm) => (value: string) => setForm({ ...form, [field]: value })
  const errorOf = (field: keyof MailForm) => (refusal && FIELD_OF[refusal.code] === field ? refusal.message : undefined)
  const ready = form.tool_address.trim() && form.host.trim() && isPort(form.port) && form.sender.trim()
  // the server keeps no password with no user name: the field stays closed, so nothing typed is lost
  const hasUser = !!form.user_name.trim()

  /** Open the fields on the saved values, or close them; what was typed and refused goes either way. */
  function edit(next: boolean) {
    setForm(formOf(email))
    setRefusal(null)
    setEditing(next)
  }

  /** Save the server; an empty password field keeps the saved password. */
  async function save(e: FormEvent) {
    e.preventDefault()
    await executeSave(() => saveMailServer({ ...form, port: Number(form.port), password: form.password || null }), (next) => {
      onSaved(next)
      // My agents writes the tool's address in each client's setup: the session holds the one saved
      if (me) setMe({ ...me, tool_address: next.email.tool_address })
      setEditing(false)
      setActRefused(null)
      notify.success(t('adminSettings.mailSaved'))
    })
  }

  /** Turn email on or off, and say which. */
  async function toggle() {
    await executeAct(() => setEmailOn(!on), (next) => {
      onSaved(next)
      if (me) setMe({ ...me, email_on: next.email.state === 'on' })
      notify.success(t(next.email.state === 'on' ? 'adminSettings.emailTurnedOn' : 'adminSettings.emailTurnedOff'))
    })
  }

  /** Send the test message; a refused delivery comes in the answer, as `last_test.failure`, and a server saved meanwhile leaves no result. */
  async function test() {
    await executeAct(() => sendTestMessage(), (next) => {
      onSaved(next)
      const result = next.email.last_test
      if (result?.failure) notify.error(t('adminSettings.testFailedToast', { reason: result.failure }))
      else if (result) notify.success(t('adminSettings.testSent', { email: next.email.admin_email }))
    })
  }

  const badge = (
    <span className={`badge plain ${on ? 't-success' : 't-neutral'}`}>
      {t(notSet ? 'adminSettings.emailNotSet' : on ? 'adminSettings.emailOn' : 'adminSettings.emailOff')}
    </span>
  )
  const lastTest = email.last_test
  const turnedOff = email.state === 'off' ? email.turned_off_at : null
  return (
    <div className="list-frame acc-card mail-part">
      <form className="acc-section" aria-label={t('adminSettings.email')} onSubmit={save}>
        <SectionHead icon="ti-mail" name={t('adminSettings.email')} badge={badge} open={open} cancel={!notSet} busy={busy}
          onEdit={() => edit(true)} onClose={() => edit(false)}
          act={<button type="submit" className="btn sm primary" disabled={!ready || busy}><Icon name="ti-device-floppy" />{t('common.save')}</button>} />
        <div className="acc-section-body">
          <div className="setting">
            <div className="grow">
              <div className="hint-line">{t(notSet ? 'adminSettings.emailNoteNotSet' : on ? 'adminSettings.emailNoteOn' : 'adminSettings.emailNoteOff')}</div>
            </div>
            <Hint text={notSet ? t('adminSettings.saveFirst') : null}>
              <button type="button" role="switch" aria-checked={on} aria-label={t('adminSettings.emailSwitch')}
                className={`switch ${on ? 'on' : ''}`} disabled={notSet || busy} onClick={() => void toggle()}></button>
            </Hint>
          </div>
          {open
            ? (
              <div className="mail-grid">
                <div className="full">
                  <MailField id="mail-address" label={t('adminSettings.toolAddress')} value={form.tool_address} onChange={set('tool_address')}
                    error={errorOf('tool_address')}
                    hint={<>{t('adminSettings.toolAddressHint')}{notSet && <> {t('adminSettings.toolAddressTaken')}</>}</>} />
                </div>
                <div>
                  <MailField id="mail-host" label={t('adminSettings.mailHost')} value={form.host} onChange={set('host')}
                    placeholder="smtp.example.com" />
                </div>
                <div className="mail-port">
                  <div><MailField id="mail-port" label={t('adminSettings.mailPort')} type="number" value={form.port} onChange={set('port')} /></div>
                  <div>
                    <span className="field-label">{t('adminSettings.mailSecurity')}</span>
                    <Select label={t('adminSettings.mailSecurity')} value={form.security} onChange={set('security')}
                      options={Object.entries(securityName).map(([value, label]) => ({ value, label }))} />
                  </div>
                </div>
                <div><MailField id="mail-user" label={t('adminSettings.userName')} value={form.user_name} onChange={set('user_name')} /></div>
                <div>
                  <PasswordField label={t('password.label')} value={hasUser ? form.password : ''} onChange={set('password')} autoComplete="new-password"
                    disabled={!hasUser} placeholder={hasUser && email.has_password ? t('account.passwordHidden') : undefined}
                    hint={!hasUser ? t('adminSettings.passwordNeedsUser') : email.has_password ? t('adminSettings.passwordHint') : undefined} />
                </div>
                <div className="full">
                  <MailField id="mail-sender" label={t('adminSettings.sender')} value={form.sender} onChange={set('sender')}
                    placeholder="qa@example.com" error={errorOf('sender')} hint={t('adminSettings.senderHint')} />
                </div>
              </div>
            )
            : (
              <SectionRead lines={[
                [t('adminSettings.toolAddress'), <span className="ltr">{email.tool_address}</span>],
                [t('adminSettings.mailServer'), <span className="ltr">{`${email.host}:${email.port} · ${securityName[email.security]}`}</span>],
                [t('adminSettings.userName'), <span className="ltr">{email.user_name || '—'}</span>],
                [t('password.label'), <span className="ltr">{email.has_password ? t('account.passwordHidden') : '—'}</span>],
                [t('adminSettings.sender'), <span className="ltr">{email.sender}</span>],
              ]} />
            )}
          <RefusalNote box message={refusal && !FIELD_OF[refusal.code] ? refusal.message : actRefused?.message} />
          <div className="mail-actions">
            {/* the test goes to the saved server: what is typed in the open fields is not tested */}
            <button type="button" className="btn" disabled={open || busy} onClick={() => void test()}>
              <Icon name="ti-send" />{t('adminSettings.sendTest')}
            </button>
          </div>
          <div className="hint-line">{open ? t('adminSettings.saveFirst') : t('adminSettings.testHint', { email: email.admin_email })}</div>
          {(lastTest || email.failed > 0 || turnedOff) && (
            <div className="mail-state">
              {lastTest && (lastTest.failure === null
                ? <div className="ok"><Icon name="ti-circle-check" /> {t('adminSettings.testArrived', { when: fmtShort(lastTest.at, lang), email: lastTest.to })}</div>
                : <div className="bad"><Icon name="ti-alert-circle" /> {t('adminSettings.testFailed', { when: fmtShort(lastTest.at, lang), reason: lastTest.failure })}</div>)}
              {email.failed > 0 && (
                <Callout tone="danger">
                  <b>{tn('adminSettings.failedTitle', email.failed)}</b>{' '}
                  {tn('adminSettings.failedBody', email.tries, { when: fmtShort(email.failed_at, lang), reason: email.failed_reason ?? '' })}
                </Callout>
              )}
              {turnedOff && (
                <Callout tone="neutral">
                  {t('adminSettings.turnedOff', { when: fmtShort(turnedOff, lang) })}
                  {email.removed > 0 && <> {tn('adminSettings.removed', email.removed)}</>}
                </Callout>
              )}
            </div>
          )}
        </div>
      </form>
    </div>
  )
}
