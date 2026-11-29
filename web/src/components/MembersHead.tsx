/**
 * The head the members' pages share: "Members and agents" with the project
 * beside it, the two buttons that add a person or an agent, and the tabs Members, Invitations and Security log.
 *
 * The invitation dialog holds two ways in one place: into the account of a person who has one, or a link for a person
 * who has none, shown once. Adding one's own agent is a dialog too.
 */
import { useState, type FormEvent, type ReactNode } from 'react'
import { Link } from 'react-router-dom'

import { useLanguage } from '../i18n/language'
import { fmtDate } from '../lib/format'
import { notify } from '../lib/notify'
import { useAllowed, useProject } from '../lib/ProjectContext'
import { useSession } from '../lib/SessionContext'
import type { Agent, Role } from '../lib/types'
import { useCommand } from '../lib/useCommand'
import { useLoad } from '../lib/useLoad'
import { Callout } from './AuthShell'
import { Dialog } from './Dialog'
import { Icon } from './Icon'
import { RefusalNote } from './RefusalNote'
import { RoleOptions } from './RolePicker'
import { GIVEN_ROLES, RoleBadges } from './Roles'
import { Select } from './Select'
import { Tabs } from './Tabs'
import { pathOf } from '../lib/pages'

/** The tab of the members' pages the open page is. */
export type MembersTab = 'members' | 'invitations' | 'log'

/** The dialog open over the head: an invitation being made, the link just made, or an agent being added. */
type HeadDialog = { kind: 'invite' } | { kind: 'link'; token: string; roles: Role[]; expiresAt: string } | { kind: 'agent' }

/**
 * The head of a members' page.
 *
 * @param on - the tab this page is.
 * @param counts - what each tab counts, where the page knows it.
 */
export function MembersHead({ on, counts = {} }: {
  on: MembersTab
  counts?: { members?: number; invitations?: number }
}) {
  const { t } = useLanguage()
  const { boot } = useProject()
  const allowed = useAllowed()
  const [dialog, setDialog] = useState<HeadDialog | null>(null)
  const slug = boot.project.slug
  /** One tab: a link with its icon, and its count when the page has it. */
  const tab = (key: MembersTab, to: string, icon: string, label: string, count?: number) => (
    <Link key={key} to={to} className={`kind-tab ${on === key ? 'on' : ''}`} aria-current={on === key ? 'page' : undefined}>
      <Icon name={icon} />{label}{count != null && <b>{count}</b>}
    </Link>
  )
  return (
    <>
      <div className="page-head">
        <div className="grow">
          <h1>{t('members.title')}</h1>
          <p className="sub">{boot.project.name} · {t('members.sub')}</p>
        </div>
        <button type="button" className="btn" onClick={() => setDialog({ kind: 'agent' })}><Icon name="ti-robot" />{t('members.addAgent')}</button>
        {allowed('invite') && <button type="button" className="btn primary" onClick={() => setDialog({ kind: 'invite' })}><Icon name="ti-user-plus" />{t('members.invite')}</button>}
      </div>
      <nav className="kind-tabs" aria-label={t('members.title')}>
        {tab('members', pathOf('members', { slug }), 'ti-users', t('members.tabMembers'), counts.members)}
        {allowed('pending_invitations') && tab('invitations', pathOf('invitations', { slug }), 'ti-mail-forward', t('members.tabInvitations'), counts.invitations)}
        {allowed('project_security_log') && tab('log', pathOf('projectSecurityLog', { slug }), 'ti-shield-lock', t('nav.securityLog'))}
      </nav>
      {dialog?.kind === 'invite' && (
        <InviteDialog onClose={() => setDialog(null)}
          onSent={() => setDialog(null)}
          onLink={(token, roles, expiresAt) => setDialog({ kind: 'link', token, roles, expiresAt })} />
      )}
      {dialog?.kind === 'link' && (
        <LinkDialog token={dialog.token} roles={dialog.roles} expiresAt={dialog.expiresAt}
          onClose={() => setDialog(null)} />
      )}
      {dialog?.kind === 'agent' && (
        <AgentDialog onClose={() => setDialog(null)} onAdded={() => setDialog(null)} />
      )}
    </>
  )
}

/** The dialog's actions: the one that does it, then "Cancel" as a ghost button. */
export function Foot({ children, onClose }: { children: ReactNode; onClose: () => void }) {
  const { t } = useLanguage()
  return (
    <div className="foot">
      {children}
      <button type="button" className="btn ghost" onClick={onClose}>{t('common.cancel')}</button>
    </div>
  )
}

/**
 * The invitation dialog: two ways, each with the roles the person is to hold. With email on, any address by its own
 * message, or a link to copy; with it off, into an account or by a link.
 */
function InviteDialog({ onClose, onSent, onLink }: {
  onClose: () => void
  onSent: () => void
  onLink: (token: string, roles: Role[], expiresAt: string) => void
}) {
  const { t } = useLanguage()
  const { api } = useProject()
  const { me } = useSession()
  const byEmail = !!me?.email_on
  const [way, setWay] = useState<'account' | 'link'>('account')
  const [email, setEmail] = useState('')
  const [roles, setRoles] = useState<Role[]>(['tester'])
  // the email field takes the focus as the dialog opens and on a pick by the pointer; a pick by a key leaves the focus
  // on its tab, so the arrows go on along the row
  const [byKey, setByKey] = useState(false)
  const { refusal, sending, execute } = useCommand()
  const noAccount = !byEmail && refusal?.code === 'NO_SUCH_ACCOUNT'

  /** Send the invitation into the account, or make the link. */
  function submit(e: FormEvent) {
    e.preventDefault()
    if (way === 'link') {
      void execute(() => api.inviteByLink(roles), (made) => onLink(made.token, made.invitation.roles, made.invitation.expires_at))
    } else {
      void execute(() => api.invite(email, roles), async (sent) => {
        notify.success(byEmail ? t('invite.sentTo', { email: sent.invited_email ?? email }) : t('invite.sent', { name: sent.invited_name ?? email }),
          t('invite.sentSub'))
        await onSent()
      })
    }
  }

  return (
    <Dialog heading={t('invite.title')} onClose={onClose} onSubmit={submit}>
      <div className="contents" onKeyDownCapture={() => setByKey(true)} onPointerDownCapture={() => setByKey(false)}>
        <Tabs label={t('invite.title')} className="kind-tabs in-dialog" tabClassName="kind-tab" chosen={way}
          onPick={setWay}
          items={[
            { id: 'account', href: '#account', content: <><Icon name={byEmail ? 'ti-mail' : 'ti-user-check'} />{t(byEmail ? 'invite.tabEmail' : 'invite.tabAccount')}</> },
            { id: 'link', href: '#link', content: <><Icon name="ti-link" />{t(byEmail ? 'invite.tabCopy' : 'invite.tabLink')}</> },
          ]}>
          {way === 'account' && (
            <>
              <label className="field-label" htmlFor="invite-email">{t(byEmail ? 'invite.emailAny' : 'invite.email')}</label>
              <input id="invite-email" className={`field ${noAccount ? 'bad' : ''}`} type="email" dir="ltr" autoFocus={!byKey} value={email}
                onChange={(e) => setEmail(e.target.value)} />
              {noAccount && (
                <div className="field-error" role="alert">
                  <Icon name="ti-alert-circle" />
                  <span>
                    {t('invite.noAccount')}{' '}
                    <a className="lnk" href="#link" onClick={(e) => { e.preventDefault(); setWay('link') }}>{t('invite.makeLinkLink')}</a>{' '}
                    {t('invite.makeLinkAfter')}
                  </span>
                </div>
              )}
              {!noAccount && <div className="hint-line">{t(byEmail ? 'invite.emailAnyHint' : 'invite.emailHint')}</div>}
            </>
          )}
          <div className="field-label">{t('invite.roles')}</div>
          <RoleOptions roles={GIVEN_ROLES} value={roles} onChange={setRoles} />
          <div className="hint-line">{t('invite.rolesHint')}</div>
          {way === 'link' && <div className="hint-line">{t('invite.linkHint')}</div>}
          {refusal && !noAccount && <Callout tone="danger">{refusal.message}</Callout>}
          <Foot onClose={onClose}>
            <button type="submit" className="btn primary" disabled={sending || roles.length === 0 || (way === 'account' && !email.trim())}>
              {t(way === 'account' ? 'invite.send' : 'invite.makeLink')}
            </button>
          </Foot>
        </Tabs>
      </div>
    </Dialog>
  )
}

/** The dialog that shows an invitation link once: the warning, the link with "Copy", and what it carries. */
function LinkDialog({ token, roles, expiresAt, onClose }: { token: string; roles: Role[]; expiresAt: string; onClose: () => void }) {
  const { t, lang } = useLanguage()
  const link = `${window.location.origin}${pathOf('inviteByLink', { token })}`

  /** Copy the link, and say so; a browser that refuses leaves it to be copied by hand. */
  async function copy() {
    try {
      await navigator.clipboard.writeText(link)
      notify.success(t('invite.copied'))
    } catch {
      notify.error(t('invite.copyFailed'))
    }
  }

  return (
    <Dialog heading={t('invite.readyTitle')} onClose={onClose}>
      <Callout tone="warning"><b>{t('invite.warnTitle')}</b> {t('invite.warnBody')}</Callout>
      <div className="secret">
        <span className="code" dir="ltr">{link}</span>
        <button type="button" className="btn sm" onClick={() => void copy()}><Icon name="ti-copy" />{t('invite.copy')}</button>
      </div>
      <div className="row wrap carries">
        <span className="muted small">{t('invite.carries')}</span>
        <RoleBadges roles={roles} />
        <span className="muted small">· {t('invite.expiresOn', { date: fmtDate(expiresAt, lang) })}</span>
      </div>
      <div className="foot"><button type="button" className="btn primary" onClick={onClose}>{t('invite.done')}</button></div>
    </Dialog>
  )
}

/** The dialog that adds one of the person's own agents with roles the person holds, never the owner role. */
function AgentDialog({ onClose, onAdded }: { onClose: () => void; onAdded: () => void }) {
  const { t } = useLanguage()
  const { api, boot } = useProject()
  const { data: agents } = useLoad('GET /api/me/agents', {})
  const [agentId, setAgentId] = useState<number | null>(null)
  const [roles, setRoles] = useState<Role[]>([])
  const { refusal, sending, execute } = useCommand()
  // only the roles the person holds here are listed, and never the owner role
  const held = GIVEN_ROLES.filter((role) => boot.my_roles.includes(role))
  const chosen = agentId ?? agents?.[0]?.id ?? null

  /** Add the agent. */
  const submit = (e: FormEvent) => {
    e.preventDefault()
    void execute(() => api.addMyAgent(chosen!, roles), async () => {
      notify.success(t('addAgent.done'))
      await onAdded()
    })
  }

  return (
    <Dialog heading={t('addAgent.title')} onClose={onClose} onSubmit={submit}>
      {agents && agents.length === 0 && <p className="muted">{t('addAgent.none')}</p>}
      {agents && agents.length > 0 && (
        <>
          <span className="field-label">{t('addAgent.agent')}</span>
          <Select label={t('addAgent.agent')} value={String(chosen ?? '')} onChange={(id) => setAgentId(Number(id))}
            options={agents.map((a: Agent) => ({ value: String(a.id), label: a.display_name }))} />
          <div className="opts-gap"><RoleOptions roles={held} value={roles} onChange={setRoles} /></div>
          <div className="hint-line">{t('addAgent.hint')}</div>
        </>
      )}
      <RefusalNote message={refusal?.message} />
      <Foot onClose={onClose}><button type="submit" className="btn primary" disabled={sending || !chosen || roles.length === 0}>{t('addAgent.add')}</button></Foot>
    </Dialog>
  )
}
