/**
 * "My invitations", a tab of "My account": the
 * projects whose owners invited the person into their account, each with "Accept" and "Decline".
 *
 * Accepting joins the project with the roles the invitation names and opens it; declining tells the owner who sent it. The
 * same invitation shows in the bell, and in the person's projects, where it can be answered too.
 */
import { useNavigate } from 'react-router-dom'

import { useLanguage } from '../../../i18n/language'
import { acceptInvitation, declineInvitation, loadMe } from '../../../lib/apiClient'
import { daysLeft, fmtDate } from '../../../lib/format'
import { notify } from '../../../lib/notify'
import { useSession } from '../../../lib/SessionContext'
import type { MyInvitation } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'
import { useLoad } from '../../../lib/useLoad'
import { DataTable, type Column } from '../../../components/DataTable'
import { Icon } from '../../../components/Icon'
import { ListFrame } from '../../../components/ListFrame'
import { RefusalNote } from '../../../components/RefusalNote'
import { ROLE_NAME, RoleBadges } from '../../../components/Roles'
import { Who } from '../../../components/Who'
import { pathOf } from '../../../lib/pages'

/** The list of the invitations that wait for the person's answer. */
export function MyInvitations() {
  const { t, tn, lang } = useLanguage()
  const navigate = useNavigate()
  const { data, error } = useLoad('GET /api/me/invitations', {})
  const { execute, refusal } = useCommand()
  const { setMe } = useSession()

  /** Accept or decline one invitation; accepting opens the project, and the session is read again for its count. */
  async function answer(invitation: MyInvitation, accept: boolean) {
    if (accept) {
      await execute(() => acceptInvitation(invitation.id), (joined) => {
        notify.success(t('join.joined', { project: invitation.project_name }), t('join.joinedSub', {
          roles: invitation.roles.map((r) => t(ROLE_NAME[r])).join(t('common.listSep')) }))
        void loadMe().then(setMe)
        navigate(pathOf('round', { slug: joined.project_slug }))
      })
      return
    }
    await execute(() => declineInvitation(invitation.id), () => notify.success(t('myInvitations.declined')))
  }

  const columns: Column<MyInvitation>[] = [
    { key: 'project', header: t('myInvitations.project'), kind: 'auto', cell: (i) => <b>{i.project_name}</b> },
    { key: 'by', header: t('myInvitations.by'), kind: 'auto', cell: (i) => <Who name={i.invited_by_name} kind="human" /> },
    { key: 'roles', header: t('myInvitations.roles'), kind: 'auto', cell: (i) => <RoleBadges roles={i.roles} /> },
    {
      key: 'expires', header: t('invitations.expires'), kind: 'auto',
      cell: (i) => <>{tn('invitations.inDays', daysLeft(i.expires_at))} <span className="muted small ltr">{fmtDate(i.expires_at, lang)}</span></>,
    },
    {
      key: 'answer', header: '', kind: 'auto', cell: (i) => (
        <div className="row">
          <button type="button" className="btn sm ghost" onClick={() => void answer(i, false)}>{t('bell.decline')}</button>
          <button type="button" className="btn sm primary" onClick={() => void answer(i, true)}>{t('bell.accept')}</button>
        </div>
      ),
    },
  ]

  return (
    <section className="my-invitations">
      <RefusalNote box message={error ?? refusal?.message} />
      {data && data.length === 0 && (
        <div className="card project-none"><Icon name="ti-mail-opened" /><b>{t('myInvitations.none')}</b><span>{t('myInvitations.noneBody')}</span></div>
      )}
      {data && data.length > 0 && (
        <ListFrame heading={t('invitations.title')} holds={tn('account.waiting', data.length)}>
          <DataTable noHead rows={data} columns={columns} rowKey={(i) => i.id} />
        </ListFrame>
      )}
      <div className="hint-line">{t('myInvitations.hint')}</div>
    </section>
  )
}
