/**
 * Sign-up: a name, an email and a password typed
 * twice create an account with no project.
 *
 * Two sections lead here. Open sign-up (`/sign-up`) exists only while the admin keeps it open; otherwise it leads to the
 * sign-in, where a person is told to ask for a link. A sign-up link (`/sign-up/:token`) is
 * the admin's section for one person, open or not: it is used once, and one that no longer works says so. As the reset
 * page does, the link's page reads the token and then replaces its address, so the token does not stay in the
 * browser's history.
 */
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, Navigate, useNavigate, useParams } from 'react-router-dom'

import { AuthShell, Callout } from '../../../components/AuthShell'
import { FieldError, NewPasswordFields, passwordsMatch } from '../../../components/PasswordField'
import { useLanguage } from '../../../i18n/language'
import { signUp, signUpByLink, type RefusalCode } from '../../../lib/apiClient'
import { useSession } from '../../../lib/SessionContext'
import type { Me } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'
import { useLoad } from '../../../lib/useLoad'
import { pathOf } from '../../../lib/pages'

/** The field each rejection of the sign-up stands beside; any other stands above the button. */
const FIELD_OF: Partial<Record<RefusalCode, 'name' | 'email' | 'password'>> = {
  PERSON_NAME_REQUIRED: 'name', EMAIL_INVALID: 'email', EMAIL_TAKEN: 'email', PASSWORD_TOO_SHORT: 'password',
}

/** What the form sends: the person's name, email and password. */
type SignUpBody = Parameters<typeof signUp>[0]

/** The sign-up page: open sign-up, or a sign-up link when the address carries one. */
export function SignUpPage() {
  const { token } = useParams()
  return token ? <SignUpByLink token={token} /> : <OpenSignUp />
}

/** Open sign-up: the form while the admin keeps sign-up open, the sign-in otherwise. */
function OpenSignUp() {
  const { t } = useLanguage()
  const { data: state, error } = useLoad('GET /api/first-run', {})
  if (error) return <AuthShell><div className="error-box">{error}</div></AuthShell>
  if (!state) return <AuthShell><div className="loading">{t('common.loading')}</div></AuthShell>
  if (!state.open_sign_up) return <Navigate to={pathOf('signIn')} replace />
  return <SignUpForm sub={t('signUp.sub')} send={signUp} />
}

/** A sign-up link's page: who sent it, then the form; or, for a link that no longer works, why. */
function SignUpByLink({ token }: { token: string }) {
  const { t } = useLanguage()
  // the token lives here, and no longer in the address
  const link = useRef(token)
  const { data, error } = useLoad('GET /api/sign-up-links/{link}', { path: { link: link.current } })

  useEffect(() => {
    window.history.replaceState(window.history.state, '', pathOf('signUp'))
  }, [])

  if (!data && !error) return <AuthShell><div className="loading">{t('common.loading')}</div></AuthShell>
  if (error || !data) return <DeadLink />
  return (
    <SignUpForm sub={t('signUpLink.from', { name: data.created_by_name })} dead={(code) => code === 'SIGN_UP_LINK_INVALID'}
      send={(body) => signUpByLink(link.current, body)} />
  )
}

/** What a sign-up link that no longer works shows: why, and the way to the sign-in. */
function DeadLink() {
  const { t } = useLanguage()
  return (
    <AuthShell>
      <Callout tone="danger"><b>{t('reset.deadTitle')}</b> {t('signUpLink.deadBody')}</Callout>
      <Link to={pathOf('signIn')} className="btn block">{t('join.toSignIn')}</Link>
    </AuthShell>
  )
}

/**
 * The form that creates the account, and opens "My projects" once it exists.
 *
 * @param sub - the line above the fields: what this section is.
 * @param send - creates the account and answers the person signed in.
 * @param dead - whether a refusal means the section itself no longer works, so the form gives way to that.
 */
function SignUpForm({ sub, send, dead = () => false }: {
  sub: string
  send: (body: SignUpBody) => Promise<Me>
  dead?: (code: RefusalCode) => boolean
}) {
  const { t } = useLanguage()
  const { setMe } = useSession()
  const navigate = useNavigate()
  const [form, setForm] = useState({ name: '', email: '', password: '', confirm: '' })
  const [checked, setChecked] = useState(false)
  const { execute, sending, refusal } = useCommand()

  /** Return the rejection that belongs to a field, if the server sent one. */
  const errorOf = (field: string) => (refusal && FIELD_OF[refusal.code] === field ? refusal.message : null)

  /** Create the account once the two passwords match, and open "My projects". */
  async function submit(e: FormEvent) {
    e.preventDefault()
    setChecked(true)
    if (!passwordsMatch(form.password, form.confirm)) return
    await execute(() => send({ name: form.name, email: form.email, password: form.password }), (person) => {
      setMe(person)
      navigate(pathOf('projects'))
    })
  }

  if (refusal && dead(refusal.code)) return <DeadLink />
  return (
    <AuthShell>
      <form onSubmit={submit}>
        <p className="sub">{sub}</p>
        <label className="field-label" htmlFor="sign-up-name">{t('common.name')}</label>
        <input id="sign-up-name" className="field" autoComplete="name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        {errorOf('name') && <FieldError>{errorOf('name')}</FieldError>}
        <label className="field-label" htmlFor="sign-up-email">{t('person.email')}</label>
        <input id="sign-up-email" className={`field ${errorOf('email') ? 'bad' : ''}`} type="email" dir="ltr" autoComplete="username"
          value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
        {errorOf('email') && <FieldError>{errorOf('email')}</FieldError>}
        <NewPasswordFields label={t('password.label')} value={form.password} confirm={form.confirm} checked={checked}
          error={errorOf('password')} onChange={(password) => setForm({ ...form, password })}
          onConfirm={(confirm) => setForm({ ...form, confirm })} />
        {refusal && !FIELD_OF[refusal.code] && <Callout tone="danger">{refusal.message}</Callout>}
        <button type="submit" className="btn primary" disabled={sending || !form.name.trim() || !form.email.trim() || !form.password || !form.confirm}>
          {t('firstRun.create')}
        </button>
        <p className="muted small mt">{t('signUp.haveAccount')} <Link className="lnk" to={pathOf('signIn')}>{t('person.signIn')}</Link></p>
      </form>
    </AuthShell>
  )
}
