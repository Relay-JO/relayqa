/**
 * The page a reset link opens: a new password,
 * typed twice, for the account the link names.
 *
 * The link is used once and works for 24 hours; one that no longer works says so, and leads to the sign-in, and with
 * email set to the form that sends a new one. Setting the password ends every session of the account and signs
 * the person in. As the invitation page does, this page reads the token and then replaces its address, so the token
 * does not stay in the browser's history.
 */
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'

import { AuthShell, Callout } from '../../../components/AuthShell'
import { NewPasswordFields, passwordsMatch } from '../../../components/PasswordField'
import { useLanguage } from '../../../i18n/language'
import { ApiError, setPasswordFromLink } from '../../../lib/apiClient'
import { useSession } from '../../../lib/SessionContext'
import { useCommand } from '../../../lib/useCommand'
import { useLoad } from '../../../lib/useLoad'
import { homeOf } from '../../../lib/pages'
import { pathOf } from '../../../lib/pages'

/** Where the address goes once the token is read. */
const AFTER_READING = pathOf('reset')

/** The reset-password page. */
export function ResetPasswordPage() {
  const { t } = useLanguage()
  const { setMe } = useSession()
  const navigate = useNavigate()
  const { token = '' } = useParams()
  // the token lives here, and no longer in the address
  const link = useRef(token)
  const { data, error, failure } = useLoad('GET /api/reset-links/{link}', { path: { link: link.current } })
  // a link that no longer works is the server's refusal, which says whether a new link comes by email
  const dead = failure instanceof ApiError && failure.code === 'RESET_LINK_INVALID' ? failure : null
  const [form, setForm] = useState({ password: '', confirm: '' })
  const [checked, setChecked] = useState(false)
  const { execute, sending, refusal } = useCommand()

  useEffect(() => {
    window.history.replaceState(window.history.state, '', AFTER_READING)
  }, [])

  /** Set the password once the two match, and open the tool. */
  async function submit(e: FormEvent) {
    e.preventDefault()
    setChecked(true)
    if (!passwordsMatch(form.password, form.confirm)) return
    await execute(() => setPasswordFromLink(link.current, form.password), (person) => {
      setMe(person)
      navigate(homeOf(person))
    })
  }

  if (!data && !error) return <AuthShell><div className="loading">{t('common.loading')}</div></AuthShell>
  if (error || !data || refusal?.code === 'RESET_LINK_INVALID') {
    const byEmail = (dead ?? refusal)?.params.by_email === true
    return (
      <AuthShell>
        <Callout tone="danger"><b>{t('reset.deadTitle')}</b> {t(byEmail ? 'reset.deadBodyByEmail' : 'reset.deadBody')}</Callout>
        {byEmail && <Link to={pathOf('forgotPassword')} className="btn primary block">{t('reset.askAgain')}</Link>}
        <Link to={pathOf('signIn')} className="btn block">{t('join.toSignIn')}</Link>
      </AuthShell>
    )
  }
  return (
    <AuthShell>
      <form onSubmit={submit}>
        <p className="sub">{t('reset.sub')} <span className="ltr">{data.email}</span></p>
        <NewPasswordFields label={t('account.newPassword')} value={form.password} confirm={form.confirm} checked={checked}
          error={refusal?.code === 'PASSWORD_TOO_SHORT' ? refusal.message : null}
          onChange={(password) => setForm({ ...form, password })} onConfirm={(confirm) => setForm({ ...form, confirm })} />
        {refusal && refusal.code !== 'PASSWORD_TOO_SHORT' && <Callout tone="danger">{refusal.message}</Callout>}
        <button type="submit" className="btn primary" disabled={sending || !form.password || !form.confirm}>{t('reset.save')}</button>
      </form>
    </AuthShell>
  )
}
