/**
 * A task of "My tasks" as a line of the work list (docs/design-system.md § 9.1), and a project's line in To assign
 * (design-system.md § 9.1).
 *
 * A line is one row of six columns: the project, what it is, the detail, the act expected, the priority and the time.
 * The code, or a section's name, is the line's link to its task, and the rest of the line opens nothing; a
 * section's name enters its round and opens the section's page. Every link into a check or a ticket carries the page it stands on, so the way back
 * returns to the line. Home draws a task's kind with `KindIconOf`.
 */
import type { CSSProperties, ReactNode } from 'react'
import { Link } from 'react-router-dom'

import { useLanguage } from '../../../i18n/language'
import { projectApi } from '../../../lib/apiClient'
import { lookupName, lookupOf } from '../../../lib/lookups'
import { fmtTime } from '../../../lib/format'
import { daysSince, expectOf, isReturnedTo, priorityOf, tabOf, type ProjectBatch, type Task, type TaskTab } from '../../../lib/myTasks'
import { notify } from '../../../lib/notify'
import { pathOf } from '../../../lib/pages'
import { toneClass } from '../../../lib/tone'
import type { Lookups, TaskProject, TaskRow, TaskTicket } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'
import type { Origin, ReturnState } from '../../../lib/wayBack'
import { AssignPick } from './AssignPick'
import { Icon } from '../../../components/Icon'
import { KIND_ICON } from '../../../components/KindMark'
import { OpenLink } from '../../../components/OpenLink'
import { ProjectMark } from '../../../components/ProjectMark'
import { TakenBy } from '../../../components/TakenBy'

/** Where a line leads: the page, and the round to enter first for a check or a section of a running round. */
interface Link { to: string; round?: number }

/** Return where a line leads (design-system.md § 9.1): a section's page in its round, a check's page, or a ticket's page. */
function linkOf({ project, row }: Task): Link {
  const slug = project.slug
  if (row.row === 'section') return { to: pathOf('node', { slug, id: String(row.section.id) }), round: row.round.id }
  if (row.row === 'unclear') return { to: pathOf('check', { slug, code: row.code }) }
  if (row.row === 'blocked') return { to: pathOf('check', { slug, code: row.first_code }), round: row.round.id }
  return { to: pathOf('ticket', { slug, code: row.code }) }
}

/** Return the words of how long a task has waited: today, yesterday, or "N days ago"; none when the server sent no moment. */
function useAge(since: string | null | undefined): string | null {
  const { t, tn } = useLanguage()
  const days = daysSince(since)
  if (days === null) return null
  return days === 0 ? t('tasks.today') : tn('tasks.age', days)
}

/** Return a ticket's or retest's kind icon, coloured by the kind the server named. */
export function KindIconOf({ kind, lookups }: { kind: TaskTicket['kind']; lookups: Lookups | null }) {
  const { lang } = useLanguage()
  const value = lookupOf(lookups, 'ticket_kinds', kind)
  return <Icon name={KIND_ICON[kind]} className={`tone-text ${toneClass(value?.tone)}`} label={lookupName(value, lang)} />
}

/** What a line's code links to: where it leads, where the line stands, and the round to enter first. */
interface CodeLink { to: string; here: () => Origin; before?: () => Promise<boolean> }

/** What the task is: a section's icon and name, or the icon of its kind and its code; the name or code links to the task. */
function Subject({ row, lookups, link }: { row: TaskRow; lookups: Lookups | null; link: CodeLink }): ReactNode {
  const { t } = useLanguage()
  const open = (text: string, className: string) => (
    <OpenLink className={`task-open ${className}`} to={link.to} here={link.here} before={link.before}>{text}</OpenLink>
  )
  if (row.row === 'section') return <><Icon name="ti-layout-grid" />{open(row.section.title, 'tasks-section')}</>
  if (row.row === 'unclear') return <><Icon name="ti-help-circle" className="tone-text t-info" label={t('tasks.unclear')} />{open(row.code, 'code')}</>
  if (row.row === 'blocked') return <><Icon name="ti-lock" className="tone-text t-purple" label={t('tasks.blocked')} />{open(row.first_code, 'code')}</>
  return <><KindIconOf kind={row.kind} lookups={lookups} />{open(row.code, 'code')}</>
}

/** The title of a task as a line says it: a ticket's, a check's, or the section with the number of its blocked checks. */
function useTitle(row: TaskRow): string {
  const { t } = useLanguage()
  if (row.row === 'section') return ''
  if (row.row === 'blocked') return t('tasks.blockedTitle', { section: row.section.title, n: row.count })
  return row.title
}

/** Return what enters a line's round before its page opens, or undefined for a line with no round to enter. */
function useEnterRound(round: number | undefined, project: TaskProject): (() => Promise<boolean>) | undefined {
  const { execute } = useCommand()
  if (round === undefined) return undefined
  // a check is recorded in the round the person entered
  return async () => {
    const refused = await execute(() => projectApi(project.slug).enterRound(round))
    if (refused) notify.error(refused.message)
    return refused === null
  }
}

/**
 * The act a line expects, as a neutral tag: it informs, so it takes no colour of its own, and its icon alone carries its
 * lane's tone. A paused ticket says so; In progress draws none but the pause.
 */
function ExpectedAct({ row, tab }: { row: TaskRow; tab: TaskTab }) {
  const { t } = useLanguage()
  if (row.row === 'ticket' && row.started && row.paused_at !== null) {
    return <span className="badge plain t-neutral task-expect"><Icon name="ti-clock-pause" />{t('tasks.paused')}</span>
  }
  if (tab === 'in_progress') return null
  const { icon, tone, label } = expectOf(row)
  return (
    <span className="badge plain t-neutral task-expect" style={{ '--lane': `var(--${tone})` } as CSSProperties}>
      <Icon name={icon} />{t(label)}
    </span>
  )
}

/** A priority as the tool's tag in its colour, with its dot: it decides which task comes first; none for none. */
function PriorityTag({ row, lookups }: { row: TaskRow; lookups: Lookups | null }) {
  const { lang } = useLanguage()
  const priority = priorityOf(row)
  if (priority === 'none') return null
  const value = lookupOf(lookups, 'priorities', priority)
  return <span className={`badge ${toneClass(value?.tone)}`}>{lookupName(value, lang) ?? priority}</span>
}

/** The person's last act on a task: today or yesterday with its time, else how many days ago. */
function LastAct({ at }: { at: string }) {
  const { t, tn } = useLanguage()
  const days = daysSince(at) ?? 0
  const time = fmtTime(at)
  if (days === 0) return <>{t('tasks.lastAct.today', { time })}</>
  if (days === 1) return <>{t('tasks.lastAct.yesterday', { time })}</>
  return <>{tn('tasks.age', days)}</>
}

/** The detail of a line: a section's bar and what is left of it, else the title, its question or reason, and the agent. */
function Detail({ row }: { row: TaskRow }) {
  const { t } = useLanguage()
  const title = useTitle(row)
  if (row.row === 'section') {
    const done = row.total ? Math.round((100 * (row.total - row.left)) / row.total) : 0
    return (
      <>
        <span className="task-bar"><i style={{ width: `${done}%` }} /></span>
        <span className="task-muted">{t('tasks.left', { left: row.left, total: row.total })} · {t('rounds.roundN', { number: row.round.number })}</span>
        {row.taken_by && <TakenBy name={row.taken_by} thing="section" actedAt={row.taken_by_acted_at} />}
      </>
    )
  }
  const quote = row.row === 'ticket' ? row.question ?? row.given_back : row.row === 'unclear' ? row.question : row.row === 'blocked' ? row.note : null
  return (
    <>
      <span className="task-title"><bdi>{title}</bdi></span>
      {quote && <span className="task-muted task-quote"><bdi>«{quote}»</bdi></span>}
      {row.row === 'ticket' && row.taken_by && (row.status === 'reopened'
        ? <span className="task-muted">{t('tasks.how.backAgain')} · <TakenBy name={row.taken_by} thing="ticket" done /></span>
        : <TakenBy name={row.taken_by} thing="ticket" paused={row.paused_at !== null} actedAt={row.paused_at ?? row.taken_by_acted_at} />)}
      {row.row === 'retest' && row.taken_by && <TakenBy name={row.taken_by} thing="ticket" />}
    </>
  )
}

/**
 * One task as a line of its tab: its project, what it is (the link to its task), its detail, the act it expects,
 * its priority and its time. In In progress a section's line carries "Continue · <code>" in place of its act and
 * priority, and the time is the person's last act.
 */
export function TaskLine({ task, tab, tone, lookups, back, branch = false, origin }: {
  task: Task
  tab: TaskTab
  /** The tone of the project's mark. */
  tone: string
  lookups: Lookups | null
  /** The code the way back returned from, which the line holding it is ringed for. */
  back: ReturnState | null
  /** A line under its project's line in To assign: the project is not repeated. */
  branch?: boolean
  origin: () => Origin
}) {
  const { t } = useLanguage()
  const { row, project } = task
  const link = linkOf(task)
  const enter = useEnterRound(link.round, project)
  const age = useAge(row.since)
  const going = tab === 'in_progress'
  const continueCode = going && row.row === 'section' ? row.continue_code : null
  const continueEnter = useEnterRound(row.row === 'section' ? row.round.id : undefined, project)
  const lastAct = going && 'last_act_at' in row ? row.last_act_at : null
  return (
    <div className={`task-line ${isReturnedTo(task, back) ? 'was' : ''}`}>
      {!branch && (
        <span className="task-project"><ProjectMark name={project.name} tone={tone} named /><Link className="project-link" to={pathOf('round', { slug: project.slug })}>{project.name}</Link></span>
      )}
      <span className="task-what"><Subject row={row} lookups={lookups} link={{ to: link.to, here: origin, before: enter }} /></span>
      <span className="task-detail"><Detail row={row} /></span>
      {continueCode
        ? (
          <span className="task-act task-go-cell">
            <OpenLink className="task-go" to={pathOf('check', { slug: project.slug, code: continueCode })} here={origin} before={continueEnter}>
              <Icon name="ti-player-play" />{t('tasks.act.continue')}<span className="code inherit">{continueCode}</span>
            </OpenLink>
          </span>
        )
        : (
          <>
            <span className="task-act">
              {/* blocked checks keep their guide "Decide": a note is decided on its check, not assigned (design-system.md § 9.1) */}
              {tabOf(row) === 'to_assign' && row.row !== 'blocked' ? <AssignPick task={task} /> : <ExpectedAct row={row} tab={tab} />}
            </span>
            <span className="task-prio">{!going && <PriorityTag row={row} lookups={lookups} />}</span>
          </>
        )}
      <span className="task-time">{lastAct ? <LastAct at={lastAct} /> : age}</span>
    </div>
  )
}

/** A waiting batch as a line of the Drafts tab (design-system.md § 9.1): its project, its place, how many drafts from whom, "Review", its time. */
export function DraftBatchLine({ entry: { project, batch }, tone }: { entry: ProjectBatch; tone: string }) {
  const { t, tn } = useLanguage()
  const age = useAge(batch.written_at)
  const review = pathOf('draftReview', { slug: project.slug, batch: String(batch.batch_id) })
  return (
    <div className="task-line">
      <span className="task-project"><ProjectMark name={project.name} tone={tone} named /><Link className="project-link" to={pathOf('round', { slug: project.slug })}>{project.name}</Link></span>
      <span className="task-what"><Icon name="ti-file-pencil" /><Link className="task-open tasks-section" to={review}>{batch.place}</Link></span>
      <span className="task-detail"><span className="task-title"><bdi>{tn('tasks.draftsFrom', batch.drafts, { agent: batch.agent_name })}</bdi></span></span>
      <span className="task-act task-go-cell"><Link className="task-go" to={review}><Icon name="ti-eye-check" />{t('tasks.review')}</Link></span>
      <span className="task-time">{age}</span>
    </div>
  )
}

/**
 * A project's line in To assign (design-system.md § 9.1): its mark, name and fold mark, what it holds, how many are urgent and how old
 * its oldest is. A click opens and folds its tasks under it.
 */
export function ProjectLine({ project, tone, rows, open, onToggle }: {
  project: TaskProject
  tone: string
  rows: Task[]
  open: boolean
  onToggle: () => void
}) {
  const { t, tn } = useLanguage()
  const sections = rows.filter((task) => task.row.row === 'section').length
  const tickets = rows.length - sections
  const urgent = rows.filter((task) => priorityOf(task.row) === 'urgent').length
  const oldest = rows.map((task) => task.row.since).filter((since): since is string => !!since).sort()[0]
  const days = daysSince(oldest)
  const what = [tickets && tn('tasks.groupTickets', tickets), sections && tn('tasks.groupSections', sections)].filter(Boolean).join(' · ')
  return (
    <button type="button" className="task-line task-group" aria-expanded={open} onClick={onToggle}>
      <span className="task-group-name">
        <ProjectMark name={project.name} tone={tone} named /><span>{project.name}</span>
        <Icon name={open ? 'ti-chevron-up' : 'ti-chevron-down'} />
      </span>
      <span className="task-detail"><span className="task-title">{what}</span></span>
      <span className="task-group-urgent">{urgent > 0 && <span className="badge t-danger">{t('tasks.groupUrgent', { n: urgent })}</span>}</span>
      <span className="task-time">{days !== null && t('tasks.groupOldest', { age: days === 0 ? t('tasks.today') : tn('tasks.age', days) })}</span>
    </button>
  )
}
