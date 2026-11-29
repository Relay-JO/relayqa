/**
 * The admin's accounts page: every
 * account with its status, its agents and its last sign-in, and what the admin may do about it.
 *
 * The admin suspends an account and reactivates it, gives a one-time reset link, and removes a suspended account from
 * all projects. The suspend dialog names two actions and asks no question about the person: suspend only, or suspend
 * and remove from all projects. For these dialogs the admin reads the account's projects and its roles in each, never
 * a project's content. An account is never deleted. The admin's own row offers nothing: they cannot suspend themself.
 *
 * The admin also brings one person into the tool with no project: "Sign-up link" makes a
 * one-time link shown once, and the links that wait are listed under the accounts, with "Cancel" on each.
 */
import { useState, type FormEvent } from 'react'

import { AdminFrame } from '../../../components/AdminFrame'
import { Callout } from '../../../components/AuthShell'
import { DataTable, type Column } from '../../../components/DataTable'
import { Dialog } from '../../../components/Dialog'
import { Icon } from '../../../components/Icon'
import { Foot } from '../../../components/MembersHead'
import { RefusalNote } from '../../../components/RefusalNote'
import { RoleBadges } from '../../../components/Roles'
import { Who } from '../../../components/Who'
import { useLanguage } from '../../../i18n/language'
import {
  cancelSignUpLink, giveResetLink, makeSignUpLink, reactivateAccount,
  removeFromAllProjects, suspendAccount,
} from '../../../lib/apiClient'
import { age, daysLeft, fmtDate, fmtShort } from '../../../lib/format'
import { notify } from '../../../lib/notify'
import { useSession } from '../../../lib/SessionContext'
import type { AccountMembership, AdminAccount, SignUpLink } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'
import { useLoad } from '../../../lib/useLoad'
import { pathOf } from '../../../lib/pages'

/**
 * The dialog open over the page: a suspension to choose, a removal to confirm, a reset link just given, or a sign-up
 * link just made.
 */
type AccountDialog =
  | { kind: 'suspend'; account: AdminAccount }
  | { kind: 'remove'; account: AdminAccount }
  | { kind: 'link'; account: AdminAccount; token: string }
  | { kind: 'signUpLink'; token: string }

/** The admin's accounts page, in the admin's frame. */
export function AdminAccountsPage() {
  return <AdminFrame page="adminAccounts"><Accounts /></AdminFrame>
}

/** The accounts, their table and its dialogs. */
function Accounts() {
  const { t, lang } = useLanguage()
  const { me } = useSession()
  // one read: the accounts and the sign-up links that wait (.claude/rules/architecture.md § Performance)
  const { data, error } = useLoad('GET /api/admin/accounts', {})
  const links = data?.sign_up_links
  const [dialog, setDialog] = useState<AccountDialog | null>(null)
  const { execute, refusal } = useCommand()
  const rows = data?.accounts ?? []
  const suspended = rows.filter((a) => a.suspended_at).length
  const asked = rows.filter((a) => a.reset_asked_at).length

  /** Close the dialog. */
  const done = () => setDialog(null)
  /** Make the reset link, then show it once. */
  const give = (account: AdminAccount) => execute(() => giveResetLink(account.person_id), ({ token }) => setDialog({ kind: 'link', account, token }))
  /** Make a sign-up link, then show it once. */
  const makeLink = () => execute(() => makeSignUpLink(), ({ token }) => setDialog({ kind: 'signUpLink', token }))
  /** Cancel a sign-up link, and say that it no longer works. */
  const cancelLink = (link: SignUpLink) => execute(() => cancelSignUpLink(link.id), () => notify.success(t('signUpLink.cancelled')))

  /** Lift an account's suspension, and say that its agents work again when it has any. */
  const reactivate = (a: AdminAccount) => execute(() => reactivateAccount(a.person_id), () => notify.success(
    t('adminAccounts.reactivated', { name: a.name }), a.agent_count ? t('adminAccounts.reactivatedSub') : undefined))

  /** What may be pressed on a row. */
  const actions = (a: AdminAccount) => {
    if (a.person_id === me?.id) return <span className="muted small">{t('adminAccounts.yours')}</span>
    return (
      <div className="row">
        <button type="button" className={`btn sm ${a.reset_asked_at ? 'primary' : ''}`} onClick={() => void give(a)}>
          {t(a.reset_asked_at ? 'adminAccounts.giveLink' : 'adminAccounts.resetLink')}
        </button>
        {a.suspended_at ? (
          <>
            <button type="button" className="btn sm" onClick={() => void reactivate(a)}>{t('adminAccounts.reactivate')}</button>
            {a.membership_count > 0 && (
              <button type="button" className="btn sm danger" aria-label={t('removeAll.title', { name: a.name })}
                onClick={() => setDialog({ kind: 'remove', account: a })}>{t('members.remove')}</button>
            )}
          </>
        ) : (
          <button type="button" className="btn sm danger" onClick={() => setDialog({ kind: 'suspend', account: a })}>{t('adminAccounts.suspend')}</button>
        )}
      </div>
    )
  }
  const columns: Column<AdminAccount>[] = [
    {
      key: 'person', header: t('members.person'), kind: 'auto', hover: (a) => a.name, cell: (a) => (
        <div className="row wrap">
          <Who avatar name={a.name} kind="human" email={a.email} />
          {a.is_admin && <span className="badge plain t-warning"><Icon name="ti-shield-check" />{t('person.admin')}</span>}
          {a.reset_asked_at && <span className="badge t-warning">{t('adminAccounts.asked', { age: age(a.reset_asked_at, lang) })}</span>}
        </div>
      ),
    },
    {
      key: 'status', header: t('adminAccounts.status'), kind: 'auto', cell: (a) => (a.suspended_at
        ? <span className="row"><span className="badge t-danger">{t('adminAccounts.suspended')}</span><span className="muted small"><bdi>{fmtDate(a.suspended_at, lang)}</bdi></span></span>
        : <span className="badge t-success">{t('adminAccounts.active')}</span>),
    },
    {
      key: 'agents', header: t('adminAccounts.agents'), kind: 'auto', cell: (a) => (
        <span>{a.agent_count}{a.suspended_at && a.agent_count > 0 && <span className="muted small"> {t('adminAccounts.stopped')}</span>}</span>
      ),
    },
    {
      key: 'last', header: t('adminAccounts.lastSignIn'), kind: 'auto',
      cell: (a) => <span className="muted">{a.last_sign_in_at ? <bdi>{fmtShort(a.last_sign_in_at, lang)}</bdi> : t('agents.never')}</span>,
    },
    { key: 'actions', header: '', kind: 'auto', cell: actions },
  ]

  return (
    <section className="members">
      <div className="page-head">
        <div className="grow">
          <h1>{t('adminAccounts.title')}</h1>
          <p className="sub">
            {t('adminAccounts.sub', { n: rows.length, suspended })}
            {' · '}{asked > 0 ? t('adminAccounts.subAsked', { n: asked }) : t('adminAccounts.subNeverDeleted')}
          </p>
        </div>
        <button type="button" className="btn primary" onClick={() => void makeLink()}><Icon name="ti-link" />{t('signUpLink.make')}</button>
      </div>
      <RefusalNote box message={error ?? refusal?.message} />
      <div className="card flush"><DataTable rows={rows} columns={columns} rowKey={(a) => a.person_id} /></div>
      {links && links.length > 0 && <SignUpLinks links={links} onCancel={(link) => void cancelLink(link)} />}
      {dialog?.kind === 'suspend' && <SuspendDialog account={dialog.account} onClose={() => setDialog(null)} onDone={done} />}
      {dialog?.kind === 'remove' && <RemoveAllDialog account={dialog.account} onClose={() => setDialog(null)} onDone={done} />}
      {dialog?.kind === 'link' && <ResetLinkDialog account={dialog.account} token={dialog.token} onClose={() => void done()} />}
      {dialog?.kind === 'signUpLink' && <SignUpLinkDialog token={dialog.token} onClose={() => void done()} />}
    </section>
  )
}

/** The projects an account belongs to, one line each: the project, the roles, and who else owns it. */
function MembershipLines({ memberships }: { memberships: AccountMembership[] }) {
  const { t } = useLanguage()
  return (
    <div className="note-box">
      {memberships.map((m) => (
        <div key={m.project_slug} className="row wrap membership-line">
          <b>{m.project_name}</b>
          <RoleBadges roles={m.roles} />
          {m.roles.includes('owner') && (
            <span className="muted small">
              {m.other_owners.length ? t('suspend.otherOwners', { names: m.other_owners.join(t('common.listSep')) }) : t('suspend.noOtherOwner')}
            </span>
          )}
        </div>
      ))}
    </div>
  )
}

/** Return whether a removal would leave one of these projects with no owner: the person is its only active owner. */
const leavesNoOwner = (memberships: AccountMembership[]) => memberships.some((m) => m.roles.includes('owner') && m.other_owners.length === 0)

/**
 * The dialog that suspends an account. It names two actions, and the admin picks one: suspend the account only, and its
 * memberships stay; or suspend it and remove the person from all projects.
 */
function SuspendDialog({ account, onClose, onDone }: { account: AdminAccount; onClose: () => void; onDone: () => void }) {
  const { t } = useLanguage()
  const { data } = useLoad('GET /api/admin/accounts/{person_id}/memberships', { path: { person_id: account.person_id } })
  const [remove, setRemove] = useState(false)
  const { refusal, sending, execute } = useCommand()
  const memberships = data?.memberships ?? []

  /** Suspend, with or without the removal, and say what followed. */
  const submit = (e: FormEvent) => {
    e.preventDefault()
    void execute(() => suspendAccount(account.person_id, remove), async () => {
      const told = memberships.length === 0 ? undefined : t(remove ? 'suspend.doneRemoved' : 'suspend.doneKept')
      notify.success(t('suspend.done', { name: account.name }), told)
      await onDone()
    })
  }

  return (
    <Dialog heading={t('suspend.title', { name: account.name })} onClose={onClose} onSubmit={submit}>
      <p className="lead">
        {t('suspend.lead')}{' '}
        {data && data.agents.length > 0 && <>{t('suspend.agents', { agents: data.agents.join(t('common.listSep')) })}{' '}</>}
        {t('suspend.nothingDeleted')}
      </p>
      {memberships.length > 0 && (
        <>
          <div className="field-label">{t('suspend.memberOf', { n: memberships.length })}</div>
          <MembershipLines memberships={memberships} />
          <div className="field-label">{t('suspend.choice')}</div>
          <div className="opts" role="radiogroup" aria-label={t('suspend.choice')}>
            <label className="opt">
              <input type="radio" name="suspend-how" checked={!remove} onChange={() => setRemove(false)} />
              <span><b>{t('suspend.only')}</b><span className="d">{t('suspend.onlyNote')}</span></span>
            </label>
            <label className="opt">
              <input type="radio" name="suspend-how" checked={remove} onChange={() => setRemove(true)} />
              <span><b>{t('suspend.andRemove')}</b><span className="d">{t('suspend.andRemoveNote')}</span></span>
            </label>
          </div>
          {remove && leavesNoOwner(memberships) && <Callout tone="warning">{t('suspend.noOwnerWarning')}</Callout>}
        </>
      )}
      <RefusalNote message={refusal?.message} />
      <Foot onClose={onClose}>
        <button type="submit" className="btn danger" disabled={sending || !data}>{t(remove ? 'suspend.confirmRemove' : 'suspend.confirm')}</button>
      </Foot>
    </Dialog>
  )
}

/** The dialog that removes an account already suspended from all projects, later and on its own. */
function RemoveAllDialog({ account, onClose, onDone }: { account: AdminAccount; onClose: () => void; onDone: () => void }) {
  const { t, lang } = useLanguage()
  const { data } = useLoad('GET /api/admin/accounts/{person_id}/memberships', { path: { person_id: account.person_id } })
  const { refusal, sending, execute } = useCommand()
  const memberships = data?.memberships ?? []

  /** Remove the person from every project. */
  const submit = (e: FormEvent) => {
    e.preventDefault()
    void execute(() => removeFromAllProjects(account.person_id), async () => {
      notify.success(t('removeAll.done', { name: account.name }), leavesNoOwner(memberships) ? t('removeAll.doneNoOwner') : undefined)
      await onDone()
    })
  }

  return (
    <Dialog heading={t('removeAll.title', { name: account.name })} onClose={onClose} onSubmit={submit}>
      <p className="lead">{t('removeAll.lead', { date: fmtDate(account.suspended_at!, lang), n: memberships.length })}</p>
      <MembershipLines memberships={memberships} />
      <Callout tone="warning">
        {t('removeAll.warning')}{leavesNoOwner(memberships) && <> {t('suspend.noOwnerWarning')}</>}
      </Callout>
      <RefusalNote message={refusal?.message} />
      <Foot onClose={onClose}><button type="submit" className="btn danger" disabled={sending || !data}>{t('members.remove')}</button></Foot>
    </Dialog>
  )
}

/** The dialog that shows a reset link once: who it is for, the warning, and the link with "Copy". */
function ResetLinkDialog({ account, token, onClose }: { account: AdminAccount; token: string; onClose: () => void }) {
  const { t, lang } = useLanguage()
  const link = `${window.location.origin}${pathOf('resetByLink', { token })}`

  /** Copy the link, and say so; a browser that refuses leaves it to be copied by hand. */
  async function copy() {
    try {
      await navigator.clipboard.writeText(link)
      notify.success(t('resetLink.copied'))
    } catch {
      notify.error(t('invite.copyFailed'))
    }
  }

  return (
    <Dialog heading={t('resetLink.title', { name: account.name })} onClose={onClose}>
      <p className="lead">
        {account.reset_asked_at && <>{t('resetLink.asked', { name: account.name, age: age(account.reset_asked_at, lang) })}{' '}</>}
        <b>{t('resetLink.makeSure')}</b> {t('resetLink.anyone')}
      </p>
      <Callout tone="warning"><b>{t('invite.warnTitle')}</b> {t('resetLink.warnBody')}</Callout>
      <div className="secret">
        <span className="code" dir="ltr">{link}</span>
        <button type="button" className="btn sm" onClick={() => void copy()}><Icon name="ti-copy" />{t('invite.copy')}</button>
      </div>
      <div className="foot"><button type="button" className="btn primary" onClick={onClose}>{t('invite.done')}</button></div>
    </Dialog>
  )
}

/**
 * The sign-up links that wait: who made each and when it ends, with "Cancel" on each. A link is not shown again here:
 * it was shown once, when it was made.
 */
function SignUpLinks({ links, onCancel }: { links: SignUpLink[]; onCancel: (link: SignUpLink) => void }) {
  const { t, tn, lang } = useLanguage()
  const columns: Column<SignUpLink>[] = [
    {
      key: 'link', header: t('signUpLink.link'), kind: 'auto', cell: () => (
        <span className="who"><Icon name="ti-link" className="link-mark" /><span>{t('signUpLink.notUsed')}</span></span>
      ),
    },
    { key: 'by', header: t('signUpLink.by'), kind: 'auto', cell: (l) => l.created_by_name },
    {
      key: 'expires', header: t('signUpLink.expires'), kind: 'auto', cell: (l) => {
        const days = daysLeft(l.expires_at)
        return l.state === 'expired'
          ? <span className="badge plain t-warning">{t('signUpLink.expired')}</span>
          : <><span className={days <= 1 ? 'tone-text t-warning' : ''}>{tn('invitations.inDays', days)}</span> <span className="muted small ltr">{fmtDate(l.expires_at, lang)}</span></>
      },
    },
    { key: 'cancel', header: '', kind: 'auto', cell: (l) => <button type="button" className="btn sm danger" onClick={() => onCancel(l)}>{t('invitations.cancel')}</button> },
  ]
  return (
    <section className="sign-ins">
      <div className="sec-head">
        <h2><Icon name="ti-link" />{t('signUpLink.waiting')}</h2>
        <span className="muted small">{t('signUpLink.waitingSub')}</span>
      </div>
      <div className="card flush"><DataTable rows={links} columns={columns} rowKey={(l) => l.id} /></div>
    </section>
  )
}

/** The dialog that shows a sign-up link once: what it does, the warning, and the link with "Copy". */
function SignUpLinkDialog({ token, onClose }: { token: string; onClose: () => void }) {
  const { t } = useLanguage()
  const link = `${window.location.origin}${pathOf('signUpByLink', { token })}`

  /** Copy the link, and say so; a browser that refuses leaves it to be copied by hand. */
  async function copy() {
    try {
      await navigator.clipboard.writeText(link)
      notify.success(t('signUpLink.copied'))
    } catch {
      notify.error(t('invite.copyFailed'))
    }
  }

  return (
    <Dialog heading={t('signUpLink.title')} onClose={onClose}>
      <p className="lead">{t('signUpLink.lead')}</p>
      <Callout tone="warning"><b>{t('invite.warnTitle')}</b> {t('signUpLink.warnBody')}</Callout>
      <div className="secret">
        <span className="code" dir="ltr">{link}</span>
        <button type="button" className="btn sm" onClick={() => void copy()}><Icon name="ti-copy" />{t('invite.copy')}</button>
      </div>
      <div className="foot"><button type="button" className="btn primary" onClick={onClose}>{t('invite.done')}</button></div>
    </Dialog>
  )
}
