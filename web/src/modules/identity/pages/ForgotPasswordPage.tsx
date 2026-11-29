/**
 * "Forgot password": a person asks the admin for
 * a reset link, with the email of their account.
 *
 * The page is open with no sign-in, so it gives one message for every email: it tells neither which emails have an
 * account nor whether a request already waits. With email set, the link comes to the person's address; without it, the
 * admin sends it by hand.
 */
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'

import { AuthShell, Callout } from '../../../components/AuthShell'
import { RefusalNote } from '../../../components/RefusalNote'
import { useLanguage } from '../../../i18n/language'
import { askResetLink } from '../../../lib/apiClient'
import { useCommand } from '../../../lib/useCommand'
import { useLoad } from '../../../lib/useLoad'
import { pathOf } from '../../../lib/pages'

/** The "Forgot password" page. */
export function ForgotPasswordPage() {
  const { t } = useLanguage()
  const [email, setEmail] = useState('')
  const [sent, setSent] = useState(false)
  const { execute, sending, refusal } = useCommand()
  const { data } = useLoad('GET /api/first-run', {})
  const byEmail = !!data?.email_on

  /** Send the request; whatever the email, the page then shows the one message. */
  async function submit(e: FormEvent) {
    e.preventDefault()
    await execute(() => askResetLink(email), () => setSent(true))
  }

  if (sent) {
    return (
      <AuthShell>
        <Callout tone="accent"><b>{t(byEmail ? 'forgot.sentTitleByEmail' : 'forgot.sentTitle')}</b> {t(byEmail ? 'forgot.sentBodyByEmail' : 'forgot.sentBody')}</Callout>
        <Link to={pathOf('signIn')} className="btn block">{t('join.toSignIn')}</Link>
      </AuthShell>
    )
  }
  return (
    <AuthShell>
      <form onSubmit={submit}>
        <p className="sub">{t('forgot.sub')}</p>
        <label className="field-label" htmlFor="forgot-email">{t('forgot.email')}</label>
        <input id="forgot-email" className="field" type="email" dir="ltr" autoComplete="username" value={email}
          onChange={(e) => setEmail(e.target.value)} />
        <div className="hint-line">{t(byEmail ? 'forgot.hintByEmail' : 'forgot.hint')}</div>
        <RefusalNote message={refusal?.message} />
        <button type="submit" className="btn primary" disabled={sending || !email.trim()}>{t('forgot.request')}</button>
        <p className="small mt"><Link className="lnk" to={pathOf('signIn')}>{t('forgot.back')}</Link></p>
      </form>
    </AuthShell>
  )
}
