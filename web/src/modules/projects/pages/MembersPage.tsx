/**
 * "Members and agents" of a project:
 * the person with their email and their state on the avatar, their roles, when they were last active, and what may be
 * done about them, in the list's frame (docs/design-system.md § 9.1).
 *
 * Each row offers what its `allowed_actions` say: an owner changes roles and removes members; another owner's roles are
 * that owner's alone, so that row says so and offers no button. The owner role is offered from the roles dialog, and
 * "Drop my owner role when they accept" makes the offer a transfer. A member the owner role was offered to sees a banner
 * with "Accept" and "Decline". Every member may leave, and the last owner may not.
 */
import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { Callout } from '../../../components/AuthShell'
import { DataTable, type Column } from '../../../components/DataTable'
import { Dialog } from '../../../components/Dialog'
import { Icon } from '../../../components/Icon'
import { ListFrame } from '../../../components/ListFrame'
import { Foot, MembersHead } from '../../../components/MembersHead'
import { RefusalNote } from '../../../components/RefusalNote'
import { OptionCard, RoleOptions } from '../../../components/RolePicker'
import { GIVEN_ROLES, ROLE_NAME, RoleBadges } from '../../../components/Roles'
import { UnderOwner } from '../../../components/UnderOwner'
import { Who } from '../../../components/Who'
import { useLanguage } from '../../../i18n/language'
import { acceptOwnerGrant, declineOwnerGrant } from '../../../lib/apiClient'
import { age, fmtDate, fmtDay } from '../../../lib/format'
import { notify } from '../../../lib/notify'
import { useAllowed, useProject } from '../../../lib/ProjectContext'
import { useSession } from '../../../lib/SessionContext'
import type { Member, OwnerGrant, Role } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'
import { useMembers } from '../lib/useMembers'
import { pathOf } from '../../../lib/pages'

/** The dialog open over the page: the roles of a member, a removal to confirm, leaving, or setting a member away. */
type MemberDialog = { kind: 'roles'; member: Member } | { kind: 'remove'; member: Member } | { kind: 'leave' } | { kind: 'away'; member: Member }

/** The members page. */
export function MembersPage() {
  const { t, tn, lang } = useLanguage()
  const { api, boot } = useProject()
  const { me } = useSession()
  const { members, invitations } = useMembers()
  const allowed = useAllowed()
  const [dialog, setDialog] = useState<MemberDialog | null>(null)
  const { execute, refusal } = useCommand()
  const rows = members.data?.members ?? []
  // a project whose developers mark commits ready with no repo to open them in: its owners are told, until the
  // link is set
  const noRepo = allowed('update_project') && !boot.project.repo_url && rows.some((m) => m.roles.includes('developer'))
  const grants = members.data?.owner_grants ?? []
  const owners = rows.filter((m) => m.roles.includes('owner')).length
  /** The offer of the owner role that waits for this person, if one does. */
  const offerTo = (id: number): OwnerGrant | undefined => grants.find((g) => g.person_id === id)
  const mine = offerTo(me?.id ?? -1)

  /** Close the dialog. */
  const done = () => setDialog(null)

  const leaveButton = <button type="button" className="btn sm danger" onClick={() => setDialog({ kind: 'leave' })}>{t('members.leave')}</button>
  const awayButton = (m: Member) => (
    <button type="button" className="btn sm ghost" onClick={() => setDialog({ kind: 'away', member: m })}><Icon name="ti-moon" />{t('members.setAway')}</button>
  )
  const rolesButton = (m: Member) => <button type="button" className="btn sm ghost" onClick={() => setDialog({ kind: 'roles', member: m })}>{t('members.rolesBtn')}</button>
  /** What may be pressed on a row, for this reader: the row's own `allowed_actions`. */
  const actions = (m: Member) => {
    const acts = m.allowed_actions
    const grant = offerTo(m.id)
    // another owner's row offers nothing to an owner, and says it is theirs alone
    if (acts.length === 0) {
      return m.roles.includes('owner') && allowed('change_roles') ? <span className="muted small"><Icon name="ti-lock" /> {t('members.locked')}</span> : null
    }
    return (
      <div className="row">
        {acts.includes('set_member_away') && awayButton(m)}
        {acts.includes('change_roles') && (grant && grant.granted_by_id === me?.id
          ? <button type="button" className="btn sm ghost" onClick={() => void execute(() => api.cancelOwnerGrant(grant.id))}>{t('grant.cancel')}</button>
          : rolesButton(m))}
        {acts.includes('remove_member')
          ? <button type="button" className="btn sm danger" onClick={() => setDialog({ kind: 'remove', member: m })}>{t('members.remove')}</button>
          : acts.includes('remove_my_agent') && <button type="button" className="btn sm danger" onClick={() => void execute(() => api.removeMyAgent(m.id))}>{t('members.remove')}</button>}
        {acts.includes('leave_project') && leaveButton}
      </div>
    )
  }
  const columns: Column<Member>[] = [
    {
      key: 'person', header: t('members.person'), kind: 'wrap', hover: (m) => m.name, cell: (m) => (m.kind === 'agent'
        ? <UnderOwner><Who avatar name={m.name} kind={m.kind} email={m.email} /></UnderOwner>
        : <Who avatar name={m.name} kind={m.kind} email={m.email} away={m.away_since ? t('members.awaySince', { date: fmtDay(m.away_since, lang) }) : null} />),
    },
    {
      key: 'roles', header: t('members.roles'), kind: 'auto', cell: (m) => (
        <div className="row">
          <RoleBadges roles={m.roles} />
          {m.suspended && <span className="badge t-danger">{t('members.suspended')}</span>}
          {offerTo(m.id) && <span className="badge dashed t-accent">{t('members.pendingOwner')}</span>}
        </div>
      ),
    },
    {
      key: 'active', header: t('members.lastActive'), kind: 'fit',
      cell: (m) => <span className="muted">{m.last_active_at ? age(m.last_active_at, lang) : t('agents.never')}</span>,
    },
    { key: 'actions', header: '', kind: 'fit', cell: actions },
  ]

  const people = rows.filter((m) => m.kind === 'human')
  // what the frame's head says the list holds (design-system.md § 9.1): its people, its agents, its owners and who is away; a count of 0 is left out
  const holds = [
    tn('members.holds.people', people.length),
    rows.length > people.length && tn('account.agents', rows.length - people.length),
    owners > 0 && tn('members.holds.owners', owners),
    people.some((m) => m.away_since) && tn('members.holds.away', people.filter((m) => m.away_since).length),
  ].filter(Boolean).join(' · ')

  return (
    <section className="members">
      <MembersHead on="members"
        counts={{ members: rows.length, invitations: allowed('pending_invitations') ? invitations.data?.length : undefined }} />
      <RefusalNote box message={members.error ?? refusal?.message} />
      {mine && (
        <div className="card banner">
          <div className="grow">
            <b>{t('members.bannerTitle', { name: mine.granted_by_name })}</b> <span className="sec">{t('members.bannerSub')}</span>
            <div className="muted small">{t('members.offerLapses', { date: fmtDate(mine.expires_at, lang) })}</div>
          </div>
          <button type="button" className="btn primary" onClick={() => void execute(() => acceptOwnerGrant(mine.id))}>{t('bell.accept')}</button>
          <button type="button" className="btn ghost" onClick={() => void execute(() => declineOwnerGrant(mine.id))}>{t('bell.decline')}</button>
        </div>
      )}
      {noRepo && (
        <div className="mb"><Callout tone="warning">
          {t('members.noRepo')} <Link className="text-link" to={pathOf('projectSettings', { slug: boot.project.slug }, { tab: 'repo' })}>{t('members.noRepoLink')}</Link>
        </Callout></div>
      )}
      <ListFrame heading={t('members.tabMembers')} holds={holds}>
        <DataTable noHead rows={rows} columns={columns} rowKey={(m) => m.id} rowClass={(m) => (m.kind === 'agent' ? 'agent-row' : '')} />
      </ListFrame>
      <div className="hint-line">{t(owners > 1 ? 'members.hintOwners' : 'members.hint')}</div>
      {dialog?.kind === 'roles' && <RolesDialog member={dialog.member} onClose={() => setDialog(null)} onDone={done} />}
      {dialog?.kind === 'remove' && <RemoveDialog member={dialog.member} onClose={() => setDialog(null)} onDone={done} />}
      {dialog?.kind === 'leave' && <LeaveDialog onClose={() => setDialog(null)} />}
      {dialog?.kind === 'away' && <AwayMemberDialog member={dialog.member} onClose={() => setDialog(null)} onDone={done} />}
    </section>
  )
}

/** The dialog that sets a member away, for one who left with no warning: it lists what the member holds, which it opens. */
function AwayMemberDialog({ member, onClose, onDone }: { member: Member; onClose: () => void; onDone: () => void }) {
  const { t, tn } = useLanguage()
  const { api } = useProject()
  const { refusal, sending, execute } = useCommand()
  const held = [
    member.holds.checks > 0 && tn('count.checks', member.holds.checks),
    member.holds.tickets.length > 0 && member.holds.tickets.join(t('common.listSep')),
  ].filter(Boolean)

  /** Set the member away. */
  const submit = (e: FormEvent) => {
    e.preventDefault()
    void execute(() => api.setMemberAway(member.id), onDone)
  }

  return (
    <Dialog heading={t('members.setAwayTitle', { name: member.name })} onClose={onClose} onSubmit={submit}>
      <p className="lead">{t('members.setAwayText')}</p>
      <div className="note-box small">{held.length ? held.join(' · ') : t('members.holdsNothing')}</div>
      <RefusalNote message={refusal?.message} />
      <Foot onClose={onClose}><button type="submit" className="btn primary" disabled={sending}>{t('members.setAwayConfirm')}</button></Foot>
    </Dialog>
  )
}

/**
 * The dialog that sets a member's roles.
 *
 * For a member who is no owner it also offers the owner role, with the choice to make the offer a transfer; for the
 * person themself, an owner, the owner card is theirs to untick unless they are the only owner.
 */
function RolesDialog({ member, onClose, onDone }: { member: Member; onClose: () => void; onDone: () => void }) {
  const { t } = useLanguage()
  const { api } = useProject()
  const { me } = useSession()
  const isMe = member.id === me?.id
  const wasOwner = member.roles.includes('owner')
  const agent = member.kind === 'agent'
  const [roles, setRoles] = useState<Role[]>(member.roles.filter((r) => r !== 'owner'))
  const [owner, setOwner] = useState(wasOwner)
  const [drop, setDrop] = useState(false)
  const { refusal, sending, execute } = useCommand()
  const granting = owner && !wasOwner
  const transfer = granting && drop
  // the person is the only owner (every member may leave, so a row that does not offer it is the last owner's), and the box of their own owner role is unticked: the server would refuse it
  const lastOwner = wasOwner && !owner && !member.allowed_actions.includes('leave_project')
  const roleSet = [...(wasOwner && owner ? ['owner'] : []), ...roles]

  /** Save the roles, and offer the owner role when it was ticked. */
  const submit = (e: FormEvent) => {
    e.preventDefault()
    void execute(async () => {
      await api.changeRoles(member.id, roleSet)
      if (granting) await api.grantOwner(member.id, drop)
    }, async () => {
      notify.success(t('roles.saved', { name: member.name }), granting ? t(transfer ? 'roles.transferWaits' : 'roles.grantWaits') : undefined)
      await onDone()
    })
  }

  return (
    <Dialog heading={isMe ? t('roles.yourTitle') : t('roles.title', { name: member.name })} onClose={onClose} onSubmit={submit}>
      <div className="opts">
        {!agent && (
          <>
            <OptionCard label={t(ROLE_NAME.owner)} checked={owner} onChange={setOwner}
              note={wasOwner ? t('roles.ownerKept') : t('roles.ownerNote', { name: member.name })} />
            {granting && <OptionCard sub label={t('roles.drop')} note={t('roles.dropNote')} checked={drop} onChange={setDrop} />}
          </>
        )}
      </div>
      <div className="opts-gap"><RoleOptions roles={GIVEN_ROLES} value={roles} onChange={setRoles} /></div>
      {transfer && <Callout tone="warning"><b>{t('roles.transferTitle')}</b> {t('roles.transferBody', { name: member.name })}</Callout>}
      {lastOwner && (
        <div className="field-error" role="alert">
          <Icon name="ti-alert-circle" /><span><b>{t('roles.lastOwnerTitle')}</b> {t('roles.lastOwnerBody')}</span>
        </div>
      )}
      <RefusalNote message={refusal?.message} />
      <Foot onClose={onClose}>
        <button type="submit" className="btn primary" disabled={sending || lastOwner || roleSet.length === 0}>
          {t(transfer ? 'roles.transfer' : 'common.save')}
        </button>
      </Foot>
    </Dialog>
  )
}

/** The dialog that confirms a removal: the access ends at once, so it says what follows before it happens. */
function RemoveDialog({ member, onClose, onDone }: { member: Member; onClose: () => void; onDone: () => void }) {
  const { t } = useLanguage()
  const { api } = useProject()
  const { refusal, sending, execute } = useCommand()

  /** Remove the member. */
  const submit = (e: FormEvent) => {
    e.preventDefault()
    void execute(() => api.removeMember(member.id), async () => {
      notify.success(t('remove.done', { name: member.name }))
      await onDone()
    })
  }

  return (
    <Dialog heading={t('remove.title', { name: member.name })} onClose={onClose} onSubmit={submit}>
      <p className="lead">{t('remove.lead')}</p>
      <RefusalNote message={refusal?.message} />
      <Foot onClose={onClose}><button type="submit" className="btn danger" disabled={sending}>{t('members.remove')}</button></Foot>
    </Dialog>
  )
}

/** The dialog that confirms leaving: the person's access ends at once, and their agents' with it. */
function LeaveDialog({ onClose }: { onClose: () => void }) {
  const { t } = useLanguage()
  const { api, boot } = useProject()
  const navigate = useNavigate()
  const { refusal, sending, execute } = useCommand()

  /** Leave, and go to the person's projects. */
  const submit = (e: FormEvent) => {
    e.preventDefault()
    void execute(() => api.leave(), () => {
      notify.success(t('leave.done', { project: boot.project.name }))
      navigate(pathOf('projects'))
    })
  }

  return (
    <Dialog heading={t('leave.title', { project: boot.project.name })} onClose={onClose} onSubmit={submit}>
      <p className="lead">{t('leave.lead')}</p>
      <div className="hint-line">{t('leave.hint')}</div>
      <RefusalNote message={refusal?.message} />
      <Foot onClose={onClose}><button type="submit" className="btn danger" disabled={sending}>{t('leave.confirm')}</button></Foot>
    </Dialog>
  )
}
