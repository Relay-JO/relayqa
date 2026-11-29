/**
 * The first run: create the admin.
 *
 * It asks for the setup code the server printed in its console and wrote to its data folder, so whoever reaches the
 * address first cannot become the admin. The password is typed twice; the match is checked here, and the server takes
 * one password. Once the first run is done the page leads to the sign-in.
 */
import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'

import { AuthShell, Callout } from '../../../components/AuthShell'
import { FieldError, NewPasswordFields, passwordsMatch } from '../../../components/PasswordField'
import { useLanguage } from '../../../i18n/language'
import { firstRun, type RefusalCode } from '../../../lib/apiClient'
import { useSession } from '../../../lib/SessionContext'
import { useCommand } from '../../../lib/useCommand'
import { useLoad } from '../../../lib/useLoad'
import { homeOf } from '../../../lib/pages'
import { pathOf } from '../../../lib/pages'

/** The field each rejection of the first run stands beside; any other stands above the button. */
const FIELD_OF: Partial<Record<RefusalCode, 'setupCode' | 'name' | 'email' | 'password'>> = {
  SETUP_CODE_INVALID: 'setupCode', PERSON_NAME_REQUIRED: 'name', EMAIL_INVALID: 'email', EMAIL_TAKEN: 'email',
  PASSWORD_TOO_SHORT: 'password',
}

/** The first-run page. */
export function FirstRunPage() {
  const { t } = useLanguage()
  const { setMe } = useSession()
  const navigate = useNavigate()
  const { data: state, error: loadError } = useLoad('GET /api/first-run', {})
  const [form, setForm] = useState({ setupCode: '', name: '', email: '', password: '', confirm: '' })
  const [checked, setChecked] = useState(false)
  const { execute, sending, refusal } = useCommand()

  useEffect(() => {
    if (state?.state === 'done') navigate(pathOf('signIn'), { replace: true })
  }, [state, navigate])

  /** Return the rejection that belongs to a field, if the server sent one. */
  const errorOf = (field: string) => (refusal && FIELD_OF[refusal.code] === field ? refusal.message : null)

  /** Send the form once the two passwords match, and open the tool on success. */
  async function submit(e: FormEvent) {
    e.preventDefault()
    setChecked(true)
    if (!passwordsMatch(form.password, form.confirm)) return
    await execute(() => firstRun({ setup_code: form.setupCode, name: form.name, email: form.email, password: form.password }), (person) => {
      setMe(person)
      navigate(homeOf(person))
    })
  }

  if (loadError) return <AuthShell><div className="error-box">{loadError}</div></AuthShell>
  if (!state || state.state === 'done') return <AuthShell><div className="loading">{t('common.loading')}</div></AuthShell>
  const complete = form.setupCode.trim() && form.name.trim() && form.email.trim() && form.password && form.confirm
  return (
    <AuthShell wide>
      <form onSubmit={submit}>
        <p className="sub tight">{t('firstRun.subCreate')}</p>
        <label className="field-label" htmlFor="first-run-code">{t('firstRun.setupCode')}</label>
        <input id="first-run-code" className={`field ${errorOf('setupCode') ? 'bad' : ''}`} dir="ltr" autoComplete="off"
          value={form.setupCode} onChange={(e) => setForm({ ...form, setupCode: e.target.value })} />
        {errorOf('setupCode') && <FieldError>{errorOf('setupCode')}</FieldError>}
        <div className="hint-line">{t('firstRun.setupCodeHint')}</div>
        <label className="field-label" htmlFor="first-run-name">{t('common.name')}</label>
        <input id="first-run-name" className="field" autoComplete="name" value={form.name}
          onChange={(e) => setForm({ ...form, name: e.target.value })} />
        {errorOf('name') && <FieldError>{errorOf('name')}</FieldError>}
        <label className="field-label" htmlFor="first-run-email">{t('person.email')}</label>
        <input id="first-run-email" className={`field ${errorOf('email') ? 'bad' : ''}`} type="email" dir="ltr"
          autoComplete="username" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
        {errorOf('email') && <FieldError>{errorOf('email')}</FieldError>}
        <NewPasswordFields label={t('password.label')} value={form.password} confirm={form.confirm} checked={checked}
          error={errorOf('password')} onChange={(password) => setForm({ ...form, password })}
          onConfirm={(confirm) => setForm({ ...form, confirm })} />
        {refusal && !FIELD_OF[refusal.code] && <Callout tone="danger">{refusal.message}</Callout>}
        <button type="submit" className="btn primary" disabled={sending || !complete}>
          {t('firstRun.create')}
        </button>
      </form>
    </AuthShell>
  )
}
