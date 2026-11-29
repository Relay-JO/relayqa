/**
 * "My projects": every project the person is a member of, as a line of one list (design-system.md § 9.1), with its pulse (the round in
 * view and how far it came, the open and urgent tickets, what waits for the person) and the state's switch, and the
 * dialog that creates a new one (docs/design-system.md § 9.1).
 *
 * A person's projects belong to their account, so the page sends a visitor who is not signed in to the sign-in. An
 * invitation is the first line; the projects follow by what waits for the person, most first, or by name, a search
 * filters them, and the pager of design-system.md § 5.2 pages them. A person with no project and no invitation sees why the page is
 * empty; "New project" stays a choice in the page's head, and the address with `?new=1` opens its dialog (the admin's projects page links to it). A page at both
 * addresses: inside a project the bar keeps the project.
 */
import { useState, type FormEvent } from 'react'
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom'

import { Callout } from '../../../components/AuthShell'
import { Icon } from '../../../components/Icon'
import { ListFrame } from '../../../components/ListFrame'
import { NoProjectCard } from '../components/NoProjectCard'
import { Pager } from '../../../components/Pager'
import { ProjectMark } from '../../../components/ProjectMark'
import { RefusalNote } from '../../../components/RefusalNote'
import { ROLE_NAME, RoleCircles } from '../../../components/Roles'
import { SearchField } from '../../../components/SearchField'
import { Select } from '../../../components/Select'
import { StateSwitch } from '../../../components/StateLine'
import { useLanguage } from '../../../i18n/language'
import { acceptInvitation, createProject, declineInvitation } from '../../../lib/apiClient'
import { fmtDay } from '../../../lib/format'
import { projectTone } from '../../../lib/myTasks'
import { BRANCH_SIZES, pageOf, type Paging } from '../../../lib/paging'
import { notify } from '../../../lib/notify'
import { useSession } from '../../../lib/SessionContext'
import type { MyInvitation, MyProject } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'
import { useLoad } from '../../../lib/useLoad'
import { pathOf } from '../../../lib/pages'

/** The orders of the list: what waits for the person, most first, or the projects' names. */
const ORDERS = ['waiting', 'name'] as const

/** The "My projects" page. */
export function ProjectsPage() {
  const { t, tn } = useLanguage()
  const { me, ready } = useSession()
  const [params, setParams] = useSearchParams()
  const navigate = useNavigate()
  const [typed, setTyped] = useState('')
  // one read: the projects with their pulse and the invitations that wait (.claude/rules/architecture.md § Performance)
  const mine = useLoad('GET /api/me/projects', me ? {} : null)
  const { error } = mine
  const data = mine.data?.projects
  const invited = mine.data?.invitations ?? []
  const { execute } = useCommand()
  const creating = params.get('new') === '1'
  const [order, setOrder] = useState<'waiting' | 'name'>('waiting')
  const [paging, setPaging] = useState<Paging>({ page: 0, per: BRANCH_SIZES[1] })
  const text = typed.trim().toLowerCase()
  // by what waits for the person, most first, or by name; the search hides the lines whose name does not hold the text
  const shown = [...(data ?? [])]
    .sort((a, b) => (order === 'waiting' ? b.waiting - a.waiting : 0) || a.name.localeCompare(b.name))
    .filter((p) => p.name.toLowerCase().includes(text))
  const { from, to } = pageOf(shown.length, paging)

  /** Accept or decline an invitation from its card; accepting opens the project's My tasks. */
  async function answer(id: number, accept: boolean) {
    const refused = accept
      ? await execute(() => acceptInvitation(id), (joined) => navigate(pathOf('tasks', { slug: joined.project_slug })))
      : await execute(() => declineInvitation(id))
    if (refused) notify.error(refused.message)
  }

  if (ready && !me) return <Navigate to={pathOf('signIn')} replace />
  return (
    <div className="projects-page">
      <div className="page-head">
        <div className="grow">
          <h1>{t('projects.title')}</h1>
          <p className="sub">{t('projects.sub')}</p>
        </div>
        <button className="btn primary" onClick={() => setParams({ new: '1' })}><Icon name="ti-plus" />{t('projects.new')}</button>
      </div>
      {error && <div className="error-box">{error}</div>}
      {data && data.length + invited.length > 0 && (
        <ListFrame heading={tn('projects.count', data.length)}
          act={(
            <>
              <SearchField label={t('projects.search', { n: data.length })} typed={typed} onType={(v) => { setTyped(v); setPaging({ ...paging, page: 0 }) }} />
              <Select compact label={t('projects.order')} value={order} options={ORDERS.map((o) => ({ value: o, label: t(o === 'waiting' ? 'projects.orderWaiting' : 'projects.orderName') }))}
                onChange={(v) => { setOrder(v as typeof order); setPaging({ ...paging, page: 0 }) }} />
            </>
          )}>
          {invited.map((invitation) => <ProjectInviteLine key={invitation.id} invitation={invitation} onAnswer={answer} />)}
          {shown.slice(from, to).map((p) => <ProjectLine key={p.slug} project={p} tone={projectTone({ projects: data }, p.slug)} />)}
          <Pager total={shown.length} paging={paging} sizes={BRANCH_SIZES} onChange={setPaging} />
        </ListFrame>
      )}
      {data && data.length === 0 && invited.length === 0 && (
        <NoProjectCard />
      )}
      {creating && <NewProjectDialog onClose={() => setParams({})} />}
    </div>
  )
}

/** An invitation as the list's first line: the project, who invited the person and as what, "Decline" and "Accept". */
function ProjectInviteLine({ invitation, onAnswer }: { invitation: MyInvitation; onAnswer: (id: number, accept: boolean) => Promise<void> }) {
  const { t } = useLanguage()
  const roles = invitation.roles.map((role) => t(ROLE_NAME[role])).join(t('common.listSep'))
  return (
    <div className="project-pulse invitation">
      <ProjectMark name={invitation.project_name} tone="accent" named />
      <div>
        <div className="project-pulse-top">
          <b>{invitation.project_name}</b>
          <span className="badge dashed t-accent">{t('projects.invitationWaits')}</span>
        </div>
        <div className="project-pulse-facts">{t('projects.invitedBy', { name: invitation.invited_by_name, roles })}</div>
      </div>
      <div className="project-pulse-end project-pulse-answer">
        <button type="button" className="btn sm ghost" onClick={() => void onAnswer(invitation.id, false)}>{t('bell.decline')}</button>
        <button type="button" className="btn sm primary" onClick={() => void onAnswer(invitation.id, true)}>{t('bell.accept')}</button>
      </div>
    </div>
  )
}

/**
 * A project's line (design-system.md § 9.1): its mark, its name and roles, its description and facts; at its end what waits, the
 * round's bar and the state's switch. The line as a whole opens the project, through its name's link stretched over
 * it; the My tasks link and the switch sit above that link.
 */
function ProjectLine({ project: p, tone }: { project: MyProject; tone: string }) {
  const { t, tn, lang } = useLanguage()
  const { pulse } = p
  const rate = pulse && pulse.total > 0 ? Math.round((pulse.tested * 100) / pulse.total) : 0
  return (
    <div className={`project-pulse ${p.away ? 'away' : ''}`}>
      <ProjectMark name={p.name} tone={tone} named />
      <div>
        <div className="project-pulse-top">
          <Link className="project-pulse-name" to={pathOf('round', { slug: p.slug })}>{p.name}</Link>
          <RoleCircles roles={p.roles} />
        </div>
        {p.description && <p className="project-pulse-desc">{p.description}</p>}
        <div className="project-pulse-facts">
          <span>{pulse?.round_number != null ? t('projects.round', { n: pulse.round_number, title: pulse.round_title ?? '' }) : t('projects.noRound')}</span>
          <span>{t('projects.openTickets', { n: pulse?.open_tickets ?? 0 })}</span>
          {pulse && pulse.urgent_tickets > 0 && <span className="tone-text t-danger">{t('tickets.urgent', { n: pulse.urgent_tickets })}</span>}
          {p.last_opened_at && <span>{t('projects.opened', { date: fmtDay(p.last_opened_at, lang) })}</span>}
        </div>
      </div>
      <div className="project-pulse-end">
        {p.waiting > 0
          ? <Link className="wait-count project-pulse-wait" to={pathOf('tasks', { slug: p.slug })}>{tn('projects.inMyTasks', p.waiting)}</Link>
          : <span className="muted small">{t('projects.nothingWaits')}</span>}
        {pulse?.round_number != null && (
          <div className="project-pulse-round">
            <span className="muted">{t('round.map.checked', { tested: pulse.tested, total: pulse.total })}</span>
            <div className="project-pulse-bar"><span style={{ width: `${rate}%` }} /></div>
          </div>
        )}
        <StateSwitch away={p.away} slug={p.slug} project={p.name} />
      </div>
    </div>
  )
}

/** The dialog that creates a project: its name, its code in the address, and the link of its code repo. */
function NewProjectDialog({ onClose }: { onClose: () => void }) {
  const { t } = useLanguage()
  const navigate = useNavigate()
  const [form, setForm] = useState({ name: '', slug: '', repoUrl: '' })
  const { execute, sending, refusal } = useCommand()

  /** Create the project, say so, and open its settings page, where its environments and languages are added. */
  async function save(e: FormEvent) {
    e.preventDefault()
    await execute(() => createProject({ name: form.name, slug: form.slug, repo_url: form.repoUrl.trim() || null }), (created) => {
      notify.success(t('projects.created', { name: created.name }), t('projects.createdSub'))
      navigate(pathOf('projectSettings', { slug: created.slug }, { created: 1 }))
    })
  }

  return (
    <div className="modal-back open" onClick={(e) => e.target === e.currentTarget && onClose()}>
      <form className="modal" role="dialog" aria-label={t('projects.new')} onSubmit={save}>
        <h3>{t('projects.new')}</h3>
        <label className="field-label req" htmlFor="project-name">{t('projects.name')}</label>
        <input id="project-name" className="field" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        <label className="field-label req" htmlFor="project-slug">{t('projects.slug')}</label>
        <input id="project-slug" className="field ltr" value={form.slug}
          onChange={(e) => setForm({ ...form, slug: e.target.value.toLowerCase() })} />
        <div className="hint-line">{t('projects.slugHint')}</div>
        <label className="field-label" htmlFor="project-repo">{t('projects.repoUrl')}</label>
        <input id="project-repo" className="field ltr" placeholder="https://github.com/…" value={form.repoUrl}
          onChange={(e) => setForm({ ...form, repoUrl: e.target.value })} />
        <div className="hint-line">{t('projects.repoUrlHint')}</div>
        <Callout tone="accent">{t('projects.firstOwner')}</Callout>
        <RefusalNote box message={refusal?.message} />
        <div className="foot">
          <button type="submit" className="btn primary" disabled={sending || !form.name.trim() || !form.slug.trim()}>
            <Icon name="ti-device-floppy" />{t('projects.create')}
          </button>
          <button type="button" className="btn ghost" onClick={onClose}>{t('common.cancel')}</button>
        </div>
      </form>
    </div>
  )
}
