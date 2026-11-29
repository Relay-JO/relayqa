/**
 * The security log: one page, and what it shows depends on who opens it.
 *
 * The admin reads every project's events and the tool's own, with a filter by project, and needs no project to open it.
 * An owner reads what concerns their project. Opened from a project it is a page of that project's frame, so the side
 * menu stays; opened with no project (the admin's, on a tool with none) it stands in the bare frame. The server decides
 * who may read what, and the table shows its refusal.
 */
import { useCallback, useState } from 'react'
import { Link } from 'react-router-dom'

import { AdminFrame } from '../../../components/AdminFrame'
import { MembersHead } from '../../../components/MembersHead'
import { SecurityLogTable } from '../components/SecurityLogTable'
import { Select } from '../../../components/Select'
import { useLanguage } from '../../../i18n/language'
import type { MessageKey } from '../../../i18n/en'
import { adminSecurityLog } from '../../../lib/apiClient'
import { useProject } from '../../../lib/ProjectContext'
import type { SecurityLog } from '../../../lib/types'
import { pathOf, useSlug } from '../../../lib/pages'

/**
 * The security log page, in three places.
 *
 * Inside a project (`/p/:slug/security-log`) it is that project's own log, a tab of its members' pages, for its owners.
 * The tool's whole log is the admin's: it opens inside one of the admin's own projects (`tool`, the "Admin" group of
 * the side menu), so the side menu is the one the admin works with; the admin who has no project reads it in the bare
 * frame, whose side menu holds the admin's group alone. The server decides who may read what.
 *
 * @param tool - the tool's whole log, inside the project the address names.
 */
export function SecurityLogPage({ tool = false }: { tool?: boolean }) {
  const slug = useSlug()
  // with no project open, only the admin has a log to read: the admin's frame sends anyone else away
  return tool || !slug ? <AdminFrame page="adminSecurityLog"><ToolLog /></AdminFrame> : <ProjectLog />
}

/** The page's head: the title and what the log holds for this reader. */
function Head({ sub }: { sub: MessageKey }) {
  const { t } = useLanguage()
  return (
    <div className="page-head">
      <div className="grow">
        <h1>{t('securityLog.title')}</h1>
        <p className="sub">{t(sub)}</p>
      </div>
    </div>
  )
}

/** The admin's log: every project and the tool itself, narrowed by a project when one is chosen. */
function ToolLog() {
  const { t, tn } = useLanguage()
  const [project, setProject] = useState('')
  // the admin is a member of few projects, or none: the filter lists the tool's, which the log's first page names
  const [projects, setProjects] = useState<SecurityLog['projects'] | null>(null)
  const keepProjects = useCallback((page: SecurityLog) => setProjects(page.projects), [])
  // a new function per project makes the table load its first page again
  const load = useCallback((offset: number, limit: number) => adminSecurityLog(project, offset, limit), [project])
  return (
    <>
      <Head sub="securityLog.adminSub" />
      <div className="filter-row">
        <span className="field-label">{t('nav.project')}</span>
        <Select label={t('nav.project')} value={project} onChange={setProject}
          options={[{ value: '', label: t('securityLog.allProjects') }, ...(projects ?? []).map((p) => ({ value: p.slug, label: p.name }))]} />
      </div>
      <SecurityLogTable load={load} showProject onFirstPage={keepProjects} heading={t('securityLog.title')}
        holds={(n) => `${tn('securityLog.events', n)} · ${t('securityLog.adminSub')}`} />
    </>
  )
}

/** An owner's log: what concerns the open project, with the way to their own sign-ins. */
function ProjectLog() {
  const { t, tn } = useLanguage()
  const { api, slug } = useProject()
  return (
    <section className="members">
      {/* a tab of the members' pages: "Members and agents" holds the project's people, their invitations and this log */}
      <MembersHead on="log" />
      <SecurityLogTable load={api.securityLog} heading={t('securityLog.title')}
        holds={(n) => `${tn('securityLog.events', n)} · ${t('securityLog.projectHolds')}`} />
      <div className="hint-line">
        {t('securityLog.projectHint')} {t('securityLog.signInsBefore')}{' '}
        <Link className="text-link" to={pathOf('accountSecurity', { slug })}>{t('securityLog.signInsLink')}</Link>
      </div>
    </section>
  )
}
