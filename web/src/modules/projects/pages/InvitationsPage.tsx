/**
 * The "Invitations" tab of the members' pages: who
 * was invited (a person, in their account, or a link that has not been used), with which roles, by whom, and when the
 * invitation ends, with "Cancel" on each.
 *
 * The page is the owners'. A link is not shown again here: it was shown once, when it was made.
 */
import { DataTable, type Column } from '../../../components/DataTable'
import { Icon } from '../../../components/Icon'
import { ListFrame } from '../../../components/ListFrame'
import { MembersHead } from '../../../components/MembersHead'
import { RefusalNote } from '../../../components/RefusalNote'
import { RoleBadges } from '../../../components/Roles'
import { Who } from '../../../components/Who'
import type { MessageKey } from '../../../i18n/en'
import { useLanguage } from '../../../i18n/language'
import { daysLeft, fmtDate } from '../../../lib/format'
import { notify } from '../../../lib/notify'
import { useProject } from '../../../lib/ProjectContext'
import type { Invitation } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'
import { useMembers } from '../lib/useMembers'

/** The badge beside an invitation, by its kind: one sent by email reads alike, with an account or not. */
const BADGE: Record<Invitation['kind'], MessageKey> = {
  account: 'invitations.inAccount', email: 'invitations.byEmail', link: 'invitations.notUsed',
}

/** The invitations page. */
export function InvitationsPage() {
  const { t, tn, lang } = useLanguage()
  const { api } = useProject()
  const { members, invitations } = useMembers()
  const { execute, refusal } = useCommand()
  const rows = invitations.data ?? []
  const expired = rows.filter((i) => i.state === 'expired').length

  /** Cancel an invitation, and say that it no longer works. */
  async function cancel(invitation: Invitation) {
    await execute(() => api.cancelInvitation(invitation.id), () => {
      notify.success(t('invitations.cancelled'), t('invitations.cancelledSub'))
    })
  }

  const columns: Column<Invitation>[] = [
    {
      key: 'invited', header: t('invitations.invited'), kind: 'wrap', cell: (i) => (
        <div className="row wrap">
          {i.kind === 'account' && <Who name={i.invited_name ?? ''} kind="human" email={i.invited_email} />}
          {i.kind === 'email' && <span className="ltr"><Who name={i.invited_email ?? ''} kind="human" /></span>}
          {i.kind === 'link' && <span className="who"><Icon name="ti-link" className="link-mark" /><span>{t('invitations.link')}</span></span>}
          <span className="badge dashed t-neutral">{t(BADGE[i.kind])}</span>
        </div>
      ),
    },
    { key: 'roles', header: t('members.roles'), kind: 'auto', cell: (i) => <RoleBadges roles={i.roles} /> },
    { key: 'by', header: t('invitations.by'), kind: 'auto', cell: (i) => i.created_by_name },
    {
      key: 'expires', header: t('invitations.expires'), kind: 'auto', cell: (i) => {
        const days = daysLeft(i.expires_at)
        return i.state === 'expired'
          ? <span className="badge plain t-warning">{t('invitations.expired')}</span>
          : <><span className={days <= 1 ? 'tone-text t-warning' : ''}>{tn('invitations.inDays', days)}</span> <span className="muted small ltr">{fmtDate(i.expires_at, lang)}</span></>
      },
    },
    { key: 'cancel', header: '', kind: 'fit', cell: (i) => <button type="button" className="btn sm danger" onClick={() => void cancel(i)}>{t('invitations.cancel')}</button> },
  ]

  return (
    <section className="members">
      <MembersHead on="invitations" counts={{ members: members.data?.members.length, invitations: rows.length }} />
      <RefusalNote box message={invitations.error ?? refusal?.message} />
      {invitations.data && rows.length === 0 && (
        <div className="card project-none"><Icon name="ti-mail-forward" /><b>{t('invitations.none')}</b><span>{t('invitations.noneBody')}</span></div>
      )}
      {rows.length > 0 && (
        <ListFrame heading={t('members.tabInvitations')} holds={[tn('invitations.holds', rows.length), expired > 0 && tn('invitations.holdsExpired', expired)].filter(Boolean).join(' · ')}>
          <DataTable noHead rows={rows} columns={columns} rowKey={(i) => i.id} />
        </ListFrame>
      )}
      <div className="hint-line">{t('invitations.hint')}</div>
    </section>
  )
}
