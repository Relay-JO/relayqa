/**
 * The page a notifications message's "Turn them off" link opens: the person's notifications email
 * is off, with "Turn back on"; design-system.md § 9.5.
 *
 * The page sends one write and no read: the link only turns its account's notifications email off and on, so it needs
 * no sign-in, and a mail program that fetches the link to scan it runs no script, so it turns nothing off. As the
 * confirm-email page does, it reads the token and then replaces its address, so the token does not stay in the
 * browser's history.
 */
import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import { AuthShell, Callout } from '../../../components/AuthShell'
import { useLanguage } from '../../../i18n/language'
import { turnNotificationsEmail } from '../../../lib/apiClient'
import { pathOf } from '../../../lib/pages'
import { useCommand } from '../../../lib/useCommand'

/** Where the address goes once the token is read. */
const AFTER_READING = pathOf('emailOffRead')

/** The turn-off page. */
export function EmailOffPage() {
  const { t } = useLanguage()
  const { token = '' } = useParams()
  // the token lives here, and no longer in the address
  const link = useRef(token)
  const sent = useRef(false)
  const [state, setState] = useState<{ email: string; on: boolean } | null>(null)
  const { execute, refusal } = useCommand()

  useEffect(() => {
    window.history.replaceState(window.history.state, '', AFTER_READING)
    if (sent.current) return
    sent.current = true
    void execute(() => turnNotificationsEmail(link.current, false), setState)
  }, [execute])

  /** Turn the notifications email on or off again, from this page. */
  const turn = (on: boolean) => void execute(() => turnNotificationsEmail(link.current, on), setState)

  if (refusal) {
    return (
      <AuthShell>
        <Callout tone="danger">{refusal.message}</Callout>
        <Link to={pathOf('signIn')} className="btn block">{t('join.toSignIn')}</Link>
      </AuthShell>
    )
  }
  if (!state) return <AuthShell><div className="loading">{t('common.loading')}</div></AuthShell>
  return (
    <AuthShell>
      <Callout tone="accent">
        <b>{t(state.on ? 'emailOff.onTitle' : 'emailOff.offTitle')}</b>{' '}
        {t(state.on ? 'emailOff.onBody' : 'emailOff.offBody', { email: state.email })}
      </Callout>
      <button type="button" className={`btn block ${state.on ? '' : 'primary'}`} onClick={() => turn(!state.on)}>
        {state.on ? t('emailOff.turnOff') : t('emailOff.turnOn')}
      </button>
      <p className="small mt"><Link className="lnk" to={pathOf('signIn')}>{t('emailOff.open')}</Link></p>
    </AuthShell>
  )
}
