/**
 * The admin's projects page, their home (ADR 0006): every project with its owners, its member count and its size, and never its content.
 *
 * A project whose owners' accounts are all suspended, or whose owner was removed, has no active owner: the admin names
 * one, among its members or from outside it by their account's email, and never themself. The named person becomes an
 * owner on accepting. With no project in the tool the page says so. "New project" creates one of the admin's own, as
 * any account does.
 */
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'

import { AdminFrame } from '../../../components/AdminFrame'
import { Callout } from '../../../components/AuthShell'
import { DataTable, type Column } from '../../../components/DataTable'
import { Dialog } from '../../../components/Dialog'
import { Icon } from '../../../components/Icon'
import { Foot } from '../../../components/MembersHead'
import { FieldError } from '../../../components/PasswordField'
import { ROLE_NAME } from '../../../components/Roles'
import { Who } from '../../../components/Who'
import { useLanguage } from '../../../i18n/language'
import { nameOwner, type RefusalCode } from '../../../lib/apiClient'
import { notify } from '../../../lib/notify'
import type { ProjectOverview } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'
import { useLoad } from '../../../lib/useLoad'
import { pathOf, useSlug } from '../../../lib/pages'

/** The refusals of a naming that belong beside the email field. */
const EMAIL_REFUSALS: RefusalCode[] = ['ADMIN_CANNOT_NAME_SELF', 'NO_SUCH_ACCOUNT', 'ACCOUNT_SUSPENDED']

/** The admin's projects page, in the admin's frame. */
export function AdminProjectsPage() {
  return <AdminFrame page="adminProjects"><Projects /></AdminFrame>
}

/** The projects, their table and the dialog that names an owner. */
function Projects() {
  const { t } = useLanguage()
  const slug = useSlug()
  const { data, error } = useLoad('GET /api/admin/projects', {})
  const [naming, setNaming] = useState<ProjectOverview | null>(null)
  const rows = data ?? []
  const ownerless = rows.filter((p) => !p.has_active_owner).length

  const columns: Column<ProjectOverview>[] = [
    { key: 'project', header: t('nav.project'), kind: 'auto', cell: (p) => <b>{p.name}</b>, hover: (p) => p.name },
    {
      key: 'owners', header: t('adminProjects.owners'), kind: 'auto', cell: (p) => (
        <div className="row wrap">
          {p.owners.map((owner, index) => (
            // a person's name is not unique: two owners may share one
            <span key={index} className="row">
              <Who name={owner.name} kind="human" />
              {owner.suspended && <span className="badge t-danger">{t('adminAccounts.suspended')}</span>}
            </span>
          ))}
          {p.owners.length === 0 && <span className="muted">{t('common.none')}</span>}
        </div>
      ),
    },
    { key: 'members', header: t('adminProjects.members'), kind: 'auto', cell: (p) => p.member_count },
    {
      key: 'size', header: t('adminProjects.size'), kind: 'auto', cell: (p) => (
        <span>
          <span className="ltr">{t('adminProjects.megabytes', { n: (p.attachment_bytes / 1_048_576).toFixed(1) })}</span>{' '}
          <span className="muted small">· {t('adminProjects.rows', { n: p.row_count.toLocaleString('en') })}</span>
        </span>
      ),
    },
    {
      key: 'actions', header: '', kind: 'auto', cell: (p) => (p.has_active_owner ? null : (
        <div className="row wrap">
          <span className="badge t-danger">{t('adminProjects.noActiveOwner')}</span>
          {p.named_owner && <span className="badge dashed t-accent">{t('adminProjects.named', { name: p.named_owner })}</span>}
          <button type="button" className="btn sm" onClick={() => setNaming(p)}>{t('adminProjects.nameOwner')}</button>
        </div>
      )),
    },
  ]

  return (
    <section className="members">
      <div className="page-head">
        <div className="grow">
          <h1>{t('adminProjects.title')}</h1>
          <p className="sub">{t('adminProjects.sub', { n: rows.length, ownerless })}</p>
        </div>
        <Link className="btn primary" to={pathOf('projects', { slug }, { new: 1 })}><Icon name="ti-plus" />{t('projects.new')}</Link>
      </div>
      {error && <div className="error-box">{error}</div>}
      {data && rows.length === 0 ? (
        <div className="card project-none">
          <Icon name="ti-folders" /><b>{t('adminProjects.empty')}</b>
          <span>{t('adminProjects.emptyHint')}</span>
        </div>
      ) : (
        <div className="card flush"><DataTable rows={rows} columns={columns} rowKey={(p) => p.slug} /></div>
      )}
      <Callout tone="accent"><b>{t('adminProjects.outsideTitle')}</b> {t('adminProjects.outsideBody')}</Callout>
      {naming && <NameOwnerDialog project={naming} onClose={() => setNaming(null)} onDone={() => setNaming(null)} />}
    </section>
  )
}

/**
 * The dialog that names an owner for a project with no active owner: one of its members first, and below them a person
 * from outside the project, by their account's email. Never the admin.
 */
function NameOwnerDialog({ project, onClose, onDone }: { project: ProjectOverview; onClose: () => void; onDone: () => void }) {
  const { t } = useLanguage()
  const { data: candidates } = useLoad('GET /api/admin/projects/{slug}/owner-candidates', { path: { slug: project.slug } })
  // the member chosen by their id, or 'outside' for a person named by their email; null until the admin picks
  const [chosen, setChosen] = useState<number | 'outside' | null>(null)
  const [email, setEmail] = useState('')
  const { refusal, sending, execute } = useCommand()
  const outside = chosen === 'outside' || (candidates?.length === 0 && chosen === null)
  const atEmail = refusal && EMAIL_REFUSALS.includes(refusal.code)
  const lastOwners = project.owners.map((owner) => owner.name).join(t('common.listSep'))

  /** Name the person, and say that they become an owner on accepting. */
  const submit = (e: FormEvent) => {
    e.preventDefault()
    void execute(() => nameOwner(project.slug, outside ? { email } : { person_id: chosen as number }), async (grant) => {
      notify.success(t('nameOwner.done', { name: grant.person_name }), t(outside ? 'nameOwner.doneOutside' : 'nameOwner.doneMember'))
      await onDone()
    })
  }

  return (
    <Dialog heading={t('nameOwner.title', { project: project.name })} onClose={onClose} onSubmit={submit}>
      <p className="lead">{project.owners.length ? t('nameOwner.leadSuspended', { names: lastOwners }) : t('nameOwner.leadRemoved')}</p>
      {candidates && candidates.length === 0 && <div className="note-box muted">{t('nameOwner.noMember')}</div>}
      {candidates && candidates.length > 0 && (
        <>
          <div className="field-label">{t('nameOwner.amongMembers')}</div>
          <div className="opts">
            {candidates.map((c) => (
              <label key={c.person_id} className="opt">
                <input type="radio" name="name-owner" checked={chosen === c.person_id} onChange={() => setChosen(c.person_id)} />
                <span>
                  <b>{c.name}</b>
                  <span className="d"><span className="ltr">{c.email}</span> · {c.roles.map((role) => t(ROLE_NAME[role])).join(t('common.listSep'))}</span>
                </span>
              </label>
            ))}
          </div>
        </>
      )}
      <div className="field-label">{t('nameOwner.fromOutside')}</div>
      <div className="opts">
        <label className="opt">
          <input type="radio" name="name-owner" checked={outside} onChange={() => setChosen('outside')} />
          <span><b>{t('nameOwner.outside')}</b><span className="d">{t('nameOwner.outsideNote')}</span></span>
        </label>
      </div>
      {outside && (
        <>
          <label className="field-label" htmlFor="name-owner-email">{t('nameOwner.email')}</label>
          <input id="name-owner-email" className={`field ${atEmail ? 'bad' : ''}`} type="email" dir="ltr" value={email}
            onChange={(e) => setEmail(e.target.value)} />
          {atEmail && <FieldError>{refusal.code === 'NO_SUCH_ACCOUNT' ? t('nameOwner.noAccount') : refusal.message}</FieldError>}
        </>
      )}
      <div className="hint-line">{t('nameOwner.hint')}</div>
      {refusal && !atEmail && <Callout tone="danger">{refusal.message}</Callout>}
      <Foot onClose={onClose}>
        <button type="submit" className="btn primary" disabled={sending || !candidates || (outside ? !email.trim() : chosen === null)}>
          {t('adminProjects.nameOwner')}
        </button>
      </Foot>
    </Dialog>
  )
}
