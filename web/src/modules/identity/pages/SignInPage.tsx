/**
 * The sign-in page: an email and a password open a session.
 *
 * A tool whose first run is not done has no account to sign in to, so the page sends the visitor to the first run. The
 * server answers a wrong email and a wrong password with one message, and tells when the admin's account is locked, the
 * address has failed too often, the address sent too many requests (the request limit), or the account is suspended;
 * all but the last show as a warning, as they say to wait. A
 * person the tool sent here from a page (`?next=`) goes back to that page once signed in.
 * Under the form: the way to ask for a reset link, and, while the admin keeps sign-up open, the way to create an account.
 */
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom'

import { AuthShell, Callout } from '../../../components/AuthShell'
import { PasswordField } from '../../../components/PasswordField'
import { useLanguage } from '../../../i18n/language'
import { myProjects, signIn, type RefusalCode } from '../../../lib/apiClient'
import { notify } from '../../../lib/notify'
import { useSession } from '../../../lib/SessionContext'
import type { Me } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'
import { useLoad } from '../../../lib/useLoad'
import { homeOf, pathOf } from '../../../lib/pages'

/** Return the tool's own page to go back to after the sign-in, or null for none: a link to another site is not one. */
export function backTo(next: string | null): string | null {
  return next && next.startsWith('/') && !next.startsWith('//') && !next.startsWith('/\\') ? next : null
}

/**
 * The refusals that say "wait", not "wrong": the admin's lock, the pause of an address with too many failures, and
 * the request limit.
 */
const WAIT_REFUSALS: readonly RefusalCode[] =['SIGN_IN_LOCKED', 'SIGN_IN_ADDRESS_PAUSED', 'REQUEST_LIMIT_REACHED']

/** The sign-in page. */
export function SignInPage() {
  const { t, tn } = useLanguage()
  const { me, setMe } = useSession()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const next = backTo(params.get('next'))
  const { data: firstRun } = useLoad('GET /api/first-run', {})
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const { execute, sending, refusal } = useCommand()
  // true from a sign-in until its landing: the page must not send the person to "/" before their last project is known
  const landing = useRef(false)

  useEffect(() => {
    if (firstRun && firstRun.state !== 'done') navigate(pathOf('firstRun'), { replace: true })
  }, [firstRun, navigate])

  /**
   * Open Home inside the project the person last worked on, or outside every project when they have none, and
   * sum up in one toast what waits for them in their other projects. The admin lands on the projects overview, their
   * home. A person the tool sent here goes back to their page.
   */
  async function land(person: Me) {
    const mine = await myProjects().catch(() => ({ projects: [], last_project: null }))
    const { projects } = mine
    const last = person.is_admin ? null : person.last_project
    const elsewhere = projects.filter((p) => p.slug !== last && p.waiting > 0)
    if (last && elsewhere.length > 0) {
      const total = elsewhere.reduce((sum, p) => sum + p.waiting, 0)
      notify.success(tn('signIn.waitingElsewhere', total), elsewhere.map((p) => `${p.name}: ${p.waiting}`).join(' · '))
    }
    navigate(next ?? (last ? pathOf('home', { slug: last }) : homeOf(person)))
  }

  /** Send the email and the password, and open the tool on success. */
  async function submit(e: FormEvent) {
    e.preventDefault()
    landing.current = true
    const refused = await execute(() => signIn({ email, password }), async (person) => {
      setMe(person)
      await land(person)
    })
    if (refused) landing.current = false
  }

  if (me && !landing.current) return <Navigate to={next ?? homeOf(me)} replace />
  return (
    <AuthShell>
      <form onSubmit={submit}>
        <p className="sub">{t('signIn.sub')}</p>
        <label className="field-label" htmlFor="sign-in-email">{t('person.email')}</label>
        <input id="sign-in-email" className="field" type="email" dir="ltr" autoComplete="username" value={email}
          onChange={(e) => setEmail(e.target.value)} />
        <PasswordField label={t('password.label')} value={password} onChange={setPassword} />
        {refusal && <Callout tone={WAIT_REFUSALS.includes(refusal.code) ? 'warning' : 'danger'}>{refusal.message}</Callout>}
        <button type="submit" className="btn primary" disabled={sending || !email.trim() || !password}>{t('person.signIn')}</button>
        <p className="small mt"><Link className="lnk" to={pathOf('forgotPassword')}>{t('signIn.forgot')}</Link></p>
        <p className="muted small">
          {firstRun?.open_sign_up
            ? <>{t('signIn.noAccount')} <Link className="lnk" to={pathOf('signUp')}>{t('signIn.createOne')}</Link></>
            : t('signIn.noAccountClosed')}
        </p>
      </form>
    </AuthShell>
  )
}
