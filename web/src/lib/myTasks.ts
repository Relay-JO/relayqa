/**
 * "My tasks"'s rows as the pages read them: every task of the answer with its project,
 * the tab it stands in, its order and the filters' clicks. The server answers whose a thing is, which lane it stands in
 * and whether the person started it; the tab is the page's grouping of the last two.
 */
import type { MessageKey } from '../i18n/en'
import type { Member, MyTasks, Role, TaskDrafts, TaskProject, TaskRow, TaskWhy } from './types'
import type { ReturnState } from './wayBack'

/** Return the projects of the answer to show: one, by its slug, or all of them. */
export const projectsIn = (tasks: MyTasks | null | undefined, slug?: string): TaskProject[] =>
  (tasks?.projects ?? []).filter((p) => slug === undefined || p.slug === slug)

/** Return how many rows wait: in one project, or in all; the side menu's and "My projects"' count. */
export const rowsIn = (tasks: MyTasks | null | undefined, slug?: string): number =>
  projectsIn(tasks, slug).reduce((n, p) => n + p.checks.length + p.tickets.length + p.retests.length, 0)

/** What the person's queue holds, as the "go away" dialog counts it. */
export interface Queue { checks: number; tickets: number; retests: number }

/**
 * Return what the person's own queue holds in the projects given: the checks left of their sections, their tickets and
 * their retests, the rows whose reason is "queue" alone (what opens to their colleagues when they go away).
 */
export function queueOf(projects: TaskProject[]): Queue {
  const mine = <R extends { why: TaskWhy }>(rows: R[]) => rows.filter((r) => r.why === 'queue')
  return {
    checks: projects.flatMap((p) => mine(p.checks)).reduce((n, r) => n + (r.row === 'section' ? r.left : 0), 0),
    tickets: projects.reduce((n, p) => n + mine(p.tickets).length, 0),
    retests: projects.reduce((n, p) => n + mine(p.retests).length, 0),
  }
}

/** Return whether the roles may assign: To assign is drawn for an owner even with nothing in it (design-system.md § 9.1). */
export const assigns = (roles: readonly Role[]): boolean => roles.includes('owner')

/** One task of My tasks as a card: its project and its row, of any kind. */
export type Task = { project: TaskProject; row: TaskRow }

/** The rank of a priority in a lane: urgent, soon, an task with none of its own, later. */
export const PRIORITY_RANK = { urgent: 0, soon: 1, none: 2, later: 3 } as const

/** Return a row's priority, or `none` for a section and a check, which have none of their own. */
export function priorityOf(row: TaskRow): keyof typeof PRIORITY_RANK {
  return 'priority' in row && row.priority ? row.priority : 'none'
}

/** Return the moment a row came to the person as a number, the last of its lane when the server sent none. */
const sinceOf = (row: TaskRow): number => (row.since ? Date.parse(row.since) : Infinity)

/** Order a lane: what other work waits on first, then what the person started, then the priority, then the oldest. */
export function byOrder(a: Task, b: Task): number {
  return (b.row.waits_on - a.row.waits_on)
    || (Number(b.row.started) - Number(a.row.started))
    || (PRIORITY_RANK[priorityOf(a.row)] - PRIORITY_RANK[priorityOf(b.row)])
    || (sinceOf(a.row) < sinceOf(b.row) ? -1 : sinceOf(a.row) > sinceOf(b.row) ? 1 : 0)
}

/** Return every task of the answer, each with its project, for the lanes to split. */
export function tasksOf(tasks: MyTasks | null | undefined): Task[] {
  return (tasks?.projects ?? []).flatMap((project) =>
    [...project.checks, ...project.tickets, ...project.retests].map((row) => ({ project, row })))
}

/** One waiting batch of the Drafts tab, with its project. */
export type ProjectBatch = { project: TaskProject; batch: TaskDrafts }

/** Return every waiting batch of the answer, each with its project, newest first (design-system.md § 9.1). */
export function draftsOf(tasks: MyTasks | null | undefined): ProjectBatch[] {
  return (tasks?.projects ?? []).flatMap((project) => project.drafts.map((batch) => ({ project, batch })))
    .sort((a, b) => Date.parse(b.batch.written_at) - Date.parse(a.batch.written_at))
}

/** Return how many drafts the batches hold: the Drafts tab's count, and what the page's count adds. */
export const draftsIn = (batches: readonly ProjectBatch[]): number => batches.reduce((n, { batch }) => n + batch.drafts, 0)

/** The kind a filter knows an task by: a ticket's kind, a section in a round, or a check ("unclear", blocked). */
export function kindOf(row: TaskRow): 'bug' | 'enhancement' | 'feature' | 'section' | 'check' {
  if (row.row === 'section') return 'section'
  if (row.row === 'unclear' || row.row === 'blocked') return 'check'
  return row.kind
}

/** The tones a project's mark takes, in the order of the projects' slugs, cycling (decision 4). */
export const PROJECT_TONES = ['accent', 'purple', 'info', 'warning'] as const

/** Return the tone of a project's mark: its place among the person's projects (My tasks' or My projects') in slug order. */
export function projectTone(mine: { projects: readonly { slug: string }[] }, slug: string): (typeof PROJECT_TONES)[number] {
  const slugs = mine.projects.map((p) => p.slug).sort()
  return PROJECT_TONES[Math.max(0, slugs.indexOf(slug)) % PROJECT_TONES.length]
}

/** Return how many whole days ago a moment was, 0 for today and for a moment in the future; null for none. */
export function daysSince(since: string | null | undefined, now: number = Date.now()): number | null {
  return since ? Math.max(0, Math.floor((now - Date.parse(since)) / 86_400_000)) : null
}

/** Return the codes a way back may return to on a row: none for a section, whose codes are not sent (`isReturnedTo`), else its own. */
export function codesOf(row: TaskRow): string[] {
  if (row.row === 'section') return []
  if (row.row === 'blocked') return [row.first_code]
  return [row.code]
}

/** Return whether the way back returned to this task: a section's row by its project and section, else by its code. */
export function isReturnedTo({ project, row }: Task, back: ReturnState | null): boolean {
  if (back === null) return false
  if (row.row === 'section') return back.place?.slug === project.slug && back.place.section === row.section.id
  return codesOf(row).includes(back.was)
}

/** Return what tells one task from another within its project: a section by its round, section and reason, else a code. */
export function taskKey({ project, row }: Task): string {
  if (row.row === 'section' || row.row === 'blocked') {
    const how = row.how ? `${row.how.code}/${row.how.person ?? ''}` : ''
    return `${project.slug}/${row.row}/${row.round.id}/${row.section.id}/${row.why}/${how}`
  }
  return `${project.slug}/${row.row}/${row.code}`
}

/** The tabs of My tasks (docs/design-system.md § 9.1), in their order, with their words and the line saying their order. */
export type TaskTab = LaneTab | 'drafts'
/** The tabs a task's row stands in: a batch is no row, so Drafts is not one of them. */
export type LaneTab = 'in_progress' | 'next' | 'to_assign'
export const TABS: readonly { tab: TaskTab; label: MessageKey; order: MessageKey }[] = [
  { tab: 'in_progress', label: 'tasks.tab.inProgress', order: 'tasks.order.inProgress' },
  { tab: 'next', label: 'tasks.tab.next', order: 'tasks.order.next' },
  { tab: 'to_assign', label: 'tasks.tab.toAssign', order: 'tasks.order.toAssign' },
  { tab: 'drafts', label: 'tasks.tab.drafts', order: 'tasks.order.drafts' },
]

/** Return the tab a row stands in: the lane `assign` is To assign, a started row In progress, the rest Next. */
export function tabOf(row: TaskRow): LaneTab {
  if (row.lane === 'assign') return 'to_assign'
  return row.started ? 'in_progress' : 'next'
}

/** Return the person's last act on a row as a number, 0 for none. */
const lastActOf = (row: TaskRow): number => ('last_act_at' in row && row.last_act_at ? Date.parse(row.last_act_at) : 0)

/** Order In progress: the last the person acted on first. */
export const byLastAct = (a: Task, b: Task): number => lastActOf(b.row) - lastActOf(a.row)

/** The act a line expects, by its row and lane: its icon, its tone and its word (design-system.md § 9.1). */
export function expectOf(row: TaskRow): { icon: string; tone: string; label: MessageKey } {
  if (row.row === 'unclear') return { icon: 'ti-pencil', tone: 'warning', label: 'tasks.expect.rewrite' }
  if (row.row === 'blocked') return { icon: 'ti-lock', tone: 'purple', label: 'tasks.expect.decide' }
  if (row.lane === 'answer') return { icon: 'ti-message-2', tone: 'warning', label: 'tasks.expect.reply' }
  if (row.lane === 'fix') return { icon: 'ti-tool', tone: 'danger', label: 'tasks.expect.fix' }
  if (row.lane === 'verdict') return { icon: 'ti-gavel', tone: 'purple', label: 'tasks.expect.verdict' }
  if (row.lane === 'check') return { icon: 'ti-checklist', tone: 'accent', label: 'tasks.expect.check' }
  return { icon: 'ti-user-share', tone: 'info', label: 'tasks.expect.assign' }
}

/**
 * Return the priorities shown after a click on one (design-system.md § 9.1): with all shown, the one clicked alone; else the one
 * clicked added or taken out; none left, all again.
 */
export function pickPriority(all: readonly string[], on: readonly string[], key: string): string[] {
  if (on.length === all.length) return [key]
  const next = on.includes(key) ? on.filter((x) => x !== key) : [...on, key]
  return next.length ? all.filter((x) => next.includes(x)) : [...all]
}

/** A person an in-place assignment may name: their id, name, whether they are away, and whether it is the person. */
export interface Assignee { id: number; name: string; away: boolean; me: boolean }

/**
 * Return the people a task of To assign may be assigned to, as the tool's assign forms offer them: those the server
 * says can be assigned the work (a test for a section or a retest, the fix for a ticket), but the one a retest bars from
 * judging, the person last.
 */
export function assigneesOf(row: TaskRow, members: readonly Member[], meId: number | undefined): Assignee[] {
  const work = row.row === 'section' || row.row === 'retest' ? 'test' : 'fix'
  const barred = row.row === 'retest' ? row.barred_from_judging : null
  const fit = members.filter((m) => m.assignable_to.includes(work) && m.id !== barred)
  return [...fit.filter((m) => m.id !== meId), ...fit.filter((m) => m.id === meId)]
    .map((m) => ({ id: m.id, name: m.name, away: m.away_since !== null, me: m.id === meId }))
}
