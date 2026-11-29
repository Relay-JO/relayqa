/**
 * The page a new email's confirmation link opens: it says the email changed, or that the link no
 * longer works.
 *
 * The page sends one write and no read: the link proves the mailbox, so it needs no sign-in, and a mail program that
 * fetches the link to scan it runs no script, so it confirms nothing. As the reset page does, it reads the token and
 * then replaces its address, so the token does not stay in the browser's history. It is drawn on the reset page's
 * dead-link structure (decision 7).
 */
import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import { AuthShell, Callout } from '../../../components/AuthShell'
import { useLanguage } from '../../../i18n/language'
import { confirmEmail } from '../../../lib/apiClient'
import { homeOf, pathOf } from '../../../lib/pages'
import { useSession } from '../../../lib/SessionContext'
import { useCommand } from '../../../lib/useCommand'

/** Where the address goes once the token is read. */
const AFTER_READING = pathOf('confirmEmailRead')

/** The confirm-email page. */
export function ConfirmEmailPage() {
  const { t } = useLanguage()
  const { me, setMe } = useSession()
  const { token = '' } = useParams()
  // the token lives here, and no longer in the address
  const link = useRef(token)
  const sent = useRef(false)
  const [email, setEmail] = useState<string | null>(null)
  const { execute, refusal } = useCommand()

  useEffect(() => {
    window.history.replaceState(window.history.state, '', AFTER_READING)
    if (sent.current) return
    sent.current = true
    void execute(() => confirmEmail(link.current), (answer) => setEmail(answer.email))
  }, [execute])

  useEffect(() => {
    // the person signed in here puts the new email in place, with no read
    if (email && me && me.email_waiting?.email === email) setMe({ ...me, email, email_waiting: null })
  }, [email, me, setMe])

  const onward = me
    ? <Link to={homeOf(me)} className="btn primary block">{t('confirm.open')}</Link>
    : <Link to={pathOf('signIn')} className="btn primary block">{t('join.toSignIn')}</Link>
  if (refusal) {
    return (
      <AuthShell>
        <Callout tone="danger"><b>{t('confirm.deadTitle')}</b> {refusal.message}</Callout>
        <Link to={pathOf('signIn')} className="btn block">{t('join.toSignIn')}</Link>
      </AuthShell>
    )
  }
  if (!email) return <AuthShell><div className="loading">{t('common.loading')}</div></AuthShell>
  return (
    <AuthShell>
      <Callout tone="accent"><b>{t('confirm.doneTitle')}</b> {t('confirm.doneBody', { email })}</Callout>
      {onward}
    </AuthShell>
  )
}
