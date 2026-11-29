/**
 * The page an invitation link opens: outside the
 * tool's frame, one card in the middle.
 *
 * It shows who invites the person, to which project, with which roles. A person signed in joins with the account they
 * are in; a person who is not chooses "I have an account" and signs in, or "New account" and creates one from the link
 * (name, email, a password typed twice), even while open sign-up is off. The page reads the token and then replaces its
 * address, so the token does not stay in the browser's history: it is kept in memory for the page's own calls, and the
 * sign-in happens here, so no address carries it.
 */
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'

import { AuthShell, Callout } from '../../../components/AuthShell'
import { Icon } from '../../../components/Icon'
import { FieldError, NewPasswordFields, PasswordField, passwordsMatch } from '../../../components/PasswordField'
import { RefusalNote } from '../../../components/RefusalNote'
import { RoleBadges, ROLE_NAME } from '../../../components/Roles'
import { Tabs } from '../../../components/Tabs'
import { Who } from '../../../components/Who'
import { useLanguage } from '../../../i18n/language'
import { joinWithAccount, joinWithLink, signIn, type RefusalCode } from '../../../lib/apiClient'
import { daysLeft } from '../../../lib/format'
import { notify } from '../../../lib/notify'
import { useSession } from '../../../lib/SessionContext'
import type { InvitationPage } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'
import { useLoad } from '../../../lib/useLoad'
import { pathOf } from '../../../lib/pages'

/** Where the address goes once the token is read: a page that sends the person to their own invitations. */
const AFTER_READING = pathOf('invite')

/** The two ways a person who is not signed in joins. */
type Way = 'sign-in' | 'new'

/** The invitation page. */
export function AcceptInvitationPage() {
  const { t, tn } = useLanguage()
  const { me, ready, setMe, signOut } = useSession()
  const navigate = useNavigate()
  const { token = '' } = useParams()
  // the token lives here, and no longer in the address
  const link = useRef(token)
  const { data, error } = useLoad('GET /api/invitations/{link}', { path: { link: link.current } })
  const [way, setWay] = useState<Way>('sign-in')
  const [form, setForm] = useState({ name: '', email: '', password: '', confirm: '' })
  const [checked, setChecked] = useState(false)
  const { execute, sending, refusal, setRefusal } = useCommand()

  useEffect(() => {
    window.history.replaceState(window.history.state, '', AFTER_READING)
  }, [])

  /** Return the rejection that belongs to a field, if the server sent one. */
  const errorOf = (...codes: RefusalCode[]) => (refusal && codes.includes(refusal.code) ? refusal.message : null)
  const ownField: RefusalCode[] = ['PERSON_NAME_REQUIRED', 'EMAIL_INVALID', 'EMAIL_TAKEN', 'PASSWORD_TOO_SHORT']

  /** Open the project that was joined, and say with which roles. */
  function joined(project: InvitationPage) {
    const roles = project.roles.map((r) => t(ROLE_NAME[r])).join(t('common.listSep'))
    notify.success(t('join.joined', { project: project.project_name }), t('join.joinedSub', { roles }))
    navigate(pathOf('round', { slug: project.project_slug }))
  }

  /** Create the account from the link once the two passwords match. */
  function create(e: FormEvent) {
    e.preventDefault()
    setChecked(true)
    if (!passwordsMatch(form.password, form.confirm)) return
    void execute(async () => setMe(await joinWithAccount(link.current, { name: form.name, email: form.email, password: form.password })), () => joined(data!))
  }

  /** Sign in with the account the person has, and join with it. */
  function signInAndJoin(e: FormEvent) {
    e.preventDefault()
    void execute(async () => {
      setMe(await signIn({ email: form.email, password: form.password }))
      await joinWithLink(link.current)
    }, () => joined(data!))
  }

  if (!ready || (!data && !error)) return <AuthShell><div className="loading">{t('common.loading')}</div></AuthShell>
  if (error || !data) {
    return (
      <AuthShell wide>
        <Callout tone="danger"><b>{t('join.deadTitle')}</b> {t('join.deadBody')}</Callout>
        <Link to={pathOf('signIn')} className="btn block">{t('join.toSignIn')}</Link>
      </AuthShell>
    )
  }
  return (
    <AuthShell wide>
      <p className="sub tight">{t('join.subtitle')}</p>
      <div className="note-box mt">
        <div className="row wrap">
          <Who avatar name={data.invited_by_name} kind="human" /><span className="sec">{t('join.invites')}</span><b>{data.project_name}</b>
        </div>
        <div className="row wrap mt"><span className="muted small">{t('join.yourRoles')}</span><RoleBadges roles={data.roles} /></div>
        <div className="hint-line">{tn('join.once', daysLeft(data.expires_at))}</div>
      </div>
      {me ? (
        <div className="mt">
          <div className="field-label">{t('join.withAccount')}</div>
          <div className="note-box"><Who avatar name={me.name} kind="human" email={me.email} /></div>
          <RefusalNote message={refusal?.message} />
          <button type="button" className="btn primary" disabled={sending} onClick={() => void execute(() => joinWithLink(link.current), () => joined(data!))}>{t('join.button')}</button>
          <p className="muted small mt">
            {t('join.notYou', { name: me.name })}{' '}
            <a className="lnk" href="#another" onClick={(e) => { e.preventDefault(); void signOut() }}>{t('join.useAnother')}</a>
          </p>
        </div>
      ) : (
        <div className="mt">
          <Tabs label={t('join.subtitle')} className="kind-tabs" tabClassName="kind-tab" chosen={way}
            onPick={(next) => { setWay(next); setRefusal(null) }}
            items={[
              { id: 'sign-in', href: '#sign-in', content: <><Icon name="ti-login" />{t('join.tabSignIn')}</> },
              { id: 'new', href: '#new', content: <><Icon name="ti-user-plus" />{t('join.tabNew')}</> },
            ]}>
            {way === 'sign-in' ? (
              <form onSubmit={signInAndJoin}>
                <label className="field-label" htmlFor="join-email">{t('person.email')}</label>
                <input id="join-email" className="field" type="email" dir="ltr" autoComplete="username" value={form.email}
                  onChange={(e) => setForm({ ...form, email: e.target.value })} />
                <PasswordField label={t('password.label')} value={form.password} onChange={(password) => setForm({ ...form, password })} />
                <RefusalNote message={refusal?.message} />
                <button type="submit" className="btn primary" disabled={sending || !form.email.trim() || !form.password}>{t('join.signIn')}</button>
              </form>
            ) : (
              <form onSubmit={create}>
                <label className="field-label" htmlFor="join-name">{t('common.name')}</label>
                <input id="join-name" className="field" autoComplete="name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
                {errorOf('PERSON_NAME_REQUIRED') && <FieldError>{errorOf('PERSON_NAME_REQUIRED')}</FieldError>}
                <label className="field-label" htmlFor="join-new-email">{t('person.email')}</label>
                <input id="join-new-email" className="field" type="email" dir="ltr" autoComplete="username" value={form.email}
                  onChange={(e) => setForm({ ...form, email: e.target.value })} />
                {errorOf('EMAIL_INVALID', 'EMAIL_TAKEN') && <FieldError>{errorOf('EMAIL_INVALID', 'EMAIL_TAKEN')}</FieldError>}
                <NewPasswordFields label={t('password.label')} value={form.password} confirm={form.confirm} checked={checked}
                  error={errorOf('PASSWORD_TOO_SHORT')} onChange={(password) => setForm({ ...form, password })}
                  onConfirm={(confirm) => setForm({ ...form, confirm })} />
                {refusal && !ownField.includes(refusal.code) && <Callout tone="danger">{refusal.message}</Callout>}
                <button type="submit" className="btn primary" disabled={sending || !form.name.trim() || !form.email.trim() || !form.password || !form.confirm}>
                  {t('join.button')}
                </button>
              </form>
            )}
          </Tabs>
        </div>
      )}
    </AuthShell>
  )
}
