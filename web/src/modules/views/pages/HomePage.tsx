/**
 * "Home" (docs/design-system.md § 9.1): the page a person lands on, a short report of what happens around them.
 *
 * The greeting and the day's line; the five projects opened last; an invitation that waits; Stuck; then What's New, the bell's lines on one timeline.
 * One read, `GET /api/me/home`; What's New draws the bell's answer, a frame read. A page at both addresses: inside a
 * project the bar keeps the project.
 */
import { useState, type CSSProperties, type ReactNode } from 'react'
import { Link, Navigate } from 'react-router-dom'

import { Icon } from '../../../components/Icon'
import { OpenLink } from '../../../components/OpenLink'
import { ProjectMark } from '../../../components/ProjectMark'
import { RoleBadges } from '../../../components/Roles'
import { KindIconOf } from '../components/TaskCards'
import { WhatsNew } from '../components/WhatsNew'
import { useLanguage } from '../../../i18n/language'
import { useBell } from '../../../lib/bell'
import { fmtDay, fmtToday, isolated } from '../../../lib/format'
import { urgentCount } from '../../../lib/home'
import { daysSince, projectTone, tasksOf, type Task } from '../../../lib/myTasks'
import { pathOf, useSlug } from '../../../lib/pages'
import { useSession } from '../../../lib/SessionContext'
import type { Home, MyProject, StuckRow } from '../../../lib/types'
import { useAnswerLine } from '../../../lib/useAnswerLine'
import { useLoad } from '../../../lib/useLoad'
import { useLookups } from '../../../lib/useLookups'
import { useHere } from '../../../lib/wayBack'

/** The page. */
export function HomePage() {
  const { me, ready } = useSession()
  const slug = useSlug()
  // one read: the projects by name, the stuck work and the tasks (.claude/rules/architecture.md § Performance)
  const page = useLoad('GET /api/me/home', me ? {} : null)
  if (ready && !me) return <Navigate to={pathOf('signIn')} replace />
  return (
    <div className="home-page">
      {me && page.data && <Head name={me.name.split(' ')[0]} tasks={tasksOf(page.data.tasks)} />}
      {page.data && <HomeProjects projects={page.data.projects} slug={slug} />}
      {page.error && <div className="error-box">{page.error}</div>}
      <Invitations />
      {page.data && <Stuck rows={page.data.stuck} data={page.data} />}
      {page.data && <WhatsNew projects={page.data.projects} />}
    </div>
  )
}

/** The greeting, and under it the day: the date, what waits and in how many projects, the urgent ones. */
function Head({ name, tasks }: { name: string; tasks: Task[] }) {
  const { t, tn, lang } = useLanguage()
  const n = tasks.length
  const urgent = urgentCount(tasks)
  const projects = new Set(tasks.map((task) => task.project.slug)).size
  const sum = n === 0 ? t('home.nothingWaits') : `${tn('home.waiting', n)} ${tn('home.inProjects', projects)}`
  return (
    <div className="page-head">
      <div className="grow">
        <h1>{t('home.greeting', { name })}</h1>
        <p className="sub">
          {fmtToday(lang)} · {sum}
          {n > 0 && urgent > 0 && <> · <span className="tone-text t-danger">{t('home.urgent', { n: urgent })}</span></>}
        </p>
      </div>
    </div>
  )
}

/** How many projects Home's line holds (design-system.md § 9.1). */
const HOME_PROJECTS = 5

/**
 * The five projects the person opened last, newest first, each a chip that opens it with what waits there; then "All
 * my projects" (design-system.md § 9.1). Drawn from two projects up.
 */
function HomeProjects({ projects, slug }: { projects: MyProject[]; slug?: string }) {
  const { t } = useLanguage()
  if (projects.length < 2) return null
  const opened = (p: MyProject) => (p.last_opened_at ? Date.parse(p.last_opened_at) : -Infinity)
  const last = [...projects].sort((a, b) => opened(b) - opened(a) || a.name.localeCompare(b.name)).slice(0, HOME_PROJECTS)
  const all = (pathOf as unknown as (page: string, params: { slug?: string }) => string)('projects', { slug })
  return (
    <nav className="home-projects" aria-label={t('home.projects')}>
      {last.map((p) => (
        <Link key={p.slug} className="home-project" to={pathOf('round', { slug: p.slug })}>
          <ProjectMark name={p.name} tone={projectTone({ projects }, p.slug)} named />
          <bdi>{p.name}</bdi>
          {p.waiting > 0 && <span className="n">{p.waiting}</span>}
        </Link>
      ))}
      <Link className="home-projects-all" to={all}>{t('nav.allProjects')}</Link>
    </nav>
  )
}

/** The bell's lines that wait for an answer (an invitation, an owner grant), each a card with "Accept" and "Decline" (design-system.md § 9.1). */
function Invitations() {
  const { t } = useLanguage()
  const bell = useBell()
  const answer = useAnswerLine()
  return (
    <>
      {bell?.notifications.filter((line) => line.needs_answer).map((line) => (
        <div key={line.id} className="home-invite">
          <Icon name="ti-mail" />
          <span className="grow">
            <b><bdi>{line.done_by_name}</bdi></b> {t(line.kind === 'invitation' ? 'bell.invitation' : 'bell.ownerGrant')} <b><bdi>{line.project_name}</bdi></b>
            {line.kind === 'invitation' && line.roles.length > 0 && <> <RoleBadges roles={line.roles} /></>}
          </span>
          <button type="button" className="btn sm primary" onClick={() => void answer(line, true)}>{t('bell.accept')}</button>
          <button type="button" className="btn sm ghost" onClick={() => void answer(line, false)}>{t('bell.decline')}</button>
        </div>
      ))}
    </>
  )
}

/** A part's head: its icon, its name, the words beside it and its count, then what stands at its end. */
function PartHead({ icon, name, sub, count, children }: {
  icon?: string; name: string; sub?: string; count?: number; children?: ReactNode
}) {
  return (
    <div className="hn-head">
      <h2>{icon && <Icon name={icon} />}{name}{sub && <small>{sub}</small>}{count !== undefined && <span className="n">{count}</span>}</h2>
      {children}
    </div>
  )
}

/** How many stuck cards show folded; the phone shows one fewer (design-system.md § 9.1). */
const STUCK_FOLDED = 3

/** Stuck: a card a stuck ticket, three and "+N more" folded, every card open; nothing at all when nothing is stuck. */
function Stuck({ rows, data }: { rows: StuckRow[]; data: Home }) {
  const { t } = useLanguage()
  const [open, setOpen] = useState(false)
  if (rows.length === 0) return null
  const folded = rows.length > STUCK_FOLDED && !open
  const shown = folded ? rows.slice(0, STUCK_FOLDED) : rows
  const rest = rows.length - STUCK_FOLDED
  return (
    <section className="hn-sec hn-attn">
      <PartHead icon="ti-alert-triangle" name={t('home.stuck.title')} sub={t('home.stuck.sub')} count={rows.length}>
        {rows.length > STUCK_FOLDED && open && (
          <button type="button" className="btn sm ghost hn-less" onClick={() => setOpen(false)}>
            <Icon name="ti-chevron-up" />{t('home.stuck.less')}
          </button>
        )}
      </PartHead>
      <div className={`hn-cards ${folded ? 'more' : ''}`}>
        {shown.map((row) => <StuckCard key={`${row.slug} ${row.code}`} row={row} data={data} />)}
        {folded && (
          <button type="button" className="hn-more-card" onClick={() => setOpen(true)}>
            <b dir="ltr"><span className="hn-d">+{rest}</span><span className="hn-m">+{rest + 1}</span></b>
            <small>{t('home.stuck.more')}</small>
          </button>
        )}
      </div>
    </section>
  )
}

/** A stuck ticket's card: its project, kind and code, its title, why it is stuck and what unsticks it; it opens the ticket. */
function StuckCard({ row, data }: { row: StuckRow; data: Home }) {
  const { t, tn, lang } = useLanguage()
  const lookups = useLookups().data
  const origin = useHere({ key: 'nav.home' }, 'ti-home')
  const name = data.projects.find((p) => p.slug === row.slug)?.name ?? row.slug
  const days = tn('home.stuck.days', daysSince(row.since) ?? 0)
  const stall = row.why === 'own' || row.why === 'agent'
  const why = row.why === 'own' ? t('home.stuck.own', { days })
    : row.why === 'agent' ? t('home.stuck.agent', { name: isolated(row.agent ?? ''), days })
      : row.why === 'release' ? t('home.stuck.release', { release: isolated(row.release ?? '') })
        : t('home.stuck.date', { date: row.return_date ? fmtDay(row.return_date, lang) : '' })
  const act = row.why === 'own' ? 'home.stuck.ownAct' : row.why === 'agent' ? 'home.stuck.agentAct' : 'home.stuck.deferredAct'
  return (
    <OpenLink to={pathOf('ticket', { slug: row.slug, code: row.code })} here={origin} className="round-att hn-card"
      style={{ '--tone': `var(--${stall ? 'warning' : 'info'})` } as CSSProperties}>
      <span className="top"><ProjectMark name={name} tone={projectTone(data, row.slug)} /><KindIconOf kind={row.kind} lookups={lookups} /><span className="code">{row.code}</span></span>
      <span className="ttl"><bdi>{row.title}</bdi></span>
      <span className="t">{row.why === 'agent' && <Icon name="ti-robot" className="agent-mark" />}{why}</span>
      {row.pause_reason && <span className="pause-mark"><Icon name="ti-clock-pause" />{t('home.stuck.paused', { reason: row.pause_reason })}</span>}
      <small>{t(act)}</small>
    </OpenLink>
  )
}
