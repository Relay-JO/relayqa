/**
 * "My tasks" (docs/design-system.md § 9.1): every act waiting for the person, in every project, as a work list in three
 * tabs: In progress, Next and To assign, and a fourth, Drafts, while a batch of drafts waits (design-system.md § 9.1).
 *
 * One page at two addresses: inside a project the bar keeps the project, and the page still shows the work of every
 * project. The server works out whose each task is, which lane it stands in and whether the person started it; the tab
 * is the page's grouping of the last two (`tabOf`). The project, the kind and the priority narrow the tabs; the state,
 * the pages of the lists included, is the page's own.
 */
import { Fragment, useState } from 'react'
import { Navigate } from 'react-router-dom'

import { AssignPeople } from '../components/AssignPick'
import { Icon } from '../../../components/Icon'
import { Empty } from '../../../components/Layout'
import { Pager } from '../../../components/Pager'
import { Tabs } from '../../../components/Tabs'
import { ALL_PROJECTS, KindFilter, PRIORITY_FILTERS, PriorityFilter, ProjectFilter } from '../components/TaskFilters'
import { DraftBatchLine, ProjectLine, TaskLine } from '../components/TaskCards'
import { useLanguage } from '../../../i18n/language'
import {
  TABS, assigns, byLastAct, byOrder, draftsIn, draftsOf, isReturnedTo, kindOf, priorityOf, projectTone, tabOf, taskKey, tasksOf,
  type LaneTab, type ProjectBatch, type Task, type TaskTab,
} from '../../../lib/myTasks'
import { BRANCH_SIZES, ROOT_SIZES, pageOf, type Paging } from '../../../lib/paging'
import { pathOf } from '../../../lib/pages'
import { useSession } from '../../../lib/SessionContext'
import { readSaved, save } from '../../../lib/storage'
import type { Lookups, MyTasks } from '../../../lib/types'
import { useLookups } from '../../../lib/useLookups'
import { useMyTasks } from '../../../lib/useMyTasks'
import { useHere, useRestoredScroll, useReturned, type Origin, type ReturnState } from '../../../lib/wayBack'

/** The key under which a browser remembers it was asked to allow the tool's notifications. */
const NOTIFY_ASKED = 'notifyAsked'

/**
 * The line that asks, once per browser, to allow the tool's notifications: "Allow" asks the browser, "Not now"
 * hides it. Nothing shows where the browser has no notifications, or once they were allowed or refused.
 */
function NotifyAsk() {
  const { t } = useLanguage()
  const [shown, setShown] = useState(
    () => typeof Notification !== 'undefined' && Notification.permission === 'default' && readSaved(NOTIFY_ASKED) !== '1')
  if (!shown) return null
  /** Remember the question was asked, whatever the answer, and hide the line. */
  const done = () => {
    save(NOTIFY_ASKED, '1')
    setShown(false)
  }
  return (
    <div className="note-box mb row">
      <Icon name="ti-bell" />
      <span className="grow">{t('notify.ask')}</span>
      <button type="button" className="btn sm primary" onClick={() => void Notification.requestPermission().finally(done)}>{t('notify.allow')}</button>
      <button type="button" className="btn sm ghost" onClick={done}>{t('notify.notNow')}</button>
    </div>
  )
}

/** Count the rows by what `key` says of each; an task the key does not name is not counted. */
function countBy(rows: Task[], key: (task: Task) => string): Record<string, number> {
  const counts: Record<string, number> = {}
  for (const task of rows) counts[key(task)] = (counts[key(task)] ?? 0) + 1
  return counts
}

/** The order of each tab's list (design-system.md § 9.1): In progress by the last act, Next by `byOrder`, To assign's branches by `byOrder`. */
const ORDER: Record<LaneTab, (a: Task, b: Task) => number> = { in_progress: byLastAct, next: byOrder, to_assign: byOrder }

/** Return the key of a list's paging: the tab, or a project's branches in To assign. */
const listKey = (tab: TaskTab, slug: string) => (tab === 'to_assign' ? `to_assign/${slug}` : tab)

/** Return the rows of a tab, in its order; Drafts holds batches, no row. */
const inTab = (tab: TaskTab, rows: Task[]) => (tab === 'drafts' ? [] : rows.filter((task) => tabOf(task.row) === tab).sort(ORDER[tab]))

/** Return what the project filter counts: each project's rows and drafts. */
function projectCounts(all: Task[], batches: ProjectBatch[]): Record<string, number> {
  const counts = countBy(all, (task) => task.project.slug)
  for (const { project, batch } of batches) counts[project.slug] = (counts[project.slug] ?? 0) + batch.drafts
  return counts
}

/**
 * Return where the way back reopens the page (design-system.md § 9.1): the tab holding the task returned to, the page of its list
 * holding it, and its project open in To assign; In progress's first page when the page was not returned to.
 */
function reopenAt(all: Task[], returned: ReturnState | null): { tab: TaskTab; paging: Record<string, Paging>; opened: string[] } {
  const back = all.find((task) => isReturnedTo(task, returned))
  if (!back) return { tab: 'in_progress', paging: {}, opened: [] }
  const tab = tabOf(back.row)
  const sizes = tab === 'to_assign' ? BRANCH_SIZES : ROOT_SIZES
  const list = inTab(tab, all).filter((task) => tab !== 'to_assign' || task.project.slug === back.project.slug)
  const page = Math.floor(list.findIndex((task) => isReturnedTo(task, returned)) / sizes[0])
  return { tab, paging: { [listKey(tab, back.project.slug)]: { page, per: sizes[0] } }, opened: tab === 'to_assign' ? [back.project.slug] : [] }
}

/** What draws the lines of a list: the answer (for the projects' tones), the lookups, the code returned to and where the page stands. */
interface Lines { tasks: MyTasks; lookups: Lookups | null; back: ReturnState | null; origin: () => Origin }

/** One list, paged by its sizes: the lines of its page, then its pager. */
function PagedLines({ rows, tab, sizes, paging, onPaging, lines, branch = false }: {
  rows: Task[]; tab: TaskTab; sizes: readonly number[]; paging: Paging; onPaging: (paging: Paging) => void; lines: Lines; branch?: boolean
}) {
  const { from, to } = pageOf(rows.length, paging)
  return (
    <>
      {rows.slice(from, to).map((task) => (
        <TaskLine key={taskKey(task)} task={task} tab={tab} tone={projectTone(lines.tasks, task.project.slug)} lookups={lines.lookups}
          back={lines.back} origin={lines.origin} branch={branch} />
      ))}
      <Pager total={rows.length} paging={paging} sizes={sizes} onChange={onPaging} />
    </>
  )
}

/** The Drafts tab's list, paged as a root list (design-system.md § 5.2): the batches of its page, then its pager. */
function PagedBatches({ batches, tasks, paging, onPaging }: { batches: ProjectBatch[]; tasks: MyTasks; paging: Paging; onPaging: (paging: Paging) => void }) {
  const { from, to } = pageOf(batches.length, paging)
  return (
    <div className="task-list">
      {batches.slice(from, to).map((entry) => <DraftBatchLine key={entry.batch.batch_id} entry={entry} tone={projectTone(tasks, entry.project.slug)} />)}
      <Pager total={batches.length} paging={paging} sizes={ROOT_SIZES} onChange={onPaging} />
    </div>
  )
}

/** The filters, the tabs, the list of the tab chosen and the empty states, over the answer. */
function WorkList({ tasks }: { tasks: MyTasks }) {
  const { t } = useLanguage()
  const lookups = useLookups().data
  const origin = useHere({ key: 'tasks.title' }, 'ti-inbox')
  const back = useReturned()
  const all = tasksOf(tasks)
  const drafts = draftsOf(tasks)
  const [reopened]= useState(() => reopenAt(all, back))
  const [chosen, setProject] = useState(ALL_PROJECTS)
  const [kind, setKind] = useState('')
  const [priorities, setPriorities] = useState<string[]>([...PRIORITY_FILTERS])
  const [tab, setTab] = useState<TaskTab>(reopened.tab)
  // each list's page and size, by `listKey` (decision 6: the page's state, not the address or the account)
  const [paging, setPaging] = useState<Record<string, Paging>>(reopened.paging)
  // the projects open in To assign
  const [opened, setOpened] = useState<string[]>(reopened.opened)

  if (!all.length && !drafts.length) {
    return <Empty><Icon name="ti-mood-smile" /> {t('tasks.empty')}<div className="small muted mt-sm">{t('tasks.emptySub')}</div></Empty>
  }

  /** Send every list back to its first page, keeping the size each chose (design-system.md § 5.2). */
  const firstPages = () => setPaging((now) => Object.fromEntries(Object.entries(now).map(([key, p]) => [key, { ...p, page: 0 }])))
  /** Return a filter's or a tab's setter that sends the lists back to their first page too. */
  const resetting = <V,>(set: (value: V) => void) => (value: V) => {
    set(value)
    firstPages()
  }
  /** Return the paging of a list, its first page by its smallest size when it has none yet. */
  const pagingOf = (key: string, sizes: readonly number[]): Paging => paging[key] ?? { page: 0, per: sizes[0] }
  const setList = (key: string) => (next: Paging) => setPaging({ ...paging, [key]: next })

  // a project the person went away in since is no filter any more: all projects show
  const project = tasks.projects.some((p) => p.slug === chosen && !p.away) ? chosen : ALL_PROJECTS
  const inProject = all.filter((task) => project === ALL_PROJECTS || task.project.slug === project)
  const batches = drafts.filter((entry) => project === ALL_PROJECTS || entry.project.slug === project)
  const ofKind = (task: Task) => kind === '' || kindOf(task.row) === kind
  const ofPriority = (task: Task) => priorities.includes(priorityOf(task.row))
  const shown = inProject.filter((task) => ofKind(task) && ofPriority(task))
  const projectsShown = tasks.projects.filter((p) => project === ALL_PROJECTS || p.slug === project)
  // To assign is drawn for an owner of a project shown, or when it holds a task (decision 3)
  // Drafts is drawn while a batch waits, under any filter (design-system.md § 9.1)
  const tabs = TABS.filter(({ tab: key }) => (key === 'drafts' ? drafts.length > 0 : key !== 'to_assign'
    || inProject.some((task) => tabOf(task.row) === 'to_assign') || assigns(projectsShown.flatMap((p) => p.roles))))
  const current = tabs.find(({ tab: key }) => key === tab) ?? tabs[0]
  const rows = inTab(current.tab, shown)
  // a filter's count says what a click on it shows: the tab open, under the project and the other filter
  const inCurrent = inTab(current.tab, inProject)
  const kindCounts = countBy(inCurrent.filter(ofPriority), (task) => kindOf(task.row))
  const priorityCounts = countBy(inCurrent.filter(ofKind), (task) => priorityOf(task.row))
  const lines: Lines = { tasks, lookups, back, origin }
  // To assign: one line a project, the most tasks first, then by name (decision 4)
  const groups = projectsShown.map((p) => ({ project: p, rows: rows.filter((task) => task.project.slug === p.slug) }))
    .filter((group) => group.rows.length)
    .sort((a, b) => (b.rows.length - a.rows.length) || a.project.name.localeCompare(b.project.name))

  return (
    <>
      <div className="tasks-show">
        <ProjectFilter tasks={tasks} counts={projectCounts(all, drafts)} chosen={project} onChoose={resetting(setProject)} />
        {current.tab !== 'drafts' && (
          <>
            <KindFilter lookups={lookups} chosen={kind} counts={kindCounts} onChoose={resetting(setKind)} />
            <PriorityFilter lookups={lookups} on={priorities} counts={priorityCounts} onChange={resetting(setPriorities)} />
          </>
        )}
      </div>
      <Tabs label={t('tasks.title')} className="task-tabs" chosen={current.tab} onPick={resetting(setTab)}
        items={tabs.map(({ tab: key, label }) => ({
          id: key,
          className: key === 'to_assign' ? 'task-tab-decide' : '',
          content: <>{t(label)}<b>{key === 'drafts' ? draftsIn(batches) : inTab(key, shown).length}</b></>,
        }))}>
        <p className="task-order">{t(current.order)}</p>
        {current.tab === 'drafts' && batches.length > 0 && (
          <PagedBatches batches={batches} tasks={tasks} paging={pagingOf('drafts', ROOT_SIZES)} onPaging={setList('drafts')} />
        )}
        {rows.length === 0 && (current.tab !== 'drafts' || batches.length === 0) && (
          <div className="task-empty">
            {inCurrent.length
              ? <>{t('tasks.noneFiltered')}<button type="button" className="btn sm" onClick={() => { setKind(''); setPriorities([...PRIORITY_FILTERS]); firstPages() }}>{t('tasks.showAll')}</button></>
              : t('tasks.laneEmpty')}
          </div>
        )}
        {rows.length > 0 && current.tab !== 'to_assign' && (
          <div className="task-list">
            <PagedLines rows={rows} tab={current.tab} sizes={ROOT_SIZES} paging={pagingOf(current.tab, ROOT_SIZES)} onPaging={setList(current.tab)} lines={lines} />
          </div>
        )}
        {rows.length > 0 && current.tab === 'to_assign' && (
          <AssignPeople><div className="task-list">
            {groups.map(({ project: p, rows: branch }) => {
              const open = opened.includes(p.slug)
              const key = listKey('to_assign', p.slug)
              return (
                <Fragment key={p.slug}>
                  <ProjectLine project={p} tone={projectTone(tasks, p.slug)} rows={branch} open={open}
                    onToggle={() => setOpened(open ? opened.filter((slug) => slug !== p.slug) : [...opened, p.slug])} />
                  {open && (
                    <div className="task-branches">
                      <PagedLines rows={branch} tab="to_assign" sizes={BRANCH_SIZES} paging={pagingOf(key, BRANCH_SIZES)} onPaging={setList(key)} lines={lines} branch />
                    </div>
                  )}
                </Fragment>
              )
            })}
          </div></AssignPeople>
        )}
      </Tabs>
    </>
  )
}

/** The page. */
export function TasksPage() {
  const { t } = useLanguage()
  const { me, ready } = useSession()
  const tasks = useMyTasks()
  useRestoredScroll(tasks.data !== null)
  if (ready && !me) return <Navigate to={pathOf('signIn')} replace />
  return (
    <div className="tasks-page">
      <NotifyAsk />
      <div className="page-head">
        <h1>{t('tasks.title')}</h1>
        {tasks.data && <span className="page-count">{tasksOf(tasks.data).length + draftsIn(draftsOf(tasks.data))}</span>}
      </div>
      {tasks.error && <div className="error-box">{tasks.error}</div>}
      {tasks.data && <WorkList tasks={tasks.data} />}
    </div>
  )
}
